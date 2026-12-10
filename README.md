# Espace General website

Static site for espacegeneral.com (Alcabideche, Cascais).

- `app.js`, `content.js`, `styles.css`: the site (text lives in `content.js`)
- Real page URLs: `/`, `/explore/`, `/work/`, `/events/`, `/hire/`, `/visit/` and the same under `/pt/`. Each has its own HTML file (`index.html`, `explore/index.html`, `pt/explore/index.html`, ...), a pre-rendered copy so Google can read it.
- `tools/prerender.py`: regenerates those HTML files plus `sitemap.xml` and `robots.txt`. **Run `python3 tools/prerender.py` after editing `content.js` or `app.js`**, then commit. (Needs Python + playwright with Chromium.)
- `assets/`: photos and video

Hosted with GitHub Pages from the `main` branch. Edit a file, run the prerender step, commit, and the site updates in a minute or two. Visitors always see the live `content.js` text; the pre-rendered copy is for search engines and link previews.

Originally built in ChatGPT Sites (espace-general.singingagave6.chatgpt.site), copied here on 6 Dec 2026.
