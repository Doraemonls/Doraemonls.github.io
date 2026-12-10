"""Move blog posts between private and public, and keep the privacy review in sync.

    python scripts/visibility.py publish   SLUG [SLUG ...] [--note TEXT]   private -> public (HTML, images, index entry)
    python scripts/visibility.py unpublish SLUG [SLUG ...] [--note TEXT]   public  -> private
    python scripts/visibility.py approve   SLUG [SLUG ...] [--note TEXT]   keep a flagged public post public
    python scripts/visibility.py flag      SLUG [SLUG ...] --note TEXT     mark a public post "worth a second look"
    python scripts/visibility.py duplicate SLUG --of OTHER_SLUG            keep SLUG private as a copy of OTHER_SLUG
    python scripts/visibility.py report                                    rewrite _private/blog/PRIVACY_REVIEW.md

Every command rewrites the review file. Run scripts/build_blog.py afterwards to regenerate the blog pages.

Decisions are stored on each index entry as  "review": {"decision": public|private|pending, "date": ..., "note": ...}.
The original reason a post was held back stays in "private_reason" (private posts) or "flagged_reason" (published ones).
"""
import argparse, datetime, json, os, re, shutil, sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, 'content', 'blog')
PRIV = os.path.join(ROOT, '_private', 'blog')
PUB_ASSETS = os.path.join(ROOT, 'assets', 'blog')
PRIV_ASSETS = os.path.join(PRIV, 'assets')
REVIEW = os.path.join(PRIV, 'PRIVACY_REVIEW.md')
TODAY = datetime.date.today().isoformat()


def load():
    return (json.load(open(os.path.join(PUB, 'posts.json'), encoding='utf-8')),
            json.load(open(os.path.join(PRIV, 'posts.json'), encoding='utf-8')))


def save(pub, priv):
    for path, idx in ((os.path.join(PUB, 'posts.json'), pub), (os.path.join(PRIV, 'posts.json'), priv)):
        idx.sort(key=lambda e: (e['date'], e['slug']))
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(idx, f, ensure_ascii=False, indent=1)


def find(idx, slug):
    for e in idx:
        if e['slug'] == slug:
            return e
    return None


def move_post(entry, to_public):
    slug = entry['slug']
    src_root, dst_root = (PRIV, PUB) if to_public else (PUB, PRIV)
    src_assets, dst_assets = (PRIV_ASSETS, PUB_ASSETS) if to_public else (PUB_ASSETS, PRIV_ASSETS)
    html = open(os.path.join(src_root, 'posts', slug + '.html'), encoding='utf-8').read()
    # image paths: private posts use ../assets/<slug>/, public posts ../../../assets/blog/<slug>/
    if to_public:
        html = html.replace(f'../assets/{slug}/', f'../../../assets/blog/{slug}/')
    else:
        html = html.replace(f'../../../assets/blog/{slug}/', f'../assets/{slug}/')
    os.makedirs(os.path.join(dst_root, 'posts'), exist_ok=True)
    with open(os.path.join(dst_root, 'posts', slug + '.html'), 'w', encoding='utf-8') as f:
        f.write(html)
    os.remove(os.path.join(src_root, 'posts', slug + '.html'))
    if os.path.isdir(os.path.join(src_assets, slug)):
        if os.path.isdir(os.path.join(dst_assets, slug)):
            shutil.rmtree(os.path.join(dst_assets, slug))
        shutil.move(os.path.join(src_assets, slug), os.path.join(dst_assets, slug))


def cmd_publish(slugs, note):
    pub, priv = load()
    for slug in slugs:
        e = find(priv, slug)
        if not e:
            sys.exit(f'not a private post: {slug}')
        move_post(e, to_public=True)
        priv.remove(e)
        e['visibility'] = 'public'
        if 'private_reason' in e:
            e['flagged_reason'] = e.pop('private_reason')
        e.pop('duplicate_of', None)
        e['review'] = {'decision': 'public', 'date': TODAY, 'note': note or 'approved by owner'}
        pub.append(e)
        print('published', slug, e['title'])
    save(pub, priv)


def cmd_unpublish(slugs, note):
    pub, priv = load()
    for slug in slugs:
        e = find(pub, slug)
        if not e:
            sys.exit(f'not a public post: {slug}')
        move_post(e, to_public=False)
        pub.remove(e)
        e['visibility'] = 'private'
        e['private_reason'] = note or e.pop('flagged_reason', 'unpublished by owner')
        e['review'] = {'decision': 'private', 'date': TODAY, 'note': note or 'unpublished by owner'}
        priv.append(e)
        print('unpublished', slug, e['title'])
    save(pub, priv)


def cmd_review(slugs, decision, note):
    pub, priv = load()
    for slug in slugs:
        e = find(pub, slug)
        if not e:
            sys.exit(f'not a public post: {slug}')
        e['review'] = {'decision': decision, 'date': TODAY if decision != 'pending' else None, 'note': note or ''}
        print(decision, slug, e['title'])
    save(pub, priv)


def cmd_duplicate(slug, of):
    pub, priv = load()
    e = find(priv, slug)
    if not e or not (find(pub, of) or find(priv, of)):
        sys.exit('usage: duplicate PRIVATE_SLUG --of EXISTING_SLUG')
    e['duplicate_of'] = of
    e['review'] = {'decision': 'private', 'date': TODAY, 'note': f'duplicate of {of}; the other copy is the one to publish'}
    save(pub, priv)
    print('kept private as duplicate:', slug, '->', of)


