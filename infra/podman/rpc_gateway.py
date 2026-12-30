#!/usr/bin/env python3
"""Bounded, read-only Solana JSON-RPC gateway for the development NAT lab."""

from __future__ import annotations

import datetime as dt
import email.utils
import http.server
import json
import math
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Mapping
from urllib.parse import urlsplit


HOST = "10.77.0.3"
PORT = 18891
UPSTREAM_URL = "https://api.devnet.solana.com"
MAX_BODY_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 64 * 1024
MAX_UNIQUE_INFLIGHT = 32
MAX_REQUEST_THREADS = 64
UPSTREAM_TIMEOUT_SECONDS = 10
REQUEST_TIMEOUT_SECONDS = 10
INFLIGHT_WAIT_SECONDS = 40
RATE_PER_SECOND = 2.0
MAX_RETRY_AFTER_SECONDS = 60
DEFAULT_RETRY_AFTER_SECONDS = 2

# Methods used by the local Solana adapter. Transaction submission, airdrops, and
# every other write-capable or unneeded method are deliberately absent.
READ_ONLY_METHODS = frozenset(
    {
        "getAccountInfo",
        "getBalance",
        "getBlockHeight",
        "getHealth",
        "getLatestBlockhash",
        "getMinimumBalanceForRentExemption",
        "getMultipleAccounts",
        "getSignatureStatuses",
        "getSlot",
        "getVersion",
    }
)


