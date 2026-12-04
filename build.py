"""Build the blog into _site/.

    pip install -r requirements.txt
    python build.py            # writes _site/
    python -m http.server -d _site

Posts are Markdown files in posts/ with YAML front matter:

    ---
    title: ...
    date: 2026-12-04
    description: one sentence for search results and link previews
    tags: [postgresql, rag]
    slug: korean-hybrid-search-postgresql
    ---
"""

from __future__ import annotations

import datetime as dt
import html
import re
import shutil
from pathlib import Path

import markdown
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pygments.formatters import HtmlFormatter

ROOT = Path(__file__).parent
OUT = ROOT / "_site"
SITE = yaml.safe_load((ROOT / "site.yml").read_text(encoding="utf-8"))
KST = dt.timezone(dt.timedelta(hours=9))


def load_posts():
    posts = []
    for path in sorted((ROOT / "posts").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
        if not match:
            raise SystemExit(f"{path}: missing front matter")
        meta = yaml.safe_load(match.group(1))
        if meta.get("draft"):
            continue
        md = markdown.Markdown(
            extensions=["fenced_code", "codehilite", "tables", "toc", "footnotes", "attr_list"],
            extension_configs={
                "codehilite": {"guess_lang": False, "css_class": "hl"},
                "toc": {"permalink": "#", "permalink_title": "이 제목으로 연결"},
            },
        )
        body = md.convert(match.group(2))
        date = meta["date"]
        if isinstance(date, str):
            date = dt.date.fromisoformat(date)
        words = len(re.sub(r"<[^>]+>", "", body))
        posts.append(
            {
                **meta,
                "date": date,
                "body": body,
                "url": f"/posts/{meta['slug']}/",
                "reading_minutes": max(1, round(words / 600)),
                "tags": meta.get("tags", []),
            }
        )
    posts.sort(key=lambda p: p["date"], reverse=True)
    return posts


def _as_date(value) -> dt.date:
    return dt.date.fromisoformat(value) if isinstance(value, str) else value


def rfc3339(date: dt.date) -> str:
    return dt.datetime.combine(date, dt.time(9, 0), KST).isoformat()


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]))
    env.globals.update(site=SITE, now=dt.datetime.now(KST))
    posts = load_posts()

    def write(rel: str, content: str):
        path = OUT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    write("index.html", env.get_template("index.html").render(posts=posts, page={"url": "/"}))
    for post in posts:
        write(post["url"].strip("/") + "/index.html", env.get_template("post.html").render(post=post, page=post))
    write("about/index.html", env.get_template("about.html").render(page={"url": "/about/", "title": "소개"}))
    write("404.html", env.get_template("404.html").render(page={"url": "/404.html", "title": "페이지 없음"}))

    write("assets/highlight.css", HtmlFormatter(style="github-dark").get_style_defs(".hl"))

    updated = rfc3339(posts[0]["date"]) if posts else rfc3339(dt.date.today())
    entries = "".join(
        f"""
  <entry>
    <title>{html.escape(p['title'])}</title>
    <link href="{SITE['url']}{p['url']}"/>
    <id>{SITE['url']}{p['url']}</id>
    <published>{rfc3339(p['date'])}</published>
    <updated>{rfc3339(_as_date(p.get('updated', p['date'])))}</updated>
    <summary>{html.escape(p['description'])}</summary>
    <content type="html">{html.escape(p['body'])}</content>
  </entry>"""
        for p in posts
    )
    write(
        "feed.xml",
        f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="ko">
  <title>{html.escape(SITE['title'])}</title>
  <subtitle>{html.escape(SITE['description'])}</subtitle>
  <link href="{SITE['url']}/feed.xml" rel="self"/>
  <link href="{SITE['url']}/"/>
  <id>{SITE['url']}/</id>
  <updated>{updated}</updated>
  <author><name>{html.escape(SITE['author'])}</name></author>{entries}
</feed>
""",
    )
    urls = ["/", "/about/"] + [p["url"] for p in posts]
    write(
        "sitemap.xml",
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{SITE['url']}{u}</loc></url>\n" for u in urls)
        + "</urlset>\n",
    )
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE['url']}/sitemap.xml\n")
    if SITE.get("domain"):
        write("CNAME", SITE["domain"] + "\n")
    print(f"built {len(posts)} posts into {OUT}")


if __name__ == "__main__":
    build()
