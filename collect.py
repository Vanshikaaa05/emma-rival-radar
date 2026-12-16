"""Daily competitor collector for the Emma rival tracker.

Reads public Shopify price feeds for Emma, SleepyCat, Sleepyhead, The Sleep Company
and Sleepwell, merges Wakefit data supplied by the browser step (wakefit blocks scripts),
compares against the previous day, and writes data/bundle-<date>.json with:
  snapshots : one document per brand for today
  changes   : what moved since the last snapshot (prices, offers, new/removed products)
  health    : per-brand extraction health, flagging likely website layout changes

Usage: python collect.py [YYYY-MM-DD]
"""
import json, re, sys, os, time, datetime, urllib.error, html, concurrent.futures as cf
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
UA = {"User-Agent": "Mozilla/5.0 (compatible; EmmaRivalTracker/1.0)"}

BRANDS = [
    {"id": "emma", "name": "Emma", "base": "https://www.emma-sleep.in", "feed": "/products.json"},
    {"coll": True, "id": "sleepycat", "name": "SleepyCat", "base": "https://sleepycat.in", "feed": "/collections/mattresses/products.json"},
    {"coll": True, "id": "sleepyhead", "name": "Sleepyhead", "base": "https://mysleepyhead.com", "feed": "/collections/mattresses/products.json"},
    {"coll": True, "id": "sleepcompany", "name": "The Sleep Company", "base": "https://thesleepcompany.in", "feed": "/collections/mattress/products.json"},
    {"id": "flo", "name": "Flo Mattress", "base": "https://www.flomattress.com", "feed": "/products.json"},
    {"coll": True, "id": "sleepwell", "name": "Sleepwell", "base": "https://www.mysleepwell.com", "feed": "/collections/mattress/products.json"},
]
SKIP = re.compile(r"pillow|protector|topper|bed\b|base|sofa|chair|recliner|cover|sheet|comforter|bundle|combo|gift|pods|baby|kid|\bcot\b", re.I)
OFFER_WORDS = re.compile(r"diwali|festi|sale|code|% ?off|offer|emi|bigdays", re.I)


def get(url, timeout=30, tries=6):
    time.sleep(1.0)
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == tries - 1:
                raise
            time.sleep(6 * (attempt + 1))


def category(title):
    t = title.lower()
    for k, v in [("latex", "latex"), ("hybrid", "hybrid"), ("spring", "spring"), ("grid", "grid"), ("ortho", "orthopedic"),
                 ("memory", "memory foam"), ("foam", "foam")]:
        if k in t:
            return v
    return "other"


def size_table(p):
    """Cheapest price per size (option1), ignoring zero-priced placeholder variants."""
    sizes = {}
    for v in p.get("variants", []):
        try:
            price = float(v.get("price") or 0)
        except ValueError:
            continue
        if price <= 0:
            continue
        size = (v.get("option1") or "Default").strip()
        m = re.search(r"(\d{2})\s*(?:inch|in|\")?\s*x\s*(\d{2})", size, re.I)
        if m and int(m.group(2)) == 60 and 72 <= int(m.group(1)) <= 78:
            size = "Queen"                      # brands that label sizes by dimensions
        mrp = float(v["compare_at_price"]) if v.get("compare_at_price") else None
        cur = sizes.get(size)
        if cur is None or price < cur["price"]:
            sizes[size] = {"size": size, "price": price, "mrp": mrp, "inStock": bool(v.get("available"))}
    return sizes


def is_mattress(b, p):
    t = p["title"]
    if SKIP.search(t):
        return False
    if b.get("coll"):
        return True
    return "mattress" in (t + " " + p.get("product_type", "")).lower()


def rating_from_page(base, handle):
    try:
        page = get(f"{base}/products/{handle}", 30, 2)
    except Exception:
        return None, None, None, []
    rating = reviews = None
    page_prices = []
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page, re.S):
        try:
            j = json.loads(m.group(1))
        except Exception:
            continue
        for node in (j if isinstance(j, list) else [j]):
            offs = node.get("offers") if isinstance(node, dict) else None
            for o in (offs if isinstance(offs, list) else [offs] if offs else []):
                if isinstance(o, dict):
                    for k in ("price", "lowPrice", "highPrice"):
                        try:
                            if o.get(k) is not None:
                                page_prices.append(float(o[k]))
                        except (TypeError, ValueError):
                            pass
            ar = node.get("aggregateRating") if isinstance(node, dict) else None
            if ar:
                try:
                    rating = float(ar.get("ratingValue")); reviews = int(float(ar.get("reviewCount") or ar.get("ratingCount")))
                except Exception:
                    pass
    w = re.search(r"Warranty\s*:?\s*(\d+)\s*Year", page, re.I) or re.search(r"(\d+)[ -]year warranty", page, re.I)
    return rating, reviews, int(w.group(1)) if w else None, page_prices


