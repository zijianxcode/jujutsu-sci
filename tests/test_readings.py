"""Check both the editorial decisions and the public pages generated from them."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sync_from_source as site


def entries(page):
    source = (ROOT / page).read_text(encoding='utf-8')
    return json.JSONDecoder().raw_decode(source.split('var entries = ', 1)[1])[0]


class ReadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.notes = json.loads((ROOT / 'readings.json').read_text(encoding='utf-8'))
        cls.kept = {k: v for k, v in cls.notes.items() if 'withdrawn' not in v}
        cls.removed = cls.notes.keys() - cls.kept.keys()

    def test_bibliography_and_plain_text(self):
        urls = set()
        identifiers = set()
        for key, note in self.kept.items():
            with self.subTest(record=key):
                for field in ('headline', 'intro', 'sourceTitle', 'venue', 'url'):
                    self.assertTrue(note[field].strip())
                self.assertRegex(note['year'], r'^\d{4}$')
                self.assertTrue(note['authors'] and all(name.strip() for name in note['authors']))
                self.assertNotRegex(json.dumps(note, ensure_ascii=False), '[「」『』]')
                self.assertRegex(note['url'], r'^https://\S+$')
                self.assertNotIn(note['url'], urls)
                urls.add(note['url'])
                for field in ('doi', 'arxiv'):
                    if field in note:
                        value = note[field].lower()
                        self.assertNotIn(value, identifiers)
                        identifiers.add(value)

    def test_static_indexes_agree(self):
        pages = ['papers.html', 'archive.html', 'starred.html']
        pages.extend(meta['file'] for meta in site.DOMAIN_META.values())
        for page in pages:
            rows = entries(page)
            with self.subTest(page=page):
                self.assertEqual(len(rows), len({r['legacy'] for r in rows}))
                keys = {r['source_dir'] for r in rows if r['file_name'] != '角色打星汇总'}
                if page in ('papers.html', 'archive.html'):
                    self.assertTrue(self.kept.keys() <= keys)
                for row in rows:
                    if page == 'starred.html':
                        self.assertGreaterEqual(float(row['session_label'].split('★')[0]), 4)
                        self.assertIn(row['reading']['url'], {n['url'] for n in self.kept.values()})
                    elif row['file_name'] == '论文总结.md' or page != 'archive.html':
                        key = row['source_dir']
                        self.assertNotIn(key, self.removed)
                        if key in self.kept:
                            self.assertEqual(row['reading'], {k: v for k, v in self.kept[key].items() if k != 'corrections'})
                            self.assertEqual(row['original_url'], row['reading']['url'])

    def test_starred_papers_have_the_same_notes_and_separate_rating_links(self):
        papers = {p['original_url']: p for p in entries('papers.html')}
        members = {name: entries(name + '.html') for name in site.MEMBER_META}
        stars = entries('starred.html')
        self.assertTrue(stars)
        for star in stars:
            with self.subTest(url=star['original_url']):
                paper = papers[star['original_url']]
                for field in ('reading', 'content', 'source_dir', 'file_name', 'date'):
                    self.assertEqual(star[field], paper[field])
                self.assertTrue(star['content'].strip())
                self.assertNotIn('## 角色打星', star['content'])
                self.assertTrue(star['ratings'])
                for rating in star['ratings']:
                    member = members[rating['role']][rating['index']]
                    self.assertEqual(member['date'], rating['date'])
                    self.assertGreater(rating['score'], 0)

    def test_reviewed_examples(self):
        papers = {row['reading'].get('doi') or row['reading'].get('arxiv'): row
                  for row in entries('papers.html') if row.get('reading')}
        case = papers['2610.35696']['reading']
        self.assertIn('反思', case['headline'])
        self.assertIn('134', case['intro'])
        self.assertNotIn('晚上十点', ''.join(case['body']))
        lak = papers['10.1145/3785022.3785131']
        self.assertIn('936', lak['reading']['intro'])
        self.assertNotIn('2011-2026', lak['content'])
        self.assertTrue(lak['date'].startswith('2026-04-27'))

    def test_collection_order_preserves_previously_assigned_links(self):
        from datetime import datetime
        records = [
            dict(kind='paper', source_dir='x', title='AI', content='AI',
                 timestamp=datetime(2026, 5, 16), collected_at=datetime(2026, 4, 27, 17)),
            dict(kind='paper', source_dir='y', title='AI', content='AI',
                 timestamp=datetime(2026, 5, 1), collected_at=datetime(2026, 5, 1, 9)),
        ]
        ordered = site.edit_readings(records, {})
        self.assertEqual([row['date'] for row in ordered], ['2026-05-01 09:00', '2026-04-27 17:00'])
        for page in ('论文总结', '全部记录', 'AI'):
            self.assertEqual([row['positions'][page] for row in ordered], [1, 0])

    def test_withdrawal_does_not_change_other_bookmarks_or_remove_members(self):
        records = [
            dict(kind='paper', source_dir='a', title='AI', content='AI'),
            dict(kind='member', source_dir='a', title='Notes', content='AI'),
            dict(kind='paper', source_dir='b', title='AI', content='AI'),
        ]
        kept = site.edit_readings(records, {'a': {'withdrawn': 'duplicate'}})
        self.assertEqual([row['kind'] for row in kept], ['member', 'paper'])
        self.assertEqual(kept[1]['positions']['论文总结'], 1)
        self.assertEqual(kept[1]['positions']['全部记录'], 2)
        self.assertEqual(kept[1]['positions']['AI'], 1)

    def test_unrelated_high_scores_are_not_papers(self):
        papers = [dict(source_dir='a', title='A long research title on interaction')]
        stars = [
            dict(title='综合自评分', session_label='5★ · 1人'),
            dict(title=papers[0]['title'], session_label='3.9★ · 1人'),
            dict(title=papers[0]['title'], session_label='4★ · 1人'),
        ]
        saved = site.published_stars(stars, papers)
        self.assertEqual(saved, stars[2:])
        self.assertEqual(saved[0]['positions']['高星论文'], 2)

    def test_public_archive_links_use_the_shared_reader(self):
        archive = entries('archive.html')
        for kind, page in [('daily', 'meetings.html'), ('weekly', 'discussion.html'), ('review', 'upgrades.html')]:
            with self.subTest(page=page):
                page_rows = entries(page)
                self.assertEqual(
                    [row['source_dir'] for row in page_rows],
                    [row['source_dir'] for row in archive if row['session_type'] == kind],
                )
                markup = (ROOT / page).read_text(encoding='utf-8')
                for hook in ('site-search-utils.js', 'reading.css', 'id="resetFilters"', 'id="closeMenu"'):
                    self.assertIn(hook, markup)
        for row in entries('meetings.html'):
            self.assertFalse(site.empty_daily_template(row['content']))
            self.assertNotIn('XX', row['title'])

    def test_meeting_prompts_do_not_hide_filled_in_notes_or_reassign_bookmarks(self):
        form = '# 2026-03-18 日会记录\n**日期**: 2026-03-18\n## 1. 悠仁：今日调研心得\n（待记录）'
        self.assertTrue(site.empty_daily_template(form))
        filled = form + '\n\n今天对比了两种读屏方式。'
        self.assertFalse(site.empty_daily_template(filled))
        self.assertFalse(site.empty_daily_template(form + '\n论文：一项新研究'))
        items = [dict(kind='other', session_type='daily', content=content) for content in (form, filled)]
        self.assertEqual(site.edit_readings(items, {}), [items[1]])
        self.assertEqual(items[1]['positions']['日会记录'], 1)
        self.assertEqual(items[1]['positions']['全部记录'], 1)
        self.assertEqual(site.classify_session_type('惠-能力进化.md', '周会上说到评审', 'member'), ('', ''))

    def test_chinese_lens_keywords_and_inclusive_calendar_dates(self):
        from datetime import datetime
        papers = [
            dict(kind='paper', title='模型', source_dir=str(day), content='用哪些指标评估？',
                 timestamp=datetime(2026, 5, day, hour, 30))
            for day, hour in [(1, 23), (2, 0), (15, 17)]
        ]
        site.edit_readings(papers, {})
        trends = site.build_trend_filter_cards(papers)
        evaluation = next(item for item in trends if item['name'] == 'Evaluation')
        self.assertEqual((evaluation['count'], evaluation['delta']), (2, 1))
        self.assertEqual(evaluation['href'], 'papers.html?lens=Evaluation&dateRange=14d')
        self.assertTrue(all('Evaluation' in entry['lenses'] for entry in papers))
        self.assertEqual(site.date_window(papers, 3), '2026-05-13 – 2026-05-15')
        self.assertEqual(site.lens_href('UX / HCI'), 'papers.html?lens=UX%20%2F%20HCI')

    def test_leaderboard_and_home_agree_with_paper_headlines_and_old_anchors(self):
        import html
        import re
        papers = {row['legacy']: row['reading']['headline'] for row in entries('papers.html') if row.get('reading')}
        for page in ('index.html', 'ranking.html'):
            markup = (ROOT / page).read_text(encoding='utf-8')
            rows = re.findall(r'<a class="research-package-card ranking-card" href="papers.html#entry-(\d+)">(.*?)</a>', markup, re.S)
            self.assertTrue(rows)
            for legacy, row in rows:
                self.assertIn(html.escape(papers[int(legacy)]), row)
                self.assertNotIn('<a ', row)
                self.assertNotIn('下一步', row)
                self.assertNotRegex(row, '[「」『』]')
