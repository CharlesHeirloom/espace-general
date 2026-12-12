# Espace General website

Static site for espacegeneral.com (Alcabideche, Cascais).

- `app.js`, `content.js`, `styles.css`: the site (text lives in `content.js`)
- Real page URLs: `/`, `/explore/`, `/work/`, `/events/`, `/hire/`, `/visit/` and the same under `/pt/`. Each has its own HTML file (`index.html`, `explore/index.html`, `pt/explore/index.html`, ...), a pre-rendered copy so Google can read it.
- `tools/prerender.py`: regenerates those HTML files (each with JSON-LD structured data: the ShoppingCenter, every business on the Explore page, the website and the page) plus `sitemap.xml`, `robots.txt` and `llms.txt`. **Run `python3 tools/prerender.py` after editing `content.js` or `app.js`**, then commit. (Needs Python + playwright with Chromium.)
  - Business names, descriptions, hours and websites come from `content.js`. Fixed facts (address, coordinates, email, social profiles) and the Schema.org type of each business are at the top of `tools/prerender.py`. Add official social profiles to `SAME_AS` there once confirmed.
  - Page titles, descriptions and share images are in the `SEO` block of `app.js`.
- `assets/`: photos and video

Hosted with GitHub Pages from the `main` branch. Edit a file, run the prerender step, commit, and the site updates in a minute or two. Visitors always see the live `content.js` text; the pre-rendered copy is for search engines and link previews.

Originally built in ChatGPT Sites (espace-general.singingagave6.chatgpt.site), copied here on 6 Dec 2026.
