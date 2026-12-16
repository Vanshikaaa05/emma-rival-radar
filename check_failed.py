"""Exit 1 if any non-Wakefit brand failed in data/bundle-DATE.json (used to trigger one retry after 429s)."""
import json, sys, os
R = os.path.dirname(os.path.abspath(__file__))
b = json.load(open(os.path.join(R, "data", f"bundle-{sys.argv[1]}.json"), encoding="utf-8"))
bad = [h["brand"] for h in b["health"] if h["status"] == "failed" and h["brandId"] != "wakefit"]
print("failed brands:", bad or "none")
sys.exit(1 if bad else 0)
