#!/usr/bin/env python3
"""Build docs/data/summary.json: one small file with every album's editions.

The home page's overview reads only this file, so it stays fast as the collection grows.
Run by publish.sh. Albums listed in docs/data/held.json are left out of the overview.
An edition can set "type" (original, remaster, remix, vinyl, digital) in its album file;
otherwise the type is read from its label.

The album that leads the site is chosen here. docs/data/settings.json can name one:
{"lead": "nirvana-nevermind"}. With {"lead": "auto"} the highest score wins, see score().
"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "docs" / "data"


def kind(v, first):
    if v.get("type"):
        return v["type"]
    label = v.get("label", "").lower()
    for word in ("remix", "vinyl", "remaster", "original"):
        if word in label:
            return word
    return "original" if first else "reissue"


def rip(v):
    text = (v.get("rip") or {}).get("accuraterip", "").lower()
    return "checked" if text.startswith("all") else "partly" if text.startswith("partly") else "unchecked"


TRUST = {"checked": 1.0, "partly": 0.8, "unchecked": 0.4}


def score(row):
    """How well an album tells the story: a big change, clean rips, several editions.

    The loudness change in dB, times the average trust in its rips. A remix counts for less,
    because the mix changed too. Three or more editions count for more.
    """
    e = row["editions"]
    if "held" in row or len(e) < 2:
        return 0.0
    change = max(abs(v["lufs"] - e[0]["lufs"]) for v in e[1:])
    trust = sum(TRUST[v["rip"]] for v in e) / len(e)
    remix = 0.7 if any(v["type"] == "remix" for v in e) else 1.0
    depth = 1.15 if len(e) >= 3 else 1.0
    return round(change * trust * remix * depth, 2)


def main():
    index = json.loads((DATA / "index.json").read_text())
    held_file = DATA / "held.json"
    held = json.loads(held_file.read_text()) if held_file.exists() else {}
    albums = []
    for a in index["albums"]:
        full = json.loads((DATA / a["file"]).read_text())
        versions = sorted(full["versions"], key=lambda v: v["year"])
        row = {k: a[k] for k in ("id", "title", "artist", "file")}
        if a["id"] in held:
            row["held"] = held[a["id"]]
        row["editions"] = [
            {"year": v["year"], "type": kind(v, i == 0), "lufs": v["metrics"]["lufs"], "rip": rip(v)}
            for i, v in enumerate(versions)
        ]
        albums.append(row)
    settings = DATA / "settings.json"
    want = (json.loads(settings.read_text()) if settings.exists() else {}).get("lead", "auto")
    ranked = sorted((r for r in albums if score(r) > 0), key=score, reverse=True)
    ids = [r["id"] for r in ranked]
    if want != "auto" and want not in ids:
        print(f"  note: lead '{want}' is not available, choosing automatically")
    lead = want if want in ids else (ids[0] if ids else None)
    out = DATA / "summary.json"
    out.write_text(json.dumps({"schema": 1, "lead": lead, "albums": albums}, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"Summary: {len(albums)} albums, {sum('held' in a for a in albums)} held back.")
    print(f"Lead album: {lead} ({'your choice' if want == lead else 'automatic'})")
    for r in ranked[:5]:
        print(f"  {score(r):5.2f}  {r['title']}")


if __name__ == "__main__":
    main()
