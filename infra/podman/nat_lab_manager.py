#!/usr/bin/env python3
"""Idempotent lifecycle manager for the rootless Silicium NAT lab."""

from __future__ import annotations

import json
import os
import pathlib
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from dataclasses import dataclass
from typing import Any


ROOT = pathlib.Path(__file__).resolve().parents[2]
STATE = ROOT / "outputs/nat-lab"
DESIRED_FILE = STATE / "managed-state.json"
UNIT_NAME = "silicium-nat-lab.service"
WRAPPER_NAME = "sil-nat-lab"
MAX_NODES = 16
DEFAULT_COUNT = 8
NODE_IMAGE = os.environ.get("SIL_NODE_IMAGE", "localhost/silicium-node:dev-flow5")
ROUTER_IMAGE = "localhost/silicium-nat-lab:1"
NODE_VERSION = os.environ.get("SIL_NODE_VERSION", "1.1.27-flow5")
RPC_HOST = "api.devnet.solana.com"
PRIVATE_RPC_URL = "http://10.77.0.3:18891"
RPC_URL = os.environ.get("SIL_LAB_RPC_URL", PRIVATE_RPC_URL)
PROGRAM_ID = "5nvVoget71j65HtMZmfVJjnwSePDtrG5hzAPpjMbrMkx"
RELAY_URL = "https://dev.siliciumlabs.org"
BOOTSTRAP = "/ip4/213.32.68.67/tcp/4002/p2p/12D3KooWC7oVKdj3QS8ckTfA8f62MR8TyadDLMSXGnUHFMRowLn4"
OBSERVABILITY_URL = "http://10.77.0.3:18089"
PEER_RE = re.compile(r"12D3KooW[1-9A-HJ-NP-Za-km-z]+")


class LabError(RuntimeError):
    """A safe-to-display lifecycle error; command output is never included."""


@dataclass
class Container:
    running: bool
    labels: dict[str, str]
    stopping: bool = False


@dataclass
class Network:
    labels: dict[str, str]


