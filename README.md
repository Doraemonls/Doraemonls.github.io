# Doraemonls.github.io

Landing page served at <https://doraemonls.github.io/>.

A static `index.html` plus a static blog under `blog/`, with no dependencies.
GitHub Pages is set to **Deploy from a branch → `main` / root**, so pushing to
`main` publishes.

The repo name must stay `Doraemonls.github.io` — that exact name is what makes
GitHub serve it at the domain root rather than under a `/subpath/`.

Editing the homepage: open `index.html` and change it. Its colour tokens
(between the `theme:tokens` markers) are synced from `scripts/theme/tokens.css`
by the blog build, so edit them there.

## Blog

`blog/` holds old posts migrated from the Sina blog and the "猫窝" blog. It is
**generated**, so don't edit it by hand. Edit the sources and regenerate it:

| Path | What |
| --- | --- |
| `content/blog/posts.json` | Post index (title, date, category, source) |
| `content/blog/posts/*.html` | Post bodies |
| `assets/blog/<slug>/` | Post images, referenced relatively so pages work from disk |
| `scripts/build_blog.py` | Generator → `blog/index.html`, `blog/posts/<slug>.html`, `blog/blog.css` |
| `scripts/blog_config.json` | Wording, labels, category → layout |
| `scripts/theme/` | `tokens.css` (shared palette) and `blog.css` |

```sh
python scripts/build_blog.py                            # regenerate blog/
python -m unittest discover -s scripts -p "test_*.py"   # archive checks
```

Python 3, standard library only. The output has no JavaScript and works from
`file://`. Posts go out in batches: a post marked `"draft": true` in
`posts.json` is left out of the build (no page, not listed, skipped by
previous/next).
