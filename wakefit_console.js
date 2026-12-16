// Emma Rival Radar: Wakefit collector. Runs in YOUR browser (no install, no admin rights).
// 1. Open https://www.wakefit.co/mattress   2. Press F12 -> Console tab
// 3. Paste this whole file and press Enter. Wait ~1-2 minutes.
// 4. A file called wakefit-today.json downloads. Upload it to the repo's data/ folder (replace the old one).
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  if (!location.hostname.endsWith("wakefit.co")) { console.error("Open wakefit.co/mattress first."); return; }
  const today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
  for (let i = 0; i < 14; i++) { window.scrollTo(0, document.body.scrollHeight); await sleep(700); }
  const urls = [...new Set([...document.querySelectorAll('a[href*="/mattress/"]')]
    .filter(a => a.innerText.trim() === "Queen").map(a => a.href))];
  console.log("Queen product pages found:", urls.length);
  const body = document.body.innerText;
  const cat = t => { t = t.toLowerCase(); for (const [k, v] of [["latex","latex"],["hybrid","hybrid"],["spring","spring"],["grid","grid"],["ortho","orthopedic"],["memory","memory foam"],["foam","foam"]]) if (t.includes(k)) return v; return "other"; };
  const products = [], warnings = [];
  for (const url of urls) {
    try {
      const html = await (await fetch(url, { credentials: "include" })).text();
      let node = null;
      for (const m of html.matchAll(/<script[^>]*application\/ld\+json[^>]*>([\s\S]*?)<\/script>/g)) {
        try { const j = JSON.parse(m[1]); for (const n of (Array.isArray(j) ? j : [j])) if (n && n["@type"] === "Product") node = n; } catch (e) {}
      }
      if (!node) { warnings.push("no Product data: " + url); continue; }
      const off = Array.isArray(node.offers) ? node.offers[0] : node.offers;
      let price = off && off.price != null ? Number(off.price) : null;
      const mrp = (html.match(/"mrp":\s*(\d+)/) || [])[1];
      const sale = (html.match(/"sale_price":\s*(\d+)/) || [])[1];
      let check = "match";
      if (sale && price != null && Math.abs(Number(sale) - price) > 1) { check = "differs"; warnings.push("price mismatch (check by hand): " + url); price = null; }
      const ar = node.aggregateRating || {};
      const w = html.match(/Warranty\s*:?\s*(\d+)\s*Year/i) || html.match(/(\d+)[ -]year warranty/i);
      const mrpN = mrp ? Number(mrp) : null;
      products.push({
        name: node.name, category: cat(node.name || ""), url,
        queenPrice: price, queenMrp: mrpN,
        discountPct: price && mrpN && mrpN > price ? Math.round((1 - price / mrpN) * 1000) / 10 : null,
        fromSize: "Queen", fromPrice: price, fromMrp: mrpN,
        rating: ar.ratingValue != null ? Number(ar.ratingValue) : null,
        reviewCount: ar.reviewCount != null ? Number(ar.reviewCount) : (ar.ratingCount != null ? Number(ar.ratingCount) : null),
        warrantyYears: w ? Number(w[1]) : null, inStock: null, pageCheck: check
      });
    } catch (e) { warnings.push("fetch failed: " + url); }
    await sleep(900);
  }
  const trial = body.match(/(\d{2,3})[\s-]*nights?/i);
  const codes = [...new Set([...body.matchAll(/\bcode\s*:?\s*([A-Z][A-Z0-9]{3,15})\b/gi)].map(m => m[1].toUpperCase()).filter(c => !["WITH","FOR","AND"].includes(c)))];
  const banner = [...document.querySelectorAll("div,span,p,a")].map(e => e.innerText && e.innerText.trim()).find(t => t && t.length > 15 && t.length < 200 && /code/i.test(t) && /off/i.test(t)) || null;
  const emi = body.match(/(no[\s-]*cost\s*emi[^.\n]{0,60})/i);
  const out = {
    brand: "Wakefit", collectedAt: today,
    site: { url: "https://www.wakefit.co", trialNights: trial ? Number(trial[1]) : null,
      freeDelivery: /free\s+(delivery|shipping)/i.test(body) ? true : null,
      emi: emi ? emi[1].trim() : null, festiveBanner: banner, couponCodes: codes,
      priceNote: codes.length ? "Prices include coupon " + codes[0] : null },
    products
  };
  if (!products.length) { console.error("No products read. Not downloading a file."); return; }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], { type: "application/json" }));
  a.download = "wakefit-today.json"; a.click();
  console.log("Done:", products.length, "products.", warnings.length ? "Warnings:" : "No warnings.", warnings);
})();
