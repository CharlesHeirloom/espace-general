#!/usr/bin/env python3
"""Generate one static HTML file per page and language, with JSON-LD structured data,
plus sitemap.xml, robots.txt and llms.txt.

Run from the repo root after changing content.js or app.js:
    python3 tools/prerender.py
Needs: python3 + playwright with Chromium (pip install playwright).
The pages still run app.js in the browser; the pre-rendered copy exists so Google
and link previews see real content at real URLs.
"""
import http.server, threading, pathlib, datetime, re
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://espacegeneral.com"
PAGES = ["home", "explore", "work", "events", "hire", "visit"]
LANGS = ["en", "pt"]
TEMPLATE = (ROOT / "tools" / "template.html").read_text()

# ---------------------------------------------------------------------------
# Verified facts for structured data (JSON-LD). Only add what has been confirmed.
#  - Address: confirmed by the owner (Rua Hermenegildo Pulquério 183–201, 2645-089). Email: as published on this website.
#  - Coordinates: Google Maps listing "Espace general" (place_id ChIJ8cfOC0PFHg0RU7zm4eTyu4w).
#  - Open 24/7, free underground parking, CCTV + on-site guard, park: as published on this website.
#  - SAME_AS: Espace General's official social profiles, confirmed by the owner.
#  - Children's playground: opening 19 December 2026, confirmed by the owner (dated amenity below).
# Business names, categories, descriptions, hours and websites come from content.js (window.EG.tenants).
# ---------------------------------------------------------------------------
import json
FACTS = {
    "name": "Espace General",
    "alternateName": "Espace Général",
    "email": "hello@espacegeneral.com",
    "street": "Rua Hermenegildo Pulquério 183–201",
    "postalCode": "2645-089",
    "locality": "Alcabideche",
    "region": "Cascais",
    "country": "PT",
    "lat": 38.7392165,
    "lng": -9.388217,
    "map": "https://www.google.com/maps/search/?api=1&query=Espace+General+Rua+Hermenegildo+Pulquerio+Alcabideche",
}
SAME_AS = ["https://www.instagram.com/espacegeneralnow/"]
DESC = {
    "en": "A contemporary shopping, dining, work and wellness destination in Alcabideche, Cascais, Portugal: restaurants, a grocery market, independent boutiques, Pilates, fitness and private offices, set around a park with free underground parking.",
    "pt": "Um destino contemporâneo de compras, restauração, trabalho e bem-estar em Alcabideche, Cascais: restaurantes, mercearia, lojas independentes, Pilates, fitness e escritórios privados, junto a um jardim e com estacionamento subterrâneo gratuito.",
}
AMENITIES = {
    "en": ["Free underground parking", "Open 24 hours, 7 days a week", "CCTV and on-site security guard 24/7", "Park and walking paths", "Event and pop-up space (275 m²)"],
    "pt": ["Estacionamento subterrâneo gratuito", "Aberto 24 horas, todos os dias", "Videovigilância e vigilante no local 24 horas", "Jardim e caminhos pedonais", "Espaço para eventos e lojas pop-up (275 m²)"],
}
PLAYGROUND = {"from": "2026-12-19", "name": {"en": "Children's playground", "pt": "Parque infantil"}}
# Schema.org type per business (by name); falls back to the Explore category.
TYPE_BY_NAME = {
    "BARRO": "Restaurant",
    "PUBLIC": "Restaurant",
    "Heirloom Market": "GroceryStore",
    "Lote 4 by Rory · Boutique": "ClothingStore",
    "Lote 4 by Rory · Design": "HomeGoodsStore",
    "Sabores Franceses": "LiquorStore",
    "Prescription Pilates": "ExerciseGym",
    "BIGG Cascais": "ExerciseGym",
    "Alinea": "Dentist",
    "Regus HQ": "LocalBusiness",
}
TYPE_BY_CAT = {"dine": "FoodEstablishment", "shop": "Store", "wellness": "HealthAndBeautyBusiness", "work": "LocalBusiness"}
EXTRA_BY_NAME = {"PUBLIC": {"servesCuisine": "Pizza"}}
DAY = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday", "Fri": "Friday", "Sat": "Saturday", "Sun": "Sunday"}
ORDER = list(DAY)