def _json_bytes(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def _error_response(
    status: int,
    request_id: object,
    code: int,
    message: str,
    *,
    retry_after: str | None = None,
) -> GatewayResponse:
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    body = _json_bytes(
        {
            "jsonrpc": "2.0",
            "error": {"code": code, "message": message},
            "id": request_id,
        }
    )
    return GatewayResponse(status=status, body=body, headers=headers)


def _valid_id(value: object) -> bool:
    return value is None or type(value) in (str, int) or (
        type(value) is float and math.isfinite(value)
    )


def canonical_params(params: object) -> bytes:
    if not isinstance(params, (list, dict)):
        raise ValueError("JSON-RPC params must be an array or object")
    return json.dumps(
        params,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def retry_after_seconds(
    value: str | None,
    *,
    now: dt.datetime | None = None,
    default: int = DEFAULT_RETRY_AFTER_SECONDS,
) -> int:
    """Parse Retry-After and clamp cooldowns to a safe 1..60 seconds."""
    seconds: float
    if value:
        try:
            seconds = float(value.strip())
        except ValueError:
            try:
                parsed = email.utils.parsedate_to_datetime(value)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=dt.timezone.utc)
                current = now or dt.datetime.now(dt.timezone.utc)
                if current.tzinfo is None:
                    current = current.replace(tzinfo=dt.timezone.utc)
                seconds = (parsed - current).total_seconds()
            except (TypeError, ValueError, OverflowError):
                seconds = float(default)
    else:
        seconds = float(default)
    if not math.isfinite(seconds):
        seconds = float(default)
    return int(math.ceil(min(float(MAX_RETRY_AFTER_SECONDS), max(1.0, seconds))))


@dataclass(frozen=True)
class GatewayResponse:
    status: int
    body: bytes
    headers: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class UpstreamResponse:
    status: int
    body: bytes
    headers: Mapping[str, str] = field(default_factory=dict)


@dataclass
class _Flight:
    done: threading.Event = field(default_factory=threading.Event)
    response: GatewayResponse | None = None


class RateLimiter:
    """One shared, monotonic leaky gate plus a bounded global 429 cooldown."""

    def __init__(
        self,
        *,
        per_second: float = RATE_PER_SECOND,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        if per_second <= 0:
            raise ValueError("per_second must be positive")
        self._interval = (1.0 / per_second) + 0.001
        self._clock = clock
        self._sleep = sleeper
        self._lock = threading.Lock()
        self._next_start = 0.0
        self._cooldown_until = 0.0

    def acquire(self) -> float:
        """Reserve one upstream start, or return remaining global cooldown."""
        while True:
            with self._lock:
                now = self._clock()
                cooldown = self._cooldown_until - now
                if cooldown > 0:
                    return cooldown
                delay = self._next_start - now
                if delay <= 0:
                    self._next_start = now + self._interval
                    return 0.0
            self._sleep(delay)

    def defer(self, seconds: float) -> int:
        bounded = retry_after_seconds(str(seconds), default=DEFAULT_RETRY_AFTER_SECONDS)
        with self._lock:
            self._cooldown_until = max(self._cooldown_until, self._clock() + bounded)
        return bounded

    def cooldown_remaining(self) -> float:
        with self._lock:
            return max(0.0, self._cooldown_until - self._clock())


class RpcGateway:
    """Coalesce in-flight identical reads without caching completed responses."""

    def __init__(
        self,
        *,
        transport: Callable[[bytes], UpstreamResponse] | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
        max_inflight: int = MAX_UNIQUE_INFLIGHT,
        max_body_bytes: int = MAX_BODY_BYTES,
        wait_timeout: float = INFLIGHT_WAIT_SECONDS,
    ) -> None:
        if max_inflight < 1:
            raise ValueError("max_inflight must be positive")
        self._transport = transport or self._https_upstream
        self._clock = clock
        self._max_inflight = max_inflight
        self._max_body_bytes = max_body_bytes
        self._wait_timeout = wait_timeout
        self._rate = RateLimiter(clock=clock, sleeper=sleeper)
        self._lock = threading.Lock()
        self._inflight: dict[tuple[str, bytes], _Flight] = {}
        self._stats = {
            "upstream_calls": 0,
            "coalesced_requests": 0,
            "rejected_methods": 0,
            "overloaded_requests": 0,
            "upstream_failures": 0,
            "upstream_429s": 0,
        }

    def call(self, method: str, params: object, request_id: object) -> GatewayResponse:
        if not _valid_id(request_id):
            return _error_response(400, None, -32600, "invalid JSON-RPC id")
        if not isinstance(method, str):
            return _error_response(400, request_id, -32600, "invalid JSON-RPC method")
        if method not in READ_ONLY_METHODS:
            with self._lock:
                self._stats["rejected_methods"] += 1
            return _error_response(403, request_id, -32010, "method is not allowed by the read-only gateway")
        try:
            canonical = canonical_params(params)
            upstream_payload = _json_bytes(
                {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
            )
        except (TypeError, ValueError, RecursionError):
            return _error_response(400, request_id, -32600, "invalid JSON-RPC params")
        if len(upstream_payload) > self._max_body_bytes:
            return _error_response(413, request_id, -32600, "JSON-RPC request exceeds size limit")

        key = (method, canonical)
        leader = False
        with self._lock:
            flight = self._inflight.get(key)
            if flight is not None:
                self._stats["coalesced_requests"] += 1
            elif len(self._inflight) >= self._max_inflight:
                self._stats["overloaded_requests"] += 1
                return _error_response(
                    503,
                    request_id,
                    -32004,
                    "read-only gateway has reached its in-flight limit",
                    retry_after="1",
                )
            else:
                flight = _Flight()
                self._inflight[key] = flight
                leader = True

        if leader:
            try:
                response = self._perform(method, params, request_id, upstream_payload)
            except Exception:
                with self._lock:
                    self._stats["upstream_failures"] += 1
                response = _error_response(502, request_id, -32000, "upstream request failed")
            with self._lock:
                flight.response = response
                if self._inflight.get(key) is flight:
                    del self._inflight[key]
                # Remove before waking waiters: a request arriving after completion must be fresh.
                flight.done.set()
        elif not flight.done.wait(self._wait_timeout):
            return _error_response(504, request_id, -32001, "timed out waiting for shared RPC")

        response = flight.response
        if response is None:
            return _error_response(502, request_id, -32000, "upstream request failed")
        return self._rewrite_id(response, request_id)

    def _perform(
        self,
        method: str,
        params: object,
        request_id: object,
        upstream_payload: bytes,
    ) -> GatewayResponse:
        cooldown = self._rate.acquire()
        if cooldown > 0:
            retry_after = str(max(1, math.ceil(cooldown)))
            return _error_response(
                429,
                request_id,
                -32005,
                "upstream rate limit cooldown",
                retry_after=retry_after,
            )

        with self._lock:
            self._stats["upstream_calls"] += 1
        upstream = self._transport(upstream_payload)
        retry_after: str | None = None
        if upstream.status == 429:
            with self._lock:
                self._stats["upstream_429s"] += 1
            header = self._header(upstream.headers, "Retry-After")
            cooldown_seconds = retry_after_seconds(header)
            self._rate.defer(cooldown_seconds)
            retry_after = str(cooldown_seconds)

        if len(upstream.body) > MAX_RESPONSE_BYTES:
            status = upstream.status if upstream.status >= 400 else 502
            return _error_response(
                status,
                request_id,
                -32000,
                "upstream response exceeds size limit",
                retry_after=retry_after,
            )
        if 200 <= upstream.status < 300 and not self._valid_success_response(
            upstream.body, request_id
        ):
            return _error_response(502, request_id, -32000, "invalid upstream JSON-RPC response")
        headers = {"Content-Type": self._header(upstream.headers, "Content-Type") or "application/json"}
        if retry_after is not None:
            headers["Retry-After"] = retry_after
        return GatewayResponse(upstream.status, upstream.body, headers)

    def _https_upstream(self, body: bytes) -> UpstreamResponse:
        request = urllib.request.Request(
            UPSTREAM_URL,
            data=body,
            headers={
                "Accept": "application/json",
                "Accept-Encoding": "identity",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        context = ssl.create_default_context()
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(context=context),
        )
        try:
            with opener.open(request, timeout=UPSTREAM_TIMEOUT_SECONDS) as response:
                return UpstreamResponse(
                    response.status,
                    response.read(MAX_RESPONSE_BYTES + 1),
                    dict(response.headers.items()),
                )
        except urllib.error.HTTPError as error:
            return UpstreamResponse(
                error.code,
                error.read(MAX_RESPONSE_BYTES + 1),
                dict(error.headers.items()) if error.headers else {},
            )

    @staticmethod
    def _header(headers: Mapping[str, str], name: str) -> str | None:
        wanted = name.lower()
        return next((value for key, value in headers.items() if key.lower() == wanted), None)

    @staticmethod
    def _rewrite_id(response: GatewayResponse, request_id: object) -> GatewayResponse:
        try:
            document = json.loads(response.body)
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
            if 200 <= response.status < 300:
                return _error_response(502, request_id, -32000, "invalid upstream JSON-RPC response")
            return response
        valid_shape = (
            isinstance(document, dict)
            and document.get("jsonrpc") == "2.0"
            and "id" in document
            and _valid_id(document["id"])
            and ("result" in document) != ("error" in document)
        )
        if not valid_shape:
            if 200 <= response.status < 300:
                return _error_response(502, request_id, -32000, "invalid upstream JSON-RPC response")
            return response
        document["id"] = request_id
        return GatewayResponse(response.status, _json_bytes(document), response.headers)

    @staticmethod
    def _valid_success_response(body: bytes, expected_id: object) -> bool:
        try:
            document = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError, TypeError, RecursionError):
            return False
        if not (
            isinstance(document, dict)
            and document.get("jsonrpc") == "2.0"
            and "id" in document
            and _valid_id(document["id"])
            and ("result" in document) != ("error" in document)
        ):
            return False
        response_id = document["id"]
        return type(response_id) is type(expected_id) and response_id == expected_id

    def health(self) -> dict[str, int | float | str]:
        with self._lock:
            stats = dict(self._stats)
            inflight = len(self._inflight)
        return {
            "status": "ready",
            "inflight": inflight,
            "max_inflight": self._max_inflight,
            "rate_per_second": RATE_PER_SECOND,
            "cooldown_remaining_s": round(self._rate.cooldown_remaining(), 3),
            **stats,
        }


class GatewayHandler(http.server.BaseHTTPRequestHandler):
    server: GatewayHTTPServer
    protocol_version = "HTTP/1.0"
    server_version = "SiliciumReadOnlyRPC/1"
    sys_version = ""

    def do_GET(self) -> None:
        if urlsplit(self.path).path != "/health":
            self._send(_error_response(404, None, -32600, "not found"))
            return
        self._send(
            GatewayResponse(
                200,
                _json_bytes(self.server.gateway.health()),
                {"Content-Type": "application/json; charset=utf-8"},
            )
        )

    def do_POST(self) -> None:
        self.close_connection = True
        if urlsplit(self.path).path != "/":
            self._send(_error_response(404, None, -32600, "not found"))
            return
        if self.headers.get("Transfer-Encoding"):
            self._send(_error_response(400, None, -32600, "transfer encoding is not supported"))
            return
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            self._send(_error_response(415, None, -32600, "application/json required"))
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send(_error_response(411, None, -32600, "valid Content-Length required"))
            return
        if length < 1:
            self._send(_error_response(400, None, -32600, "empty JSON-RPC request"))
            return
        if length > MAX_BODY_BYTES:
            self._send(_error_response(413, None, -32600, "request exceeds size limit"))
            return
        self.connection.settimeout(REQUEST_TIMEOUT_SECONDS)
        try:
            raw = self.rfile.read(length)
            document = json.loads(raw.decode("utf-8"), parse_constant=self._reject_constant)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
            self._send(_error_response(400, None, -32600, "invalid JSON-RPC request"))
            return
        if not isinstance(document, dict):
            self._send(_error_response(400, None, -32600, "JSON-RPC batches are not supported"))
            return
        request_id = document.get("id")
        if document.get("jsonrpc") != "2.0" or "id" not in document or not _valid_id(request_id):
            self._send(_error_response(400, None, -32600, "invalid JSON-RPC request"))
            return
        params = document.get("params", [])
        self._send(self.server.gateway.call(document.get("method", ""), params, request_id))

    @staticmethod
    def _reject_constant(_value: str) -> None:
        raise ValueError("non-finite JSON value")

    def _send(self, response: GatewayResponse) -> None:
        self.send_response(response.status)
        self.send_header("Content-Type", self.server.gateway._header(response.headers, "Content-Type") or "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response.body)))
        self.send_header("Connection", "close")
        retry_after = self.server.gateway._header(response.headers, "Retry-After")
        if retry_after is not None:
            self.send_header("Retry-After", retry_after)
        self.end_headers()
        try:
            self.wfile.write(response.body)
        except OSError:
            pass

    def log_message(self, _format: str, *_args: object) -> None:
        # Do not log request ids, parameters, or upstream error bodies.
        return


class GatewayHTTPServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False
    request_queue_size = MAX_REQUEST_THREADS

    def __init__(
        self,
        server_address: tuple[str, int],
        gateway: RpcGateway,
        *,
        max_threads: int = MAX_REQUEST_THREADS,
    ) -> None:
        self.gateway = gateway
        self._thread_slots = threading.BoundedSemaphore(max_threads)
        super().__init__(server_address, GatewayHandler)

    def process_request(self, request: socket.socket, client_address: tuple[str, int]) -> None:
        if not self._thread_slots.acquire(blocking=False):
            try:
                request.sendall(
                    b"HTTP/1.0 503 Service Unavailable\r\n"
                    b"Content-Length: 0\r\nConnection: close\r\n\r\n"
                )
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._thread_slots.release()
            raise

    def process_request_thread(self, request: socket.socket, client_address: tuple[str, int]) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._thread_slots.release()


def main() -> None:
    gateway = RpcGateway()
    server = GatewayHTTPServer((HOST, PORT), gateway)
    print(f"read-only Solana RPC gateway listening on {HOST}:{PORT}", flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