# ---------------------------------------------------------------- review report
GROUPS = OrderedDict([
    ('duplicate', 'Duplicates (kept private; the other copy is the one to publish)'),
    ('draft', 'Unpublished drafts from Sina (草稿箱)'),
    ('sina-private', 'Marked private (私密) on Sina'),
    ('repost', "Reposts of other people's articles ([转载])"),
    ('job', 'Job search / employment'),
    ('family', 'Family'),
    ('home', 'Hometown / home location'),
    ('other', 'Other'),
])


def group_of(e):
    r = e.get('private_reason', '')
    if e.get('duplicate_of'):
        return 'duplicate'
    for key, pat in (('draft', 'draft'), ('sina-private', 'marked private'), ('repost', 'repost'),
                     ('job', 'job'), ('family', 'family'), ('home', 'hometown|home')):
        if re.search(pat, r):
            return key
    return 'other'


def row(e, extra):
    return f"| {e['date']} | {e['title']} | {e['source']} | `{e['slug']}` | {extra.replace('|', '/')} |"


def cmd_report():
    pub, priv = load()
    approved = [e for e in pub if e.get('review', {}).get('decision') == 'public']
    second = [e for e in pub if e.get('review', {}).get('decision') == 'pending']
    lines = [
        '# Privacy review — blog posts',
        '',
        f'_Generated by `python scripts/visibility.py report` on {TODAY}. Do not edit by hand; use the commands below._',
        '',
        'Rule: posts that mention job search / employment, family, or hometown / home location stay private until you approve them.',
        'Private posts live only in `_private/` (git-ignored) and are never read by the blog build.',
        '',
        '| | Count |', '|---|---|',
        f'| Public posts (on the blog) | {len(pub)} |',
        f'| — of which you approved after review | {len(approved)} |',
        f'| — public but worth a second look | {len(second)} |',
        f'| Private posts | {len(priv)} |',
        '',
        '## How to change a decision',
        '',
        '```',
        'python scripts/visibility.py publish   <slug> [<slug> ...]      # private -> public',
        'python scripts/visibility.py unpublish <slug> --note "why"      # public  -> private',
        'python scripts/visibility.py approve   <slug>                   # clear a "second look" flag',
        'python scripts/build_blog.py                                    # then rebuild the blog pages',
        '```',
        '',
        '## 1. Public but worth a second look',
        '',
        'These are on the blog. Approve them, or unpublish them.',
        '',
        '| Date | Title | Source | Slug | Why look again |', '|---|---|---|---|---|',
    ]
    lines += [row(e, e['review'].get('note', '')) for e in sorted(second, key=lambda e: e['date'])] or ['| | _none_ | | | |']
    lines += ['', '## 2. Private — waiting for your decision', '']
    by_group = OrderedDict((k, []) for k in GROUPS)
    for e in sorted(priv, key=lambda e: e['date']):
        by_group[group_of(e)].append(e)
    for key, title in GROUPS.items():
        items = by_group[key]
        if not items:
            continue
        lines += [f'### {title} ({len(items)})', '', '| Date | Title | Source | Slug | Reason |', '|---|---|---|---|---|']
        for e in items:
            reason = e.get('review', {}).get('note') if key == 'duplicate' else e.get('private_reason', '')
            lines.append(row(e, reason or ''))
        lines.append('')
    lines += ['## 3. Decided by you', '', '| Date | Title | Source | Slug | Decision |', '|---|---|---|---|---|']
    decided = [e for e in pub + priv if e.get('review', {}).get('decision') in ('public', 'private') and e.get('review', {}).get('date')]
    for e in sorted(decided, key=lambda e: (e['review']['date'], e['date'])):
        was = e.get('flagged_reason') or e.get('private_reason') or ''
        lines.append(row(e, f"{e['review']['decision']} on {e['review']['date']}" + (f" — {e['review']['note']}" if e['review'].get('note') not in ('', None, 'approved by owner') else '') + (f" (was flagged: {was})" if was and e['review']['decision'] == 'public' else '')))
    lines += ['', '## 4. Images that could not be recovered', '']
    lost = [(e, i) for e in pub + priv for i in e.get('images', []) if i.get('status') == 'missing']
    deco = [x for x in lost if re.search(r'/face/|/misc/gif/', x[1]['source'])]
    lines.append(f'{len(lost)} images are gone: {len(deco)} old emoticons/stickers whose server no longer exists, and these:')
    lines.append('')
    for e, i in lost:
        if (e, i) not in deco:
            lines.append(f"- {e['date']} {e['title']} ({e['visibility']}): {i['source']}")
    dorahut_missing = sum(1 for e in pub + priv if e['source'] == 'dorahut' for i in e.get('images', []) if i.get('status') == 'missing')
    lines += ['', 'The dorahut posts also lost 63 images that the Wayback Machine never archived; they show as "[图片缺失]" placeholders.', '']
    with open(REVIEW, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f'wrote {REVIEW}: {len(pub)} public ({len(second)} to look at again), {len(priv)} private')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['publish', 'unpublish', 'approve', 'flag', 'duplicate', 'report'])
    ap.add_argument('slugs', nargs='*')
    ap.add_argument('--note', default='')
    ap.add_argument('--of', default='')
    a = ap.parse_args()
    if a.command == 'publish':
        cmd_publish(a.slugs, a.note)
    elif a.command == 'unpublish':
        cmd_unpublish(a.slugs, a.note)
    elif a.command == 'approve':
        cmd_review(a.slugs, 'public', a.note or 'approved by owner')
    elif a.command == 'flag':
        if not a.note:
            sys.exit('flag needs --note "why"')
        cmd_review(a.slugs, 'pending', a.note)
    elif a.command == 'duplicate':
        cmd_duplicate(a.slugs[0], a.of)
    cmd_report()


if __name__ == '__main__':
    main()