def opening_hours(text):
    """'Mon–Fri 08:30–18:00 · Sat 10:00–16:00' -> openingHoursSpecification list, or None if not parseable."""
    specs = []
    for seg in text.split("·"):
        m = re.fullmatch(r"\s*(Mon|Tue|Wed|Thu|Fri|Sat|Sun)(?:[–-](Mon|Tue|Wed|Thu|Fri|Sat|Sun))?\s+(.+?)\s*", seg)
        if not m: return None
        a, b = ORDER.index(m[1]), ORDER.index(m[2] or m[1])
        days = [DAY[d] for d in ORDER[a:b + 1]]
        for rng in m[3].split("&"):
            t = re.fullmatch(r"\s*(\d\d:\d\d)[–-](\d\d:\d\d)\s*", rng)
            if not t: return None
            specs.append({"@type": "OpeningHoursSpecification", "dayOfWeek": days, "opens": t[1], "closes": t[2]})
    return specs or None

def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def address():
    return {"@type": "PostalAddress", "streetAddress": FACTS["street"], "postalCode": FACTS["postalCode"],
            "addressLocality": FACTS["locality"], "addressRegion": FACTS["region"], "addressCountry": FACTS["country"]}

def structured_data(eg, page, lang, title, desc, url):
    i = 1 if lang == "pt" else 0
    place_id = SITE + "/#place"
    abs_ = lambda u: u if u.startswith("http") else SITE + u
    tenants = []
    for t in eg["tenants"]:
        typ = TYPE_BY_NAME.get(t["name"], TYPE_BY_CAT.get(t["cat"], "LocalBusiness"))
        e = {"@type": typ, "@id": f"{SITE}/#{slug(t['name'])}", "name": t["name"],
             "description": t["desc"][i].rstrip("."), "address": address(),
             "containedInPlace": {"@id": place_id}}
        u = t.get("url")
        if u:
            if "instagram.com" in u or "facebook.com" in u: e["sameAs"] = [u]
            else: e["url"] = u
        keys = t.get("gallery") or ([t["photo"]] if t.get("photo") else [])
        if keys: e["image"] = [abs_(eg["photos"][k]["src"]) for k in keys if k in eg["photos"]]
        hrs = opening_hours(t["hours"][0]) if t.get("hours") else None
        if hrs: e["openingHoursSpecification"] = hrs
        if t.get("phone"): e["telephone"] = "+351 " + t["phone"]
        if t.get("email"): e["email"] = t["email"]
        e.update(EXTRA_BY_NAME.get(t["name"], {}))
        tenants.append(e)
    center = {
        "@type": "ShoppingCenter", "@id": place_id, "name": FACTS["name"], "alternateName": FACTS["alternateName"],
        "url": SITE + "/", "description": DESC[lang], "email": FACTS["email"],
        "slogan": "This must be the place.",
        "logo": SITE + "/assets/sideways-logo.jpg",
        "image": [SITE + "/assets/new/DSC07342.jpg", SITE + "/assets/DJI_20260521115933_0013_D.webp"],
        "address": address(),
        "geo": {"@type": "GeoCoordinates", "latitude": FACTS["lat"], "longitude": FACTS["lng"]},
        "hasMap": FACTS["map"],
        "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "dayOfWeek": list(DAY.values()), "opens": "00:00", "closes": "23:59"}],
        "publicAccess": True, "isAccessibleForFree": True,
        "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": n, "value": True} for n in AMENITIES[lang]]
                          + [{"@type": "LocationFeatureSpecification", "name": PLAYGROUND["name"][lang], "value": True, "validFrom": PLAYGROUND["from"]}],
        "containsPlace": [{"@id": e["@id"]} for e in tenants],
    }
    if SAME_AS: center["sameAs"] = SAME_AS
    website = {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": "Espace General",
               "inLanguage": ["en", "pt-PT"], "publisher": {"@id": place_id}}
    webpage = {"@type": "WebPage", "@id": url + "#webpage", "url": url, "name": title, "description": desc,
               "inLanguage": "pt-PT" if lang == "pt" else "en", "isPartOf": {"@id": SITE + "/#website"},
               "about": {"@id": place_id}}
    if page == "explore":
        webpage["mainEntity"] = {"@type": "ItemList", "name": title, "numberOfItems": len(tenants),
                                 "itemListElement": [{"@type": "ListItem", "position": n + 1, "item": {"@id": e["@id"]}} for n, e in enumerate(tenants)]}
    if page != "home":
        home = SITE + ("/pt/" if lang == "pt" else "/")
        webpage["breadcrumb"] = {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Espace General", "item": home},
            {"@type": "ListItem", "position": 2, "name": title.split(" · ")[0], "item": url}]}
    graph = {"@context": "https://schema.org", "@graph": [center, *tenants, website, webpage]}
    return '<script type="application/ld+json">' + json.dumps(graph, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"

def path(page, lang):
    return ("/pt" if lang == "pt" else "") + ("/" if page == "home" else f"/{page}/")

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split("?")[0]
        if "." not in p.rsplit("/", 1)[-1]:      # any page route -> template
            body = TEMPLATE.encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        else:
            super().do_GET()

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_address[1]}"

