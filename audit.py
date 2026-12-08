"""Read-only catalog withdrawal audit using publisher-supplied snapshot data."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys


def need(condition, message):
    if not condition:
        raise ValueError(message)


def atom(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def names(value, label):
    need(isinstance(value, list) and all(map(atom, value)), f"{label}: expected ID array")
    need(len(set(value)) == len(value), f"{label}: duplicate ID")
    return set(value)


def records(data, key):
    value = data.get(key)
    need(isinstance(value, list) and all(isinstance(item, dict) for item in value),
         f"{key}: expected object array")
    return value


def audit(data):
    need(isinstance(data, dict), "expected root object")
    target = names(data.get("withdraw"), "withdraw")
    routes = names(data.get("required_surfaces"), "required_surfaces")
    need(target and routes, "withdraw and required_surfaces must not be empty")
    editions = {}
    asset_owners = defaultdict(set)
    for entry in records(data, "editions"):
        key = entry.get("id")
        need(atom(key) and key not in editions, "editions: invalid or duplicate id")
        aliases = names(entry.get("aliases"), f"{key}.aliases")
        assets = names(entry.get("assets"), f"{key}.assets")
        for asset in assets:
            asset_owners[asset].add(key)
        editions[key] = aliases
    need(target <= editions.keys(), "withdraw: unknown edition: " + ", ".join(sorted(target - editions.keys())))
    status = {}
    for entry in records(data, "coverage"):
        surface, state = entry.get("surface"), entry.get("status")
        need(atom(surface) and surface in routes and surface not in status,
             "coverage: invalid, unexpected, or duplicate surface")
        need(state in ("complete", "partial", "failed"), "coverage: invalid status")
        status[surface] = state
    incidents = []
    for surface in sorted(routes):
        if status.get(surface) != "complete":
            incidents.append({"kind": "incomplete_scan", "surface": surface,
                              "status": status.get(surface, "missing")})
    alias_owners = defaultdict(set)
    for key, aliases in editions.items():
        for alias in aliases:
            alias_owners[alias].add(key)
    ids = set()
    kinds = {"edition": {key: {key} for key in editions},
             "alias": alias_owners, "asset": asset_owners}
    for item in records(data, "references"):
        surface, ref = item.get("surface"), item.get("ref")
        kind, value, state = item.get("kind"), item.get("value"), item.get("state")
        need(atom(surface) and surface in routes and atom(ref), "references: invalid surface or ref")
        need(atom(kind) and kind in kinds and atom(value), "references: invalid kind or value")
        need(state in ("live", "inactive"), "references: invalid state")
        identity = (surface, ref)
        need(identity not in ids, f"references: duplicate location {surface}/{ref}")
        ids.add(identity)
        if state == "inactive":
            continue
        owners = kinds[kind].get(value, set())
        withdrawn = owners & target
        preserved = owners - target
        info = {"surface": surface, "ref": ref, "reference_kind": kind, "value": value}
        if not owners:
            incidents.append(dict(info, kind="unknown_live_reference"))
        elif withdrawn:
            finding = "shared_asset_review" if kind == "asset" and preserved else (
                "alias_collision_review" if kind == "alias" and preserved else "withdrawn_reference_live")
            incidents.append(dict(info, kind=finding, withdrawn=sorted(withdrawn),
                                  retained=sorted(preserved)))
    incidents.sort(key=lambda x: (x["surface"], x.get("ref", ""), x["kind"]))
    return {"verdict": "review" if incidents else "clear",
            "withdrawn_editions": sorted(target), "findings": incidents}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"duplicate JSON field {key}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        report = audit(json.loads(args.snapshot.read_text(encoding="utf-8"),
                                  object_pairs_hook=unique_object))
    except (OSError, ValueError, RecursionError) as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
