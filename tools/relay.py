#!/usr/bin/env python3
"""Read-only relay task validator and next-task selector (stdlib only)."""
import argparse
import json
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "docs" / "relay" / "TASKS.json"
STATES = {"pending", "in_progress", "blocked", "done"}

def load():
    data = json.loads(PATH.read_text(encoding="utf-8"))
    if data.get("schema") != 1 or data.get("branch") != "develop":
        raise ValueError("Unsupported task schema or branch")
    tasks = data["tasks"]
    by_id = {t["id"]: t for t in tasks}
    if not tasks or len(by_id) != len(tasks):
        raise ValueError("Empty or duplicate tasks")
    for t in tasks:
        if t["status"] not in STATES:
            raise ValueError(f"Invalid state: {t['id']}")
        if any(d not in by_id for d in t["deps"]):
            raise ValueError(f"Unknown dependency: {t['id']}")
        if t["status"] == "done" and (not t["evidence"] or any(by_id[d]["status"] != "done" for d in t["deps"])):
            raise ValueError(f"Done task missing evidence or dependencies: {t['id']}")
        if t["status"] == "blocked" and not t["blocker"]:
            raise ValueError(f"Blocked task missing reason: {t['id']}")
    visiting, visited = set(), set()
    def visit(key):
        if key in visiting:
            raise ValueError(f"Dependency cycle: {key}")
        if key in visited:
            return
        visiting.add(key)
        for d in by_id[key]["deps"]:
            visit(d)
        visiting.remove(key)
        visited.add(key)
    for key in by_id:
        visit(key)
    return tasks, by_id

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["validate", "status", "next"])
    args = parser.parse_args()
    tasks, by_id = load()
    if args.command == "validate":
        print(f"Valid task graph: {len(tasks)} tasks")
    elif args.command == "status":
        for t in tasks:
            print(f"{t['id']} {t['status']:12} {t['title']}")
    else:
        ready = [t for t in tasks if t["status"] in {"pending", "in_progress"} and all(by_id[d]["status"] == "done" for d in t["deps"])]
        ready.sort(key=lambda t: t["status"] != "in_progress")
        if ready:
            print(json.dumps(ready[0], ensure_ascii=False, indent=2))
        else:
            print("No ready tasks. Review blocked tasks or final acceptance.")
if __name__ == "__main__":
    main()
