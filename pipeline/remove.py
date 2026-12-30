#!/usr/bin/env python3
"""Remove an album, or one version of an album, from the site data.

    python3 pipeline/remove.py                      pick from a list
    python3 pipeline/remove.py ALBUM_ID             remove that whole album
    python3 pipeline/remove.py ALBUM_ID --version 2004-2004-remix   remove one version
"""
import argparse, json, os, sys, datetime as dt
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("album_id", nargs="?"); ap.add_argument("--version")
ap.add_argument("--data-dir", default="docs/data"); ap.add_argument("--yes", action="store_true")
a = ap.parse_args()
data = Path(a.data_dir); ip = data / "index.json"
idx = json.loads(ip.read_text())
if not idx["albums"]:
    sys.exit("There are no albums on the site.")
aid = a.album_id
if not aid:
    for i, x in enumerate(idx["albums"], 1):
        print(f"  {i}) {x['artist']} - {x['title']}  ({x['versions']} version{'s' if x['versions'] != 1 else ''})  [{x['id']}]")
    n = input("Number to remove (Enter to cancel): ").strip()
    if not n: sys.exit("Cancelled.")
    if not (n.isdigit() and 1 <= int(n) <= len(idx["albums"])): sys.exit("Not a valid number.")
    aid = idx["albums"][int(n) - 1]["id"]
entry = next((x for x in idx["albums"] if x["id"] == aid), None)
if not entry: sys.exit(f"No album with id {aid}.")
ap_ = data / entry["file"]; album = json.loads(ap_.read_text())
if a.version:
    vs = [v for v in album["versions"] if v["id"] != a.version]
    if len(vs) == len(album["versions"]): sys.exit("No such version. Versions: " + ", ".join(v["id"] for v in album["versions"]))
    what = f"version {a.version} of {album['title']}"
elif not a.album_id and len(album["versions"]) > 1 and not a.yes:
    for i, v in enumerate(album["versions"], 1): print(f"  {i}) {v['year']} {v['label']}")
    n = input("Version number to remove, or Enter to remove the WHOLE album: ").strip()
    if n.isdigit() and 1 <= int(n) <= len(album["versions"]):
        a.version = album["versions"][int(n) - 1]["id"]
        vs = [v for v in album["versions"] if v["id"] != a.version]
        what = f"version {a.version} of {album['title']}"
    else:
        vs = None; what = f"the whole album {album['title']}"
else:
    vs = None; what = f"the whole album {album['title']}"
if not a.yes and input(f"Remove {what}? Type yes to confirm: ").strip().lower() != "yes": sys.exit("Cancelled.")
now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
if vs:
    album["versions"] = vs; ap_.write_text(json.dumps(album, indent=2, ensure_ascii=False) + "\n")
    entry["versions"] = len(vs)
else:
    ap_.unlink()
    if album.get("cover") and (data / album["cover"]).exists(): (data / album["cover"]).unlink()
    idx["albums"] = [x for x in idx["albums"] if x["id"] != aid]
idx["updated"] = now; ip.write_text(json.dumps(idx, indent=2, ensure_ascii=False) + "\n")
print("Removed " + what + ". Run ./publish.sh to update the live site.")