written = []
pages_info = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=None) if False else p.chromium.launch()
    for lang in LANGS:
        for page in PAGES:
            pg = b.new_page(viewport={"width": 1280, "height": 900})
            pg.goto(base + path(page, lang), wait_until="load")
            pg.wait_for_selector("#main h1")
            info = pg.evaluate("""() => ({eg: window.EG, title: document.title,
                desc: document.querySelector('meta[name=description]').content,
                url: document.querySelector('link[rel=canonical]').href})""")
            html = "<!doctype html>\n" + pg.evaluate("document.documentElement.outerHTML")
            pg.close()
            ld = structured_data(info["eg"], page, lang, info["title"], info["desc"], info["url"])
            html = re.sub(r'<script type="application/ld\+json">.*?</script>', "", html, flags=re.S)
            html = html.replace("</head>", ld + "</head>", 1)
            pages_info.append((page, lang, info))
            out = ROOT / path(page, lang).strip("/") / "index.html" if path(page, lang) != "/" else ROOT / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(html)
            written.append((page, lang))
    b.close()

# legacy URL stubs: /en/, /en/<page>/, /pt/<page>/ for old home aliases -> redirect to the clean URL
def stub(dest_dir, target):
    d = ROOT / dest_dir; d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(
        f'<!doctype html><html><head><meta charset="utf-8"><title>Espace General</title>'
        f'<meta name="robots" content="noindex"><link rel="canonical" href="{SITE}{target}">'
        f'<meta http-equiv="refresh" content="0; url={target}"></head>'
        f'<body><a href="{target}">Espace General</a></body></html>')
for page in PAGES:
    stub(f"en/{page}", path(page, "en"))
stub("en", "/")
stub("pt/home", "/pt/")

today = datetime.date.today().isoformat()
urls = []
for page in PAGES:
    for lang in LANGS:
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{SITE}{path(page, l)}"/>' for l in LANGS)
        alts += f'<xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{path(page, "en")}"/>'
        urls.append(f"<url><loc>{SITE}{path(page, lang)}</loc><lastmod>{today}</lastmod>{alts}</url>")
(ROOT / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
    'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(urls) + "\n</urlset>\n")
BOTS = ["Googlebot", "Google-Extended", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "GPTBot", "PerplexityBot", "Perplexity-User", "Claude-SearchBot", "Claude-User", "ClaudeBot", "Applebot", "Applebot-Extended", "DuckDuckBot"]
robots = "".join(f"User-agent: {b}\n" for b in BOTS) + "Allow: /\nDisallow: /tools/\n\nUser-agent: *\nAllow: /\nDisallow: /tools/\n\n" + f"Sitemap: {SITE}/sitemap.xml\n"
(ROOT / "robots.txt").write_text(robots)

# llms.txt: a plain-text summary for AI assistants, built from the same data as the pages
eg = next(info["eg"] for pg_, l, info in pages_info if l == "en")
lines = ["# Espace General", "", f"> {DESC['en']}", "",
         f"Address: {FACTS['street']}, {FACTS['postalCode']} {FACTS['locality']}, {FACTS['region']}, Portugal",
         f"Email: {FACTS['email']}", "Open 24/7. Free underground parking. Children's playground opening 19 December 2026. Individual business hours below.", "",
         "Instagram: " + ", ".join(SAME_AS), "",
         "## Pages", ""]
for pg_, l, info in pages_info:
    if l == "en": lines.append(f"- [{info['title']}]({info['url']}): {info['desc']}")
lines += ["", "## Businesses at Espace General", ""]
cats = eg["categories"]
for t in eg["tenants"]:
    link = f" — {t['url']}" if t.get("url") else ""
    lines.append(f"- **{t['name']}** ({cats[t['cat']][0]}): {t['desc'][0].rstrip('.')}. Hours: {t['hours'][0]}{link}")
lines += ["", "Portuguese version: " + SITE + "/pt/", ""]
(ROOT / "llms.txt").write_text("\n".join(lines))
print(f"wrote {len(written)} pages (with JSON-LD), sitemap.xml, robots.txt, llms.txt")
