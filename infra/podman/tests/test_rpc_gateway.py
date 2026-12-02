import json
import pathlib
import sys
import threading
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import rpc_gateway


class FakeClock:
    def __init__(self):
        self._now = 0.0
        self._lock = threading.Lock()

    def now(self):
        with self._lock:
            return self._now

    def sleep(self, seconds):
        with self._lock:
            self._now += seconds


def reply(body):
    return json.loads(body)


def upstream_reply(payload, *, result=None, error=None, status=200, headers=None):
    request = json.loads(payload)
    document = {"jsonrpc": "2.0", "id": request["id"]}
    if error is not None:
        document["error"] = error
    else:
        document["result"] = result
    return rpc_gateway.UpstreamResponse(
        status,
        json.dumps(document, separators=(",", ":")).encode(),
        headers or {"Content-Type": "application/json"},
    )


class RpcGatewayTests(unittest.TestCase):
    def gateway(self, transport, **kwargs):
        clock = FakeClock()
        return rpc_gateway.RpcGateway(
            transport=transport,
            clock=clock.now,
            sleeper=clock.sleep,
            **kwargs,
        )

    def test_identical_inflight_calls_coalesce_and_rewrite_each_id(self):
        started = threading.Event()
        release = threading.Event()
        calls = []

        def transport(payload):
            calls.append(payload)
            started.set()
            if not release.wait(2):
                raise TimeoutError("test transport was not released")
            return upstream_reply(payload, result={"slot": 321})

        gateway = self.gateway(transport)
        responses = {}
        first = threading.Thread(
            target=lambda: responses.setdefault(
                "first", gateway.call("getSlot", [], 41)
            )
        )
        second = threading.Thread(
            target=lambda: responses.setdefault(
                "second", gateway.call("getSlot", [], "caller-two")
            )
        )
        first.start()
        self.assertTrue(started.wait(1), "leader did not reach upstream")
        second.start()

        deadline = time.monotonic() + 1
        while gateway.health()["coalesced_requests"] != 1 and time.monotonic() < deadline:
            time.sleep(0.001)
        self.assertEqual(gateway.health()["coalesced_requests"], 1)
        release.set()
        first.join(2)
        second.join(2)

        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(len(calls), 1)
        self.assertEqual(reply(responses["first"].body)["id"], 41)
        self.assertEqual(reply(responses["second"].body)["id"], "caller-two")
        self.assertEqual(reply(responses["second"].body)["result"], {"slot": 321})

    def test_completed_response_is_not_cached(self):
        calls = []

        def transport(payload):
            calls.append(payload)
            return upstream_reply(payload, result={"sequence": len(calls)})

        gateway = self.gateway(transport)
        first = gateway.call("getSlot", [], 1)
        second = gateway.call("getSlot", [], 2)

        self.assertEqual(len(calls), 2)
        self.assertEqual(reply(first.body)["result"], {"sequence": 1})
        self.assertEqual(reply(second.body)["result"], {"sequence": 2})
        self.assertEqual(reply(second.body)["id"], 2)

    def test_write_and_unknown_methods_are_rejected_without_upstream_call(self):
        calls = []
        gateway = self.gateway(lambda payload: calls.append(payload))

        for method in ("sendTransaction", "requestAirdrop", "setAccount", "getSecret"):
            with self.subTest(method=method):
                response = gateway.call(method, [], 7)
                self.assertEqual(response.status, 403)
                self.assertIn("error", reply(response.body))
        self.assertEqual(calls, [])

    def test_shared_rate_limiter_starts_at_most_two_calls_per_second(self):
        clock = FakeClock()
        limiter = rpc_gateway.RateLimiter(clock=clock.now, sleeper=clock.sleep)
        starts = []

        for _ in range(7):
            self.assertEqual(limiter.acquire(), 0)
            starts.append(clock.now())

        self.assertTrue(all(b - a >= 0.5 for a, b in zip(starts, starts[1:])))
        self.assertGreaterEqual(starts[-1] - starts[0], 3.0)

    def test_provider_429_is_preserved_and_sets_bounded_global_cooldown(self):
        calls = []

        def transport(payload):
            calls.append(payload)
            return upstream_reply(
                payload,
                error={"code": 429, "message": "rate limited"},
                status=429,
                headers={"Content-Type": "application/json", "Retry-After": "120"},
            )

        gateway = self.gateway(transport)
        response = gateway.call("getSlot", [], "slot-id")

        self.assertEqual(response.status, 429)
        self.assertEqual(response.headers["Retry-After"], "60")
        self.assertEqual(reply(response.body)["id"], "slot-id")
        self.assertEqual(reply(response.body)["error"]["code"], 429)
        self.assertLessEqual(gateway.health()["cooldown_remaining_s"], 60)

        second = gateway.call("getBalance", ["address"], "balance-id")
        self.assertEqual(second.status, 429)
        self.assertEqual(len(calls), 1)

    def test_transport_failure_is_a_failure_and_does_not_leak_exception_text(self):
        def transport(_payload):
            raise RuntimeError("credential-shaped upstream detail")

        response = self.gateway(transport).call("getSlot", [], 99)

        self.assertEqual(response.status, 502)
        document = reply(response.body)
        self.assertEqual(document["id"], 99)
        self.assertIn("error", document)
        self.assertNotIn(b"credential-shaped", response.body)

    def test_invalid_success_envelope_is_not_returned_as_success(self):
        gateway = self.gateway(
            lambda _payload: rpc_gateway.UpstreamResponse(
                200,
                b'{"jsonrpc":"2.0","result":{"slot":1}}',
                {"Content-Type": "application/json"},
            )
        )

        response = gateway.call("getSlot", [], 6)
        self.assertEqual(response.status, 502)
        self.assertIn("error", reply(response.body))


if __name__ == "__main__":
    unittest.main()