PLAIN = {}


PLAIN = {}


def site_text(base):
    try:
        page = get(base + "/", 30)
    except Exception:
        return None
    page = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    PLAIN[base] = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())
    PLAIN[base] = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())
    title = re.search(r"<title>(.*?)</title>", page, re.S | re.I)
    parts = [html.unescape(title.group(1).strip())] if title else []
    for chunk in re.split(r"<[^>]+>", page):
        c = " ".join(html.unescape(chunk).split())
        if 12 <= len(c) <= 140 and OFFER_WORDS.search(c) and c not in parts:
            parts.append(c)
        if len(parts) >= 8:
            break
    return parts


def apply_site_facts(base, site):
    txt = PLAIN.get(base, "")
    m = re.search(r"(\d{2,3})[\s-]*(night|day)s?[\s-]*(free[\s-]*)?(trial|risk)", txt, re.I) or re.search(r"(trial|sleep on it)[^.]{0,30}?(\d{2,3})[\s-]*(night|day)", txt, re.I)
    if m:
        site["trialNights"] = int([g for g in m.groups() if g and g.isdigit()][0])
    site["couponCodes"] = sorted({c for c in re.findall(r"\b(?:use\s+)?(?i:code)\s*:?\s*([A-Z][A-Z0-9]{3,15})\b", txt) if c not in ("WITH", "FOR", "AND")})
    site["freeDelivery"] = True if re.search(r"free\s+(delivery|shipping)", txt, re.I) else None
    e = re.search(r"((?:no|zero)[\s-]*cost\s*emi|0%\s*emi)", txt, re.I)
    site["emi"] = e.group(1) + " mentioned on homepage" if e else None


def collect_shopify(b):
    out = {"brand": b["name"], "id": b["id"], "site": {"url": b["base"]}, "products": [], "error": None}
    try:
        feed = json.loads(get(b["base"] + b["feed"] + "?limit=250"))
        prods = feed["products"]
        for p in prods:
            for key in ("title", "handle", "variants"):
                if key not in p:
                    raise ValueError(f"feed schema changed: product has no '{key}'")
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
        return out
    rows, skipped = [], []
    for p in prods:
        if not is_mattress(b, p):
            skipped.append(p["title"])
            continue
        sizes = size_table(p)
        if not sizes:
            skipped.append(p["title"] + " (no priced size)")
            continue
        rows.append((p, sizes))
    with cf.ThreadPoolExecutor(1) as ex:
        extra = list(ex.map(lambda r: rating_from_page(b["base"], r[0]["handle"]), rows))
    for (p, sizes), (rt, rc, wy, pp) in zip(rows, extra):
        q = min((v for k, v in sizes.items() if "queen" in k.lower()), key=lambda v: v["price"], default=None)
        f = min(sizes.values(), key=lambda v: v["price"])
        allp = [v["price"] for v in sizes.values()]
        check = "none" if not pp else ("match" if any(abs(x - y) <= 1 for x in pp for y in allp) else "differs")
        out["products"].append({
            "name": p["title"], "category": category(p["title"]), "url": f"{b['base']}/products/{p['handle']}",
            "queenPrice": q["price"] if q else None, "queenMrp": q["mrp"] if q else None,
            "discountPct": round((1 - q["price"] / q["mrp"]) * 100, 1) if q and q["mrp"] and q["mrp"] > q["price"] else None,
            "fromSize": f["size"], "fromPrice": f["price"], "fromMrp": f["mrp"],
            "sizes": [{"size": v["size"], "price": v["price"]} for v in sizes.values()],
            "rating": rt, "reviewCount": rc, "warrantyYears": wy, "inStock": (q or f)["inStock"], "pageCheck": check})
    out["skipped"] = skipped
    out["site"]["offerText"] = site_text(b["base"])
    txt = PLAIN.get(b["base"], "")
    m = re.search(r"(\d{2,3})[\s-]*(night|day)s?[\s-]*(free[\s-]*)?(trial|risk)", txt, re.I) or re.search(r"(trial|sleep on it)[^.]{0,30}?(\d{2,3})[\s-]*(night|day)", txt, re.I)
    if m:
        out["site"]["trialNights"] = int([g for g in m.groups() if g and g.isdigit()][0])
    codes = sorted({c for c in re.findall(r"\b(?:use\s+)?(?i:code)\s*:?\s*([A-Z][A-Z0-9]{3,15})\b", txt) if c not in ("WITH", "FOR", "AND")})
    out["site"]["couponCodes"] = codes
    out["site"]["freeDelivery"] = True if re.search(r"free\s+(delivery|shipping)", txt, re.I) else None
    e = re.search(r"((?:no|zero)[\s-]*cost\s*emi|0%\s*emi)", txt, re.I)
    out["site"]["emi"] = e.group(1) + " mentioned on homepage" if e else None
    apply_site_facts(b["base"], out["site"])
    return out


