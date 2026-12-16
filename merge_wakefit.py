"""Fold data/wakefit-today.json into today's snapshot, then recompute health/changes. No network.

Usage: python merge_wakefit.py YYYY-MM-DD
Used when the Wakefit file is uploaded after the daily automatic run.
"""
import json, os, sys, datetime, subprocess
R = os.path.dirname(os.path.abspath(__file__))
date = sys.argv[1]
src = os.path.join(R, "data", "wakefit-today.json")
d = json.load(open(src, encoding="utf-8"))
if str(d.get("collectedAt", ""))[:10] != date:
    sys.exit(f"wakefit-today.json is dated {d.get('collectedAt')}, not {date}. Nothing merged.")
d.update({"id": "wakefit", "error": None, "date": date,
          "fetchedAt": datetime.datetime.now().astimezone().isoformat(timespec="minutes")})
out = os.path.join(R, "data", "snapshots", date)
os.makedirs(out, exist_ok=True)
json.dump(d, open(os.path.join(out, "wakefit.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
subprocess.check_call([sys.executable, os.path.join(R, "collect.py"), date, "--rebuild"])
