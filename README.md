# ai-dev.selfdeveloper01.com

Source of [ai-dev.selfdeveloper01.com](https://ai-dev.selfdeveloper01.com), a blog about Korean search, RAG and LLM agents.

```bash
pip install -r requirements.txt
python build.py                    # writes _site/
python -m http.server -d _site 8000
```

Posts live in `posts/` as Markdown with YAML front matter. Pushing to `main` builds the site with GitHub Actions and deploys it to GitHub Pages.

Text © Rion Hwang. Code samples in posts are MIT unless stated otherwise.