class Podman:
    """Small Podman adapter. Never prints container logs or inspected data."""

    def _call(self, *args: str, input_text: str | None = None, allow_failure: bool = False) -> str:
        result = subprocess.run(
            ["podman", *args], input=input_text, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        if result.returncode and not allow_failure:
            detail = f": {result.stderr.strip()[:500]}" if args[0] == "network" else ""
            raise LabError(f"podman {args[0]} failed (exit {result.returncode}){detail}")
        return result.stdout.strip()

    def container(self, name: str) -> Container | None:
        raw = self._call("inspect", "--type", "container", "--format", "{{json .}}", name,
                         allow_failure=True)
        if not raw:
            return None
        try:
            info = json.loads(raw)
            labels = info.get("Config", {}).get("Labels") or {}
            state = info.get("State", {})
            return Container(bool(state.get("Running")), labels, state.get("Status") == "stopping")
        except (ValueError, AttributeError) as exc:
            raise LabError(f"cannot inspect container {name}") from exc

    def network(self, name: str) -> Network | None:
        raw = self._call("network", "inspect", "--format", "{{json .}}", name,
                         allow_failure=True)
        if not raw:
            return None
        try:
            info = json.loads(raw)
            if isinstance(info, list):
                info = info[0]
            return Network(info.get("labels") or info.get("Labels") or {})
        except (ValueError, AttributeError, IndexError) as exc:
            raise LabError(f"cannot inspect network {name}") from exc

    def create_network(self, name: str, subnet: str, internal: bool = False) -> None:
        args = ["network", "create", "--subnet", subnet]
        if internal:
            args.append("--internal")
        args.extend(["--label", "silicium.lab=nat", name])
        self._call(*args)

    def create_container(self, *args: str) -> None:
        self._call("run", "-d", *args)

    def start(self, name: str) -> None:
        self._call("start", name)

    def stop(self, name: str) -> None:
        self.stop_many([name])

    def stop_many(self, names: list[str], signal_name: str = "SIGINT", timeout: int = 55) -> None:
        if not names:
            return
        try:
            # StopSignal is configured on the container. A zero timeout is
            # reserved for stateless network helpers.
            self._call("stop", "--time", str(timeout), *names)
        except LabError:
            # After an interrupted conmon, Podman may report an error while
            # successfully reconciling its stale state to exited. Verify the
            # actual postcondition rather than announcing a false failure.
            remaining = [name for name in names if (state := self.container(name))
                         and (state.running or state.stopping)]
            if remaining:
                raise

    def exec(self, name: str, *args: str, input_text: str | None = None) -> str:
        return self._call("exec", "-i", "-u", "0", name, *args, input_text=input_text)

    def namespace_tool(self, namespace: str, *args: str, input_text: str | None = None) -> str:
        command = ["run", "--rm"]
        if input_text is not None:
            command.append("-i")
        command.extend(["--cap-add=NET_ADMIN", "--network", f"container:{namespace}", ROUTER_IMAGE])
        command.extend(args)
        return self._call(*command, input_text=input_text)

    def logs(self, name: str) -> str:
        return self._call("logs", name)

    def image_id(self, name: str) -> str:
        return self._call("image", "inspect", name, "--format", "{{.Id}}")


class LabManager:
    def __init__(self, root: pathlib.Path = ROOT, podman: Podman | None = None,
                 rpc_resolver=None, sleep=time.sleep, rpc_probe=None):
        self.root = pathlib.Path(root)
        self.state = self.root / "outputs/nat-lab"
        self.desired_file = self.state / "managed-state.json"
        self.podman = podman or Podman()
        self.rpc_resolver = rpc_resolver or self._resolve_rpc
        self.sleep = sleep
        self.rpc_probe = rpc_probe or self._probe_rpc
        self._rpc_cached = None
        self._repair_pending = False

    @staticmethod
    def _probe_rpc() -> dict[str, Any]:
        if RPC_URL != PRIVATE_RPC_URL:
            return {"status": "external"}
        try:
            with urllib.request.urlopen(PRIVATE_RPC_URL + "/health", timeout=2) as response:
                value = json.loads(response.read(4096))
            if not isinstance(value, dict):
                return {"status": "unavailable"}
            return {"status": value.get("status", "unavailable"),
                    "cooldown_remaining_s": value.get("cooldown_remaining_s", 0)}
        except (OSError, ValueError):
            return {"status": "unavailable"}

    @staticmethod
    def _resolve_rpc() -> str:
        try:
            return socket.getaddrinfo(RPC_HOST, 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
        except OSError as exc:
            raise LabError("cannot resolve the configured devnet RPC host") from exc

    def desired_count(self) -> int:
        if self.desired_file.exists():
            try:
                count = int(json.loads(self.desired_file.read_text()).get("count"))
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                raise LabError("managed-state.json is invalid") from exc
            self._validate_count(count)
            return count
        manifest = self.state / "manifest.json"
        if manifest.exists():
            try:
                count = int(json.loads(manifest.read_text()).get("count", DEFAULT_COUNT))
                if 0 <= count <= MAX_NODES:
                    return count
            except (ValueError, TypeError, json.JSONDecodeError):
                pass
        return DEFAULT_COUNT

    @staticmethod
    def _validate_count(count: int) -> None:
        if not 0 <= count <= MAX_NODES:
            raise LabError(f"node count must be between 0 and {MAX_NODES}")

    def set_desired_count(self, count: int) -> None:
        self._validate_count(count)
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        tmp = self.desired_file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"count": count}, indent=2) + "\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, self.desired_file)

    def _write_if_missing(self, path: pathlib.Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return
        with os.fdopen(fd, "w") as stream:
            stream.write(content)

    def _network(self, name: str, subnet: str, internal: bool = False) -> None:
        existing = self.podman.network(name)
        if existing:
            if existing.labels.get("silicium.lab") != "nat":
                raise LabError(f"refusing unmanaged network named {name}")
            return
        self.podman.create_network(name, subnet, internal=internal)

    def _container(self, name: str) -> Container | None:
        existing = self.podman.container(name)
        if existing and existing.labels.get("silicium.lab") != "nat":
            raise LabError(f"refusing unmanaged container named {name}")
        return existing

    def _ensure_running(self, name: str, create_args: tuple[str, ...]) -> bool:
        """Ensure a lab container exists and runs; return True if it was started now."""
        current = self._container(name)
        if current:
            if not current.running:
                self.podman.start(name)
                return True
            return False
        self.podman.create_container(*create_args)
        return True

    def _stop_if_running(self, name: str) -> None:
        current = self._container(name)
        if current and current.running:
            self.podman.stop(name)

    def _stop_many_if_running(self, names: list[str], signal_name: str = "SIGINT", timeout: int = 55) -> None:
        active = []
        for name in names:
            current = self._container(name)
            if current and current.running:
                active.append(name)
        self.podman.stop_many(active, signal_name=signal_name, timeout=timeout)

    def _stop_helpers(self, indices: range) -> None:
        helpers = [name for index in indices for name in
                   (f"sil-nat-space-{index}", f"sil-nat-router-{index}")]
        self._stop_many_if_running(helpers, signal_name="SIGKILL", timeout=0)

    def _rpc_address(self) -> str:
        now = time.monotonic()
        if self._rpc_cached is None or now - self._rpc_cached[1] >= 60:
            self._rpc_cached = (self.rpc_resolver(), now)
        return self._rpc_cached[0]

    def _repair_hosts(self, name: str) -> None:
        # Podman regenerates /etc/hosts on restart; network-sharing workers use
        # the namespace holder's file. Keep unrelated aliases untouched.
        original = self.podman.exec(name, "cat", "/etc/hosts")
        targets = {RPC_HOST, "dev.siliciumlabs.org"}
        kept = []
        for line in original.splitlines():
            body, marker, comment = line.partition("#")
            fields = body.split()
            if len(fields) > 1 and targets.intersection(fields[1:]):
                aliases = [alias for alias in fields[1:] if alias not in targets]
                if aliases:
                    kept.append(fields[0] + " " + " ".join(aliases) + (" #" + comment if marker else ""))
            else:
                kept.append(line)
        updated = "\n".join(kept).rstrip() + f"\n{self._rpc_address()} {RPC_HOST}\n10.77.0.1 dev.siliciumlabs.org\n"
        if updated != original + ("" if original.endswith("\n") else "\n"):
            self.podman.exec(name, "sh", "-c", "exec cat > /etc/hosts", input_text=updated)

    def _relay_config(self) -> str:
        return (
            'data_dir = "/data"\n[network]\n'
            'network_id = "dev"\n'
            'listen = ["/ip4/0.0.0.0/tcp/4011", "/ip4/0.0.0.0/udp/4011/quic-v1"]\n'
            'external_addresses = ["/ip4/172.29.0.2/tcp/4011", "/ip4/172.29.0.2/udp/4011/quic-v1"]\n'
            'relay_server = true\nenable_mdns = false\nupnp = false\n'
            f'bootstrap = ["{BOOTSTRAP}"]\n' + self._chain_config()
        )

    @staticmethod
    def _chain_config() -> str:
        return (
            f'\n[chain]\nrpc_url = "{RPC_URL}"\nprogram_id = "{PROGRAM_ID}"\n'
            f'relay_url = "{RELAY_URL}"\n'
        )

    def _ensure_relay(self) -> bool:
        self._network("sil-nat-wan", "172.29.0.0/24")
        relay_dir = self.state / "relay"
        self._write_if_missing(relay_dir / "node.toml", self._relay_config())
        current = self._container("sil-nat-relay")
        if current:
            if not current.running:
                self.podman.start("sil-nat-relay")
                return True
            return False
        args = (
            "--name", "sil-nat-relay", "--label", "silicium.lab=nat", "--user=0",
            "--stop-signal=SIGINT", "--network", "sil-nat-wan:ip=172.29.0.2",
            "--add-host", "dev.siliciumlabs.org:10.77.0.1", "--add-host",
            f"{RPC_HOST}:{self.rpc_resolver()}", "--memory=192m", "--cpus=0.25",
            "--pids-limit=128", "-v", f"{relay_dir}:/data:Z", "-e",
            f"SIL_APP_VERSION={NODE_VERSION}", "-e", f"SIL_OBSERVABILITY_URL={OBSERVABILITY_URL}",
            NODE_IMAGE,
        )
        self.podman.create_container(*args)
        return True

    def _relay_peer(self) -> str:
        path = self.state / "wan-relay-peer.txt"
        if path.exists():
            peer = path.read_text().strip()
            if PEER_RE.fullmatch(peer):
                return peer
            raise LabError("stored relay peer id is invalid; existing identity was left untouched")
        for _ in range(240):
            # Inspect in memory only. Logs may contain sensitive runtime data and are never emitted.
            match = PEER_RE.search(self.podman.logs("sil-nat-relay"))
            if match:
                peer = match.group(0)
                self._write_if_missing(path, peer + "\n")
                return path.read_text().strip()
            self.sleep(0.5)
        raise LabError("relay peer id is not ready; logs were not displayed")

    def _node_config(self, index: int) -> str:
        lan = f"10.210.{index}"
        peer = self._relay_peer()
        return (
            'data_dir = "/data"\n[network]\nnetwork_id = "dev"\n'
            'listen = ["/ip4/0.0.0.0/tcp/4011", "/ip4/0.0.0.0/udp/4011/quic-v1"]\n'
            'enable_mdns = false\nupnp = false\n'
            f'bootstrap = ["/ip4/172.29.0.2/udp/4011/quic-v1/p2p/{peer}", '
            f'"/ip4/172.29.0.2/tcp/4011/p2p/{peer}"]\n'
            '[control]\nbind = "127.0.0.1"\nport = 8760\n'
            '[log]\nlevel = "info"\n' + self._chain_config()
        )

    @staticmethod
    def _router_rules(index: int) -> str:
        lan = f"10.210.{index}"
        return (
            "flush ruleset\n"
            f"table ip nat {{\n chain postrouting {{ type nat hook postrouting priority srcnat; "
            f"ip saddr {lan}.0/24 ip daddr != {lan}.0/24 masquerade;\n }}\n}}\n"
            "table inet filter {\n chain forward { type filter hook forward priority filter; "
            "policy drop; ct state established,related accept; "
            f"ip daddr 10.210.0.0/16 drop; ip saddr {lan}.0/24 accept;\n }}\n}}\n"
        )

    @staticmethod
    def _space_rules(index: int) -> str:
        return (
            "flush ruleset\n"
            "table inet lab_input {\n chain input { type filter hook input priority filter; "
            f'policy drop; iifname "lo" accept; ct state established,related accept; '
            f"ip saddr 10.210.{index}.254 accept;\n }}\n}}\n"
        )

    def _ensure_node(self, index: int, force_network_repair: bool) -> None:
        lan = f"10.210.{index}"
        router = f"sil-nat-router-{index}"
        space = f"sil-nat-space-{index}"
        node = f"sil-nat-node-{index}"
        data = self.state / f"node-{index}"
        node_before = self._container(node)
        space_before = self._container(space)
        if node_before and node_before.running and (not space_before or not space_before.running):
            self.podman.stop(node)

        self._network(f"sil-nat-lan-{index}", f"{lan}.0/24", internal=True)
        router_args = (
            "--name", router, "--label", "silicium.lab=nat", "--cap-add=NET_ADMIN",
            "--sysctl", "net.ipv4.ip_forward=1", "--network", f"sil-nat-wan:ip=172.29.0.{index + 10}",
            "--network", f"sil-nat-lan-{index}:ip={lan}.254", ROUTER_IMAGE,
        )
        router_started = self._ensure_running(router, router_args)
        space_now = self._container(space)
        if space_now:
            space_started = False
            if not space_now.running:
                self.podman.start(space)
                space_started = True
        else:
            space_args = (
                "--name", space, "--label", "silicium.lab=nat", "--network",
                f"sil-nat-lan-{index}:ip={lan}.2", "--add-host", "dev.siliciumlabs.org:10.77.0.1",
                "--add-host", f"{RPC_HOST}:{self.rpc_resolver()}", ROUTER_IMAGE,
            )
            self.podman.create_container(*space_args)
            space_started = True
        self._repair_hosts(space)
        node_now = self._container(node)
        if node_now and node_now.running and space_started:
            self.podman.stop(node)

        if router_started or force_network_repair:
            rules = self._router_rules(index)
            self.podman.exec(router, "nft", "--check", "-f", "-", input_text=rules)
            self.podman.exec(router, "nft", "-f", "-", input_text=rules)
        if space_started or force_network_repair:
            rules = self._space_rules(index)
            self.podman.namespace_tool(space, "nft", "--check", "-f", "-", input_text=rules)
            self.podman.namespace_tool(space, "ip", "route", "replace", "default", "via", f"{lan}.254")
            self.podman.namespace_tool(space, "nft", "-f", "-", input_text=rules)

        config_path = data / "node.toml"
        if not config_path.exists():
            self._write_if_missing(config_path, self._node_config(index))
        node_args = (
            "--name", node, "--label", "silicium.lab=nat", "--user=0", "--stop-signal=SIGINT",
            "--network", f"container:{space}", "--memory=192m", "--cpus=0.25",
            "--pids-limit=128", "--security-opt=no-new-privileges", "-v", f"{data}:/data:Z",
            "-e", f"SIL_APP_VERSION={NODE_VERSION}", "-e",
            f"SIL_OBSERVABILITY_URL={OBSERVABILITY_URL}", NODE_IMAGE,
            "--config", "/data/node.toml", "--roles", "worker,verifier",
        )
        self._ensure_running(node, node_args)

    def reconcile(self, force_network_repair: bool = False) -> int:
        force_network_repair = force_network_repair or self._repair_pending
        # A failed partial start must reapply network rules on its next retry,
        # even when the containers created so far already appear running.
        self._repair_pending = True
        count = self.desired_count()
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        if count:
            relay_started = self._ensure_relay()
            self._repair_hosts("sil-nat-relay")
            if relay_started:
                self._relay_peer()
            for index in range(1, count + 1):
                self._ensure_node(index, force_network_repair)
            extra = range(count + 1, MAX_NODES + 1)
            self._stop_many_if_running([f"sil-nat-node-{i}" for i in extra])
            self._stop_helpers(extra)
        else:
            self._stop_many_if_running([f"sil-nat-node-{i}" for i in range(1, MAX_NODES + 1)])
            self._stop_helpers(range(1, MAX_NODES + 1))
            self._stop_if_running("sil-nat-relay")
        self._repair_pending = False
        return count

    def stop_all(self) -> None:
        # SIGINT is configured on the node and relay containers; stop preserves all data and identities.
        self._stop_many_if_running([f"sil-nat-node-{index}" for index in range(1, MAX_NODES + 1)])
        self._stop_helpers(range(1, MAX_NODES + 1))
        self._stop_if_running("sil-nat-relay")

    def health(self, unit_state: str) -> dict[str, Any]:
        count = self.desired_count()
        problems: list[str] = []
        if unit_state != "active":
            problems.append("service-inactive")
        if count:
            for name in ("sil-nat-relay", *(f"sil-nat-router-{i}" for i in range(1, count + 1)),
                         *(f"sil-nat-space-{i}" for i in range(1, count + 1)),
                         *(f"sil-nat-node-{i}" for i in range(1, count + 1))):
                current = self._container(name)
                if not current or not current.running:
                    problems.append(f"stopped:{name}")
            for index in range(1, count + 1):
                try:
                    hosts = self.podman.exec(f"sil-nat-space-{index}", "cat", "/etc/hosts")
                    aliases = {alias for line in hosts.splitlines() for alias in line.partition("#")[0].split()[1:]}
                    if not {RPC_HOST, "dev.siliciumlabs.org"}.issubset(aliases):
                        problems.append(f"rpc-resolution:{index}")
                    route = self.podman.namespace_tool(f"sil-nat-space-{index}", "ip", "route", "show", "default")
                    if f"via 10.210.{index}.254" not in route:
                        problems.append(f"route:{index}")
                    rules = self.podman.exec(f"sil-nat-router-{index}", "nft", "list", "table", "ip", "nat")
                    if "masquerade" not in rules:
                        problems.append(f"nat:{index}")
                    input_rules = self.podman.namespace_tool(f"sil-nat-space-{index}", "nft", "list", "table", "inet", "lab_input")
                    if "policy drop" not in input_rules:
                        problems.append(f"input-filter:{index}")
                except LabError:
                    problems.append(f"network-check:{index}")
        for index in range(count + 1, MAX_NODES + 1):
            for name in (f"sil-nat-node-{index}", f"sil-nat-space-{index}", f"sil-nat-router-{index}"):
                current = self._container(name)
                if current and (current.running or current.stopping):
                    problems.append(f"excess-running:{name}")
        if not count:
            relay = self._container("sil-nat-relay")
            if relay and relay.running:
                problems.append("excess-running:sil-nat-relay")
        rpc = self.rpc_probe() if count else {"status": "disabled"}
        if count and rpc.get("status") not in {"ready", "external"}:
            problems.append("rpc-gateway-unavailable")
        if count and rpc.get("cooldown_remaining_s", 0) > 0:
            problems.append("rpc-upstream-cooldown")
        collector = _systemctl_state("silicium-nat-collector.service")
        return {"unit": unit_state, "desired": count, "healthy": not problems,
                "problems": problems, "collector": collector, "rpc": rpc}


def _systemctl_state(unit: str) -> str:
    result = subprocess.run(["systemctl", "--user", "is-active", unit],
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    return result.stdout.strip() or "inactive"


def _systemctl(*args: str) -> None:
    result = subprocess.run(["systemctl", "--user", *args],
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode:
        raise LabError(f"systemctl --user {' '.join(args)} failed (exit {result.returncode})")


def _service_active() -> bool:
    return _systemctl_state(UNIT_NAME) == "active"


def _wait_for_health(manager: LabManager, timeout: int = 180) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = manager.health(_systemctl_state(UNIT_NAME))
        if state["healthy"]:
            return state
        time.sleep(2)
    raise LabError("lab did not reach a healthy state before timeout; run `sil-nat-lab status`")


def _install_service(manager: LabManager) -> None:
    template = pathlib.Path(__file__).with_name("silicium-nat-lab.service.in").read_text()
    project = str(manager.root).replace("\\", "\\\\").replace(" ", "\\x20")
    unit_text = template.replace("@PROJECT_ROOT@", project)
    unit_dir = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", pathlib.Path.home() / ".config")) / "systemd/user"
    unit_dir.mkdir(parents=True, exist_ok=True)
    collector_template = pathlib.Path(__file__).with_name("silicium-nat-collector.service")
    collector_unit = unit_dir / "silicium-nat-collector.service"
    collector_unit.write_text(collector_template.read_text())
    os.chmod(collector_unit, 0o644)
    rpc_template = pathlib.Path(__file__).with_name("silicium-nat-rpc.service.in")
    rpc_unit = unit_dir / "silicium-nat-rpc.service"
    rpc_unit.write_text(rpc_template.read_text().replace("@PROJECT_ROOT@", project))
    os.chmod(rpc_unit, 0o644)
    unit_path = unit_dir / UNIT_NAME
    temp = unit_path.with_suffix(".tmp")
    temp.write_text(unit_text)
    os.chmod(temp, 0o644)
    os.replace(temp, unit_path)

    bin_dir = pathlib.Path.home() / ".local/bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    wrapper = bin_dir / WRAPPER_NAME
    target = pathlib.Path(__file__).with_name("sil-nat-lab").resolve()
    if wrapper.exists() and not wrapper.is_symlink():
        raise LabError(f"refusing to overwrite existing executable {wrapper}")
    if wrapper.is_symlink():
        wrapper.unlink()
    wrapper.symlink_to(target)

    manager.set_desired_count(manager.desired_count())
    _systemctl("daemon-reload")
    _systemctl("enable", "--now", UNIT_NAME)
    _wait_for_health(manager)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    manager = LabManager()
    if not argv or argv[0] not in {"install", "start", "stop", "scale", "status", "serve"}:
        print("usage: sil-nat-lab install|start|stop|scale N|status", file=sys.stderr)
        return 2
    action = argv.pop(0)
    try:
        if action == "install":
            _install_service(manager)
            print("installed and started silicium-nat-lab.service")
        elif action == "start":
            if _service_active():
                _systemctl("kill", "--kill-whom=main", "--signal=SIGUSR2", UNIT_NAME)
            else:
                _systemctl("start", UNIT_NAME)
            report = _wait_for_health(manager)
            print(f"lab healthy: {report['desired']} node(s)")
        elif action == "stop":
            _systemctl("stop", UNIT_NAME)
            # Also clean up after a manager failure: systemctl stop may succeed
            # even if its process failed during shutdown.
            manager.stop_all()
            print("lab stopped; identities and data retained")
        elif action == "scale":
            if len(argv) != 1:
                raise LabError("usage: sil-nat-lab scale N")
            try:
                count = int(argv[0])
            except ValueError as exc:
                raise LabError("N must be an integer from 0 to 16") from exc
            manager._validate_count(count)
            manager.set_desired_count(count)
            if _service_active():
                _systemctl("kill", "--kill-whom=main", "--signal=SIGUSR1", UNIT_NAME)
                report = _wait_for_health(manager)
                print(f"lab healthy: {report['desired']} node(s)")
            else:
                print(f"desired node count saved: {count}; run `sil-nat-lab start` to apply")
        elif action == "status":
            report = manager.health(_systemctl_state(UNIT_NAME))
            print(f"service: {report['unit']}\ndesired nodes: {report['desired']}\n"
                  f"collector tunnel: {report['collector']}\nrpc gateway: {report['rpc']['status']}\nhealth: {'healthy' if report['healthy'] else 'degraded'}")
            for problem in report["problems"]:
                print(f"  {problem}")
            return 0 if report["healthy"] else 1
        elif action == "serve":
            return _serve(manager)
    except LabError as exc:
        print(f"sil-nat-lab: {exc}", file=sys.stderr)
        return 1
    return 0


def _serve(manager: LabManager) -> int:
    stop_event = threading.Event()
    wake_event = threading.Event()
    repair_event = threading.Event()

    def on_stop(_signum, _frame):
        stop_event.set()
        wake_event.set()

    def on_reload(_signum, _frame):
        wake_event.set()

    def on_repair(_signum, _frame):
        repair_event.set()
        wake_event.set()

    signal.signal(signal.SIGTERM, on_stop)
    signal.signal(signal.SIGINT, on_stop)
    signal.signal(signal.SIGUSR1, on_reload)
    signal.signal(signal.SIGUSR2, on_repair)
    try:
        count = manager.reconcile(force_network_repair=True)
        print(f"managed NAT lab ready: {count} node(s)", flush=True)
        while not stop_event.is_set():
            signalled = wake_event.wait(20)
            wake_event.clear()
            if stop_event.is_set():
                break
            force_repair = repair_event.is_set()
            repair_event.clear()
            try:
                count = manager.reconcile(force_network_repair=force_repair)
                if signalled:
                    print(f"managed NAT lab reconciled: {count} node(s)", flush=True)
            except LabError as exc:
                print(f"managed NAT lab reconciliation failed: {exc}", file=sys.stderr, flush=True)
                if not signalled:
                    raise
        manager.stop_all()
        print("managed NAT lab stopped; data retained", flush=True)
        return 0
    except LabError as exc:
        print(f"managed NAT lab failed: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
