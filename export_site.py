"""Export a standalone website: site/index.html + site/data.json.

Run after collect.py each day. Host the whole `site` folder on any web server or
static host; the page re-reads data.json every 10 minutes, so uploading a new
data.json is all a daily refresh needs.
"""
import json, os, glob, shutil
R = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(R, "data"); S = os.path.join(R, "site"); os.makedirs(S, exist_ok=True)
snaps, changes, health = [], [], []
for f in sorted(glob.glob(os.path.join(D, "snapshots", "*", "*.json"))):
    snaps.append(json.load(open(f, encoding="utf-8")))
for f in sorted(glob.glob(os.path.join(D, "bundle-*.json"))):
    b = json.load(open(f, encoding="utf-8"))
    changes += b["changes"]
    health += [{"brandId": h["brandId"], "date": h["date"], "latest": h} for h in b["health"]]
import datetime
json.dump({"generatedAt": datetime.datetime.now().astimezone().isoformat(timespec="minutes"), "snaps": snaps, "changes": changes, "health": health},
          open(os.path.join(S, "data.json"), "w", encoding="utf-8"), ensure_ascii=False)
page = open(os.path.join(R, "radar.html"), encoding="utf-8").read()
open(os.path.join(S, "index.html"), "w", encoding="utf-8").write(
    '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
    '<style>body{margin:0}</style></head><body>' + page + '</body></html>')
print("site ready:", S, len(snaps), "snapshots,", len(changes), "changes")
