#!/usr/bin/env python3
"""Generate one static HTML file per page and language, plus sitemap.xml and robots.txt.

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
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=None) if False else p.chromium.launch()
    for lang in LANGS:
        for page in PAGES:
            pg = b.new_page(viewport={"width": 1280, "height": 900})
            pg.goto(base + path(page, lang), wait_until="load")
            pg.wait_for_selector("#main h1")
            html = "<!doctype html>\n" + pg.evaluate("document.documentElement.outerHTML")
            pg.close()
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
(ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /tools/\n\nSitemap: {SITE}/sitemap.xml\n")
print(f"wrote {len(written)} pages, sitemap.xml, robots.txt")
