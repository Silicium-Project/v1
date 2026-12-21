#!/usr/bin/env python3
"""Fail when a cross-language node/collector qualification lacks task provenance."""
import json
import sys
from collections import defaultdict

view = json.load(open(sys.argv[1]))
records = view["records"]
assert not view["truncated"], "incomplete qualification window"
assert len({r["node"] for r in records}) >= 3, "three real reporters required"
jobs = defaultdict(set)
actors = defaultdict(set)
for record in records:
    for event in record["report"]["events"]:
        if event.get("job"):
            jobs[event["job"]].add(event["kind"])
            actors[event["job"]].add(event["actor"])
required = {"job_published", "claim", "execution_started", "execution_finished", "submit", "verify_offer", "attest", "finalize"}
assert any(required <= kinds and len(actors[job]) >= 2 for job, kinds in jobs.items()), jobs
print("Verified three reporters and complete task provenance across actors.")
