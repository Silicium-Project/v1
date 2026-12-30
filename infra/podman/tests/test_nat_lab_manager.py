import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from nat_lab_manager import Container, LabError, LabManager, Network, Podman, main


class MockPodman:
    def __init__(self):
        self.containers = {}
        self.networks = {}
        self.create_args = {}
        self.network_routes = {}
        self.router_rules = {}
        self.space_rules = {}
        self.calls = []
        self.hosts = {}

    def container(self, name):
        item = self.containers.get(name)
        return Container(item["running"], item.get("labels", {"silicium.lab": "nat"}),
                         item.get("stopping", False)) if item else None

    def network(self, name):
        item = self.networks.get(name)
        return Network({"silicium.lab": "nat"}) if item else None

    def create_network(self, name, subnet, internal=False):
        self.networks[name] = {"subnet": subnet, "internal": internal}
        self.calls.append(("network-create", name, subnet, internal))

    def create_container(self, *args):
        name = args[args.index("--name") + 1]
        self.containers[name] = {"running": True}
        self.create_args[name] = args
        self.calls.append(("create", name))

    def start(self, name):
        self.containers[name]["running"] = True
        self.calls.append(("start", name))

    def stop(self, name):
        self.containers[name]["running"] = False
        self.calls.append(("stop", name))

    def stop_many(self, names, signal_name="SIGINT", timeout=55):
        for name in names:
            self.containers[name]["running"] = False
        self.calls.append(("stop-many", tuple(names), signal_name, timeout))

    def exec(self, name, *args, input_text=None):
        self.calls.append(("exec", name, args, input_text))
        if args == ("cat", "/etc/hosts"):
            return self.hosts.get(name, "127.0.0.1 localhost\n")
        if args == ("sh", "-c", "exec cat > /etc/hosts"):
            self.hosts[name] = input_text

        if args[:4] == ("nft", "list", "table", "ip"):
            return self.router_rules.get(name, "")
        if args[:4] == ("nft", "list", "table", "inet"):
            return self.space_rules.get(name, "")
        if args[:3] == ("ip", "route", "show"):
            return f"default via {self.network_routes.get(name, 'missing')} dev eth0"
        if args[:3] == ("nft", "-f", "-") and input_text:
            if name.startswith("sil-nat-router-"):
                self.router_rules[name] = input_text
            else:
                self.space_rules[name] = input_text
        return ""

    def namespace_tool(self, namespace, *args, input_text=None):
        self.calls.append(("namespace-tool", namespace, args, input_text))
        if args[:3] == ("ip", "route", "replace"):
            self.network_routes[namespace] = args[-1]
        elif args[:3] == ("ip", "route", "show"):
            return f"default via {self.network_routes.get(namespace, 'missing')} dev eth0"
        elif args[:3] == ("nft", "-f", "-") and input_text:
            self.space_rules[namespace] = input_text
        elif args[:3] == ("nft", "list", "table"):
            return self.space_rules.get(namespace, "")
        return ""

    def logs(self, _name):
        return "peer id: 12D3KooWAbCdEfGh123456789abcdefgh"


class NatLabManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.temp.name)
        (self.root / "outputs/nat-lab").mkdir(parents=True)
        self.podman = MockPodman()
        self.manager = LabManager(
            root=self.root,
            podman=self.podman,
            rpc_resolver=lambda: "203.0.113.53",
            rpc_probe=lambda: {"status": "ready", "cooldown_remaining_s": 0},
            sleep=lambda _seconds: None,
        )

    def test_gateway_outage_and_cooldown_are_reported_separately_from_containers(self):
        self.manager.set_desired_count(1)
        self.manager.reconcile()
        self.manager.rpc_probe = lambda: {"status": "unavailable"}
        self.assertIn("rpc-gateway-unavailable", self.manager.health("active")["problems"])
        self.manager.rpc_probe = lambda: {"status": "ready", "cooldown_remaining_s": 5}
        self.assertIn("rpc-upstream-cooldown", self.manager.health("active")["problems"])
        self.manager.rpc_probe = lambda: {"status": "ready", "cooldown_remaining_s": 0}
        self.assertTrue(self.manager.health("active")["healthy"])

    def tearDown(self):
        self.temp.cleanup()

    def test_interrupted_runtime_stop_checks_the_final_state(self):
        podman = Podman()
        with patch.object(podman, "_call", side_effect=LabError("runtime interrupted")):
            with patch.object(podman, "container", return_value=Container(False, {})):
                podman.stop_many(["sil-nat-node-1"])
            with patch.object(podman, "container", return_value=Container(True, {})):
                with self.assertRaises(LabError):
                    podman.stop_many(["sil-nat-node-1"])

    def test_partial_start_failure_repairs_existing_namespace_on_retry(self):
        self.manager.set_desired_count(1)
        original = self.podman.namespace_tool
        def fail_route(namespace, *args, **kwargs):
            if args[:3] == ("ip", "route", "replace"):
                raise LabError("interrupted route setup")
            return original(namespace, *args, **kwargs)
        with patch.object(self.podman, "namespace_tool", side_effect=fail_route):
            with self.assertRaises(LabError):
                self.manager.reconcile()
        self.assertTrue(self.podman.containers["sil-nat-space-1"]["running"])
        self.manager.reconcile()
        self.assertEqual(self.podman.network_routes["sil-nat-space-1"], "10.210.1.254")
        self.assertIn("policy drop", self.podman.space_rules["sil-nat-space-1"])

    def test_lifecycle_signals_target_only_the_manager_not_its_containers(self):
        with patch("nat_lab_manager.LabManager", return_value=self.manager), \
             patch("nat_lab_manager._service_active", return_value=True), \
             patch("nat_lab_manager._wait_for_health", return_value={"desired": 3}), \
             patch("nat_lab_manager._systemctl") as systemctl:
            for args in (["start"], ["scale", "3"]):
                self.assertEqual(main(args), 0)
                self.assertIn("--kill-whom=main", systemctl.call_args.args)
                self.assertEqual(systemctl.call_args.args[0], "kill")

    def test_rpc_resolution_survives_regenerated_hosts_and_preserves_other_aliases(self):
        self.podman.hosts["space"] = "127.0.0.1 localhost\n192.0.2.1 api.devnet.solana.com custom\n"
        self.manager._repair_hosts("space")
        hosts = self.podman.hosts["space"]
        self.assertIn("203.0.113.53 api.devnet.solana.com", hosts)
        self.assertIn("10.77.0.1 dev.siliciumlabs.org", hosts)
        self.assertIn("192.0.2.1 custom", hosts)
        self.assertIn("127.0.0.1 localhost", hosts)
        calls = len(self.podman.calls)
        self.manager._repair_hosts("space")
        self.assertEqual(len(self.podman.calls), calls + 1)
        self.podman.hosts["space"] = "127.0.0.1 localhost\n"
        self.manager._repair_hosts("space")
        self.assertIn("203.0.113.53 api.devnet.solana.com", self.podman.hosts["space"])
        self.manager.set_desired_count(1)
        self.manager.reconcile()
        self.podman.hosts["sil-nat-space-1"] = "127.0.0.1 localhost\n"
        self.assertIn("rpc-resolution:1", self.manager.health("active")["problems"])


    def test_scale_up_adds_distinct_nat_and_scale_down_retains_identity(self):
        self.manager.set_desired_count(8)
        self.assertEqual(self.manager.reconcile(force_network_repair=True), 8)
        original_nodes = {
            name: dict(item) for name, item in self.podman.containers.items()
            if name.startswith("sil-nat-node-")
        }
        sentinel = self.root / "outputs/nat-lab/node-9/identity-preserved"

        self.manager.set_desired_count(9)
        self.assertEqual(self.manager.reconcile(), 9)
        self.assertTrue(self.podman.containers["sil-nat-node-9"]["running"])
        self.assertEqual(self.podman.networks["sil-nat-lan-9"], {
            "subnet": "10.210.9.0/24", "internal": True,
        })
        self.assertIn("--network", self.podman.create_args["sil-nat-router-9"])
        self.assertEqual(self.podman.network_routes["sil-nat-space-9"], "10.210.9.254")
        self.assertIn("ip saddr 10.210.9.0/24", self.podman.router_rules["sil-nat-router-9"])
        self.assertIn('iifname "lo"', self.podman.space_rules["sil-nat-space-9"])
        self.assertNotIn('\\"lo\\"', self.podman.space_rules["sil-nat-space-9"])
        sentinel.write_text("identity fixture; no real key material")
        volume = f"{self.root}/outputs/nat-lab/node-9:/data:Z"
        self.assertIn(volume, self.podman.create_args["sil-nat-node-9"])
        self.assertEqual(
            self.podman.create_args["sil-nat-node-9"][-4:],
            ("--config", "/data/node.toml", "--roles", "worker,verifier"),
        )
        self.assertNotIn("--roles", self.podman.create_args["sil-nat-relay"])

        self.manager.set_desired_count(8)
        self.assertEqual(self.manager.reconcile(), 8)
        self.assertFalse(self.podman.containers["sil-nat-node-9"]["running"])
        self.assertFalse(self.podman.containers["sil-nat-space-9"]["running"])
        self.assertFalse(self.podman.containers["sil-nat-router-9"]["running"])
        self.assertEqual(sentinel.read_text(), "identity fixture; no real key material")
        for name, state in original_nodes.items():
            self.assertTrue(self.podman.containers[name]["running"])
            self.assertEqual(self.podman.containers[name], state)

    def test_existing_config_is_not_overwritten_and_stale_namespace_rejoins(self):
        self.manager.set_desired_count(1)
        self.manager.reconcile()
        config = self.root / "outputs/nat-lab/node-1/node.toml"
        original_config = config.read_text()
        config.write_text("preserve this operator config\n")
        self.podman.containers["sil-nat-space-1"]["running"] = False
        self.manager.reconcile(force_network_repair=True)
        self.assertEqual(config.read_text(), "preserve this operator config\n")
        calls = self.podman.calls
        self.assertIn(("stop", "sil-nat-node-1"), calls)
        self.assertIn(("start", "sil-nat-space-1"), calls)
        self.assertGreaterEqual(sum(c[0] == "start" and c[1] == "sil-nat-node-1" for c in calls), 1)
        self.assertTrue(self.podman.containers["sil-nat-node-1"]["running"])
        self.assertIn("data_dir", original_config)

    def test_unmanaged_name_conflict_and_count_bounds_are_refused(self):
        self.manager.set_desired_count(1)
        self.podman.containers["sil-nat-node-1"] = {"running": True, "labels": {}}
        with self.assertRaisesRegex(LabError, "unmanaged"):
            self.manager.reconcile()
        with self.assertRaisesRegex(LabError, "between 0 and 16"):
            self.manager.set_desired_count(17)

    def test_health_waits_for_excess_container_to_finish_stopping(self):
        self.manager.set_desired_count(0)
        self.podman.containers["sil-nat-space-9"] = {"running": False, "stopping": True}
        with patch("nat_lab_manager._systemctl_state", return_value="active"):
            report = self.manager.health("active")
        self.assertFalse(report["healthy"])
        self.assertIn("excess-running:sil-nat-space-9", report["problems"])


if __name__ == "__main__":
    unittest.main()