def load_wakefit(date):
    path = os.path.join(DATA, "wakefit-today.json")
    if os.path.exists(path):
        d = json.load(open(path, encoding="utf-8"))
        if str(d.get("collectedAt", ""))[:10] == date:
            d["id"] = "wakefit"; d["error"] = None
            return d
    return {"brand": "Wakefit", "id": "wakefit", "site": {"url": "https://www.wakefit.co"}, "products": [],
            "error": "No Wakefit data for today (blocks scripts; needs the browser step)"}


def key(p):
    return p["url"].rstrip("/").split("/")[-1].lower() if "emma-sleep" in p["url"] or "/products/" in p["url"] else p["url"].lower()


def prev_snapshot(date, bid):
    days = sorted(d for d in os.listdir(os.path.join(DATA, "snapshots")) if d < date) if os.path.isdir(os.path.join(DATA, "snapshots")) else []
    for d in reversed(days):
        f = os.path.join(DATA, "snapshots", d, bid + ".json")
        if os.path.exists(f):
            return json.load(open(f, encoding="utf-8"))
    return None


def diff(date, cur, prev):
    ch = []
    def add(kind, sev, msg, **kw):
        ch.append({"date": date, "brand": cur["brand"], "brandId": cur["id"], "kind": kind, "severity": sev, "message": msg, **kw})
    if not prev:
        return ch
    pm = {key(p): p for p in prev["products"]}; cm = {key(p): p for p in cur["products"]}
    for k, p in cm.items():
        o = pm.get(k)
        if not o:
            pr_ = p.get("fromPrice") or p.get("queenPrice")
            add("new_product", "info", f"New product listed: {p['name']} from ₹{pr_:,.0f}" if pr_ else f"New product listed: {p['name']}", product=p["name"])
            continue
        def sz(x):
            t = {v["size"]: v["price"] for v in x.get("sizes", [])}
            return t or ({"Queen": x["queenPrice"]} if x.get("queenPrice") else {})
        a_, b_ = sz(o), sz(p)
        moves = [(k, a_[k], b_[k]) for k in b_ if k in a_ and abs(b_[k] - a_[k]) >= 1]
        if moves:
            big = any(abs(n - m) / m >= 0.1 for _, m, n in moves)
            txt = "; ".join(f"{k} {'cut' if n < m else 'raised'} from ₹{m:,.0f} to ₹{n:,.0f}" for k, m, n in moves[:3])
            add("price_change", "alert" if big else "info", f"{p['name']}: {txt}", product=p["name"], old=moves[0][1], new=moves[0][2])
        if p["rating"] and o["rating"] and abs(p["rating"] - o["rating"]) >= 0.1:
            add("rating_change", "info", f"{p['name']}: rating moved {o['rating']} to {p['rating']}", product=p["name"])
    for k, o in pm.items():
        if k not in cm:
            add("removed_product", "warn", f"Product no longer listed: {o['name']}", product=o["name"])
    ps, cs = prev["site"], cur["site"]
    for fld, label in (("festiveBanner", "Festive banner"), ("couponCodes", "Coupon codes"), ("trialNights", "Trial length"), ("announcementBar", "Announcement bar")):
        if fld in cs and fld in ps and cs.get(fld) != ps.get(fld):
            add("offer_change", "alert", f"{label} changed: {ps.get(fld)!r} → {cs.get(fld)!r}")
    if cs.get("offerText") and ps.get("offerText") and set(cs["offerText"]) != set(ps["offerText"]):
        new = [t for t in cs["offerText"] if t not in ps["offerText"]]
        if new:
            add("offer_change", "alert", "New offer text on homepage: " + " | ".join(new[:3]))
    return ch


