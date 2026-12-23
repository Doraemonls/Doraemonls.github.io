import html
import re
import unittest

from build_blog import clean_body, list_page, post_page, publishable


class PublicationTests(unittest.TestCase):
    def test_visibility_and_review_both_required(self):
        public = {'visibility': 'public'}
        self.assertTrue(publishable(public))
        self.assertTrue(publishable(dict(public, review={'decision': 'public'})))
        self.assertFalse(publishable(dict(public, draft=True)))
        self.assertFalse(publishable(dict(public, review={'decision': 'pending'})))
        self.assertFalse(publishable({'visibility': 'private', 'review': {'decision': 'public'}}))
        self.assertFalse(publishable({}))

    def test_omitted_posts_are_unlinked_and_local_emoji_stay_inline(self):
        post = {'images': [{'file': 'smile.gif', 'emoji': True}]}
        raw = '<p><a href="draft.html">See also</a> <img src="images/smile.gif"></p>'
        body = clean_body(raw, post, set(), {})
        self.assertEqual(body, '<p>See also <img src="images/smile.gif" class="emoji"></p>')


class ArchiveListTests(unittest.TestCase):
    def setUp(self):
        self.posts = [
            {'slug': 'older', 'date': '2012-01-01', 'title': 'Older', 'categories': []},
            {'slug': 'same-day-a', 'date': '2018-03-01', 'title': 'A', 'categories': []},
            {'slug': 'middle', 'date': '2012-06-01', 'title': 'Middle', 'categories': []},
            {'slug': 'same-day-b', 'date': '2018-03-01', 'title': 'B', 'categories': []},
        ]
        self.rendered = list_page(self.posts)

    def test_archive_header_contains_only_the_blog_title(self):
        header = re.search(r'<header class="archive-header[^"]*"[^>]*>(.*?)</header>', self.rendered, re.S)
        self.assertIsNotNone(header)
        self.assertEqual(html.unescape(re.sub(r'<[^>]+>', '', header.group(1))).strip(), '博客')
        self.assertNotIn('class="band"', self.rendered)
        self.assertNotIn('class="post-row-tags"', self.rendered)

    def test_all_posts_share_one_newest_first_list_with_full_dates(self):
        lists = re.findall(r'<ol class="post-list"[^>]*>(.*?)</ol>', self.rendered, re.S)
        self.assertEqual(len(lists), 1)
        rows = re.findall(r'<a class="post-row" href="posts/([^"]+)\.html"', lists[0])
        self.assertEqual(rows, ['same-day-b', 'same-day-a', 'middle', 'older'])
        self.assertEqual(
            re.findall(r'id="post-([^"]+)"', lists[0]),
            ['same-day-b', 'same-day-a', 'middle', 'older'],
        )
        dates = re.findall(r'<time datetime="([^"]+)">([^<]+)</time>', lists[0])
        self.assertEqual(dates, [
            ('2018-03-01', '2018-03-01'),
            ('2018-03-01', '2018-03-01'),
            ('2012-06-01', '2012-06-01'),
            ('2012-01-01', '2012-01-01'),
        ])
        self.assertNotIn('class="year"', self.rendered)

    def test_timeline_preserves_unique_year_links_at_first_articles(self):
        timeline = re.search(r'<nav class="archive-timeline"[^>]*>(.*?)</nav>', self.rendered, re.S)
        self.assertIsNotNone(timeline)
        self.assertEqual(re.findall(r'href="#([^"]+)"', timeline.group(1)), ['y2018', 'y2012'])
        targets = re.findall(
            r'<li id="([^"]+)"><a class="post-row" href="posts/([^"]+)\.html"',
            self.rendered,
        )
        self.assertEqual(targets, [('y2018', 'same-day-b'), ('y2012', 'middle')])
        self.assertEqual(self.rendered.count('id="y2018"'), 1)
        self.assertEqual(self.rendered.count('id="y2012"'), 1)


class PostNavigationTests(unittest.TestCase):
    def setUp(self):
        self.post = {'slug': 'current', 'date': '2012-06-01', 'title': 'Current', 'categories': []}
        self.older = {**self.post, 'slug': 'older', 'title': 'Older', 'date': '2012-01-01'}
        self.newer = {**self.post, 'slug': 'newer', 'title': 'Newer', 'date': '2012-12-01'}

    def test_navigation_precedes_body_and_returns_to_exact_list_entry(self):
        body = '<p>Article body</p>'
        rendered = post_page(self.post, self.older, self.newer, body)
        nav = re.search(r'<nav class="post-nav"[^>]*>(.*?)</nav>', rendered, re.S)
        self.assertIsNotNone(nav)
        self.assertIn('href="../index.html#post-current"', nav.group(1))
        self.assertIn('href="older.html" rel="prev"', nav.group(1))
        self.assertIn('href="newer.html" rel="next"', nav.group(1))
        self.assertIn('href="#top"', nav.group(1))
        self.assertLess(nav.start(), rendered.index('<article class="post"'))
        self.assertIn(body, rendered)
        self.assertNotIn('class="archive-note"', rendered)

    def test_post_header_contains_only_title_and_publication_date(self):
        rendered = post_page(self.post, self.older, self.newer, '<p>Body</p>')
        header = re.search(r'<header class="post-header[^"]*"[^>]*>(.*?)</header>', rendered, re.S)
        self.assertIsNotNone(header)
        self.assertEqual(re.sub(r'<[^>]+>', '', header.group(1)).split(), ['Current', '2012-06-01'])
        self.assertIn('<time datetime="2012-06-01">2012-06-01</time>', header.group(1))

    def test_first_and_last_posts_have_no_dead_neighbor_links(self):
        for older, newer, missing, available in [
            (None, self.newer, 'prev', 'next'),
            (self.older, None, 'next', 'prev'),
        ]:
            with self.subTest(missing=missing):
                rendered = post_page(self.post, older, newer, '<p>Body</p>')
                self.assertIn(f'class="post-nav-card {missing} empty" aria-disabled="true"', rendered)
                self.assertNotIn(f'<a class="post-nav-card {missing}"', rendered)
                self.assertIn(f'<a class="post-nav-card {available}"', rendered)
                self.assertNotIn('href=""', rendered)


if __name__ == '__main__':
    unittest.main()
