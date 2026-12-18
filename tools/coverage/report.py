#!/usr/bin/env python3
"""Coverage of one component: global share, critical-path share, and the floors of policy.json.

    report.py <component> <input> [--policy tools/coverage/policy.json] [--summary FILE]

Inputs, by component kind:
  rust  `cargo llvm-cov --json --summary-only` (network, program)
  go    a `go test -coverprofile` file (api)
  web   vitest `json-summary` (web)

Test files are never counted. Exit status 1 when a share is under its floor, so a CI job can fail on
a regression; the targets are reported but never fail the run.
"""
import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_POLICY = Path(__file__).with_name("policy.json")


def is_test_file(path):
    name = path.rsplit("/", 1)[-1]
    return (
        "/tests/" in path
        or "/test-support/" in path
        or name in ("tests.rs", "test_support.rs", "support.rs")
        or name.startswith(("tests_", "test_"))
        or name.endswith(("_tests.rs", "_test.go", ".test.ts", ".spec.ts"))
    )


def rust_files(data):
    for entry in json.load(open(data))["data"][0]["files"]:
        path = entry["filename"].replace("\\", "/")
        lines = entry["summary"]["lines"]
        match = re.search(r"/([^/]+)/src/", path)
        yield path, (match.group(1) if match else ""), lines["covered"], lines["count"]


def go_files(data, prefix):
    totals = {}
    for raw in open(data):
        if raw.startswith("mode:") or not raw.strip():
            continue
        location, statements, hits = raw.rsplit(" ", 2)
        path = location.rsplit(":", 1)[0]
        path = path[len(prefix):] if path.startswith(prefix) else path
        covered, count = totals.get(path, (0, 0))
        totals[path] = (covered + (int(statements) if int(hits) > 0 else 0), count + int(statements))
    for path, (covered, count) in totals.items():
        package = path.rsplit("/", 1)[0] if "/" in path else ""
        yield path, package, covered, count


def web_files(data):
    for path, entry in json.load(open(data)).items():
        path = path.replace("\\", "/")
        if path == "total" or "/src/" not in path:
            continue
        relative = path.split("/src/", 1)[1]
        area = relative.split("/", 1)[0] if "/" in relative else ""
        yield relative, area, entry["lines"]["covered"], entry["lines"]["total"]


def measure(spec, data):
    kind = spec["kind"]
    files = {"rust": lambda: rust_files(data), "go": lambda: go_files(data, spec.get("prefix", "")),
             "web": lambda: web_files(data)}[kind]()
    excluded = spec.get("exclude", [])
    critical = spec["critical"]
    total = [0, 0]
    crit = [0, 0]
    for path, group, covered, count in files:
        if is_test_file(path) or any(path.startswith(e) or group == e or f"/{e}" in path for e in excluded):
            continue
        total[0] += covered
        total[1] += count
        if "*" in critical or group in critical:
            crit[0] += covered
            crit[1] += count
    return crit, total


def share(pair):
    return 100.0 * pair[0] / pair[1] if pair[1] else 0.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("component")
    parser.add_argument("data")
    parser.add_argument("--policy", default=str(DEFAULT_POLICY))
    parser.add_argument("--summary")
    args = parser.parse_args()

    policy = json.load(open(args.policy))
    spec = policy["components"][args.component]
    crit, total = measure(spec, args.data)
    target, floor = policy["target"], spec["floor"]
    rows = [("critical path", crit, target["critical"], floor["critical"]),
            ("global", total, target["global"], floor["global"])]

    failed = False
    out = [f"### Coverage: {args.component}", "", "| scope | lines | share | target | floor | |", "|---|---|---|---|---|---|"]
    for name, pair, goal, minimum in rows:
        value = share(pair)
        ok = value >= minimum
        failed |= not ok
        out.append(f"| {name} | {pair[0]} / {pair[1]} | {value:.1f} % | {goal} % | {minimum} % | {'ok' if ok else 'BELOW FLOOR'} |")
    text = "\n".join(out) + "\n"
    print(text)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
