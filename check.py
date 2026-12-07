"""Check quoted evidence against an offline capture; never performs I/O beyond CLI file reads."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ID = re.compile(r"[a-z][a-z0-9-]{0,63}", re.ASCII)
DIGEST = re.compile(r"sha256:[0-9a-f]{64}", re.ASCII)


def exact_object(value, keys, label):
    if not isinstance(value, dict) or value.keys() != set(keys):
        raise ValueError(f"{label}: expected fields {', '.join(keys)}")
    return value


def identifier(value, label):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError(f"{label}: invalid identifier")
    return value


def content(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}: expected nonblank text")
    value.encode("utf-8")  # Reject unpaired surrogate escapes.
    return value


def unique_pairs(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"duplicate JSON key: {key}")
        data[key] = value
    return data


def parse(text):
    def reject_constant(token):
        raise ValueError(f"not a JSON constant: {token}")
    return json.loads(text, object_pairs_hook=unique_pairs, parse_constant=reject_constant)


def snapshot_id(sections):
    """Digest canonical UTF-8 JSON of the section map, preserving exact text."""
    payload = json.dumps(sections, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def check(fixture):
    exact_object(fixture, ("captures", "packets"), "fixture")
    captures, packets = fixture["captures"], fixture["packets"]
    if not isinstance(captures, dict) or not captures:
        raise ValueError("captures: expected a nonempty object")
    if not isinstance(packets, list) or not packets:
        raise ValueError("packets: expected a nonempty list")
    for source, capture in captures.items():
        identifier(source, "capture source")
        exact_object(capture, ("snapshot_id", "sections"), f"capture {source}")
        sections = capture["sections"]
        if not isinstance(sections, dict) or not sections:
            raise ValueError(f"capture {source}: expected nonempty sections")
        for section, text in sections.items():
            identifier(section, f"capture {source} section")
            content(text, f"capture {source} section text")
        if capture["snapshot_id"] != snapshot_id(sections):
            raise ValueError(f"capture {source}: snapshot digest does not match its contents")

    rows, seen = [], set()
    for raw in packets:
        packet = exact_object(raw, ("id", "claim", "citation"), "packet")
        key = identifier(packet["id"], "packet id")
        if key in seen:
            raise ValueError(f"duplicate packet id: {key}")
        seen.add(key)
        content(packet["claim"], f"{key} claim")
        cite = packet["citation"]
        if cite is None:
            status, reason = "missing", "no citation supplied"
        else:
            exact_object(cite, ("source", "snapshot_id", "section", "quote"), f"{key} citation")
            source = identifier(cite["source"], f"{key} citation source")
            section = identifier(cite["section"], f"{key} citation section")
            snapshot = cite["snapshot_id"]
            if not isinstance(snapshot, str) or not DIGEST.fullmatch(snapshot):
                raise ValueError(f"{key}: invalid citation snapshot digest")
            quote = content(cite["quote"], f"{key} citation quote")
            current = captures.get(source)
            if current is None:
                status, reason = "missing", "citation source not supplied"
            elif current["snapshot_id"] != snapshot:
                status, reason = "stale", "citation points to a different snapshot"
            elif section not in current["sections"]:
                status, reason = "missing", "cited section not found"
            elif quote not in current["sections"][section]:
                status, reason = "mismatch", "exact quote not found in cited section"
            else:
                status, reason = "matched", "exact quote found; claim support not assessed"
        rows.append({"id": key, "status": status, "reason": reason})
    counts = {s: sum(r["status"] == s for r in rows)
              for s in ("matched", "stale", "missing", "mismatch")}
    return {"decision": "REVIEW" if counts["matched"] != len(rows) else "MATCHED",
            "counts": counts, "packets": rows, "claim_support_assessed": False}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("fixture", type=Path, help="local UTF-8 JSON fixture")
    args = cli.parse_args(argv)
    try:
        report = check(parse(args.fixture.read_text(encoding="utf-8")))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return int(report["decision"] == "REVIEW")


if __name__ == "__main__":
    sys.exit(main())