def health(cur, prev, date):
    n = len(cur["products"]); priced = sum(1 for p in cur["products"] if p["queenPrice"] or p.get("fromPrice")); rated = sum(1 for p in cur["products"] if p["rating"])
    pc_ = [p.get("pageCheck") for p in cur["products"] if p.get("pageCheck") in ("match", "differs")]
    ver = round(100 * pc_.count("match") / len(pc_)) if pc_ and len(pc_) >= 0.5 * max(n, 1) else None
    froms = [p["fromPrice"] for p in cur["products"] if p.get("fromPrice")]
    h = {"date": date, "brand": cur["brand"], "brandId": cur["id"], "products": n, "pricedPct": round(100 * priced / n) if n else 0,
         "skipped": len(cur.get("skipped", [])), "verifiedPct": ver, "verifiable": len(pc_), "cheapestFrom": min(froms) if froms else None,
         "ratedPct": round(100 * rated / n) if n else 0, "status": "ok", "notes": []}
    if cur.get("error"):
        h["status"] = "failed"; h["notes"].append(cur["error"]); return h
    if n == 0:
        h["status"] = "failed"; h["notes"].append("Read the site but found no mattresses. The page or feed layout has probably changed.")
    if ver is not None and ver < 60:
        h["notes"].append(f"Prices on {100 - ver}% of product pages differ from the price feed; check these by hand.")
    if prev and prev["products"]:
        pn = len(prev["products"]); pp = round(100 * sum(1 for p in prev["products"] if p["queenPrice"] or p.get("fromPrice")) / pn)
        if n < 0.7 * pn:
            h["status"] = "layout_changed"; h["notes"].append(f"Product count fell from {pn} to {n}. Layout or catalogue changed.")
        if h["pricedPct"] < pp - 25:
            h["status"] = "layout_changed"; h["notes"].append(f"Share of products with a price fell from {pp}% to {h['pricedPct']}%. Price extraction may be broken.")
        pr = round(100 * sum(1 for p in prev["products"] if p["rating"]) / pn)
        if h["ratedPct"] < pr - 30:
            h["status"] = "layout_changed" if h["status"] == "ok" else h["status"]; h["notes"].append(f"Share with ratings fell from {pr}% to {h['ratedPct']}%. Review markup may have changed.")
    return h


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
    cur = [collect_shopify(b) for b in BRANDS] + [load_wakefit(date)]
    snaps, changes, healths = [], [], []
    for c in cur:
        c["collectedAt"] = date; c["date"] = date; c["fetchedAt"] = datetime.datetime.now().astimezone().isoformat(timespec="minutes")
        p = prev_snapshot(date, c["id"])
        if not c.get("error"):
            os.makedirs(os.path.join(DATA, "snapshots", date), exist_ok=True)
            json.dump(c, open(os.path.join(DATA, "snapshots", date, c["id"] + ".json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        hh = health(c, p, date); healths.append(hh)
        changes += diff(date, c, p)
        if hh["status"] != "ok":
            changes.append({"date": date, "brand": c["brand"], "brandId": c["id"], "kind": "layout_alert" if hh["status"] == "layout_changed" else "source_failed",
                            "severity": "critical", "message": f"{c['brand']} website: " + " ".join(hh["notes"])})
        snaps.append(c)
    bundle = {"date": date, "snapshots": snaps, "changes": changes, "health": healths}
    json.dump(bundle, open(os.path.join(DATA, f"bundle-{date}.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for h in healths:
        print(h["brand"], h["status"], h["products"], "products", h["pricedPct"], "% priced", h["ratedPct"], "% rated", h["notes"])
    print(len(changes), "changes")


def rebuild(date):
    """Recompute health and changes for `date` from stored snapshots (no network)."""
    snaps, changes, healths = [], [], []
    for b in BRANDS + [{"id": "wakefit"}]:
        f = os.path.join(DATA, "snapshots", date, b["id"] + ".json")
        if not os.path.exists(f):
            continue
        c = json.load(open(f, encoding="utf-8")); p = prev_snapshot(date, c["id"])
        hh = health(c, p, date); healths.append(hh); changes += diff(date, c, p); snaps.append(c)
        if hh["status"] != "ok":
            changes.append({"date": date, "brand": c["brand"], "brandId": c["id"], "kind": "layout_alert" if hh["status"] == "layout_changed" else "source_failed",
                            "severity": "critical", "message": f"{c['brand']} website: " + " ".join(hh["notes"])})
    json.dump({"date": date, "snapshots": snaps, "changes": changes, "health": healths},
              open(os.path.join(DATA, f"bundle-{date}.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("rebuilt", date, len(snaps), "snapshots,", len(changes), "changes")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[2] == "--rebuild":
        rebuild(sys.argv[1])
    else:
        main()
