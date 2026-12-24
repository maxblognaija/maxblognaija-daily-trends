import json
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import main


TRENDS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0"><channel>
<item>
  <title>dangote free float compliance ngx</title>
  <ht:approx_traffic>200+</ht:approx_traffic>
  <pubDate>Thu, 24 Dec 2026 09:10:00 -0800</pubDate>
  <ht:picture>https://example.com/pic.jpg</ht:picture>
  <ht:news_item>
    <ht:news_item_title>Dangote refinery reviews shareholding</ht:news_item_title>
    <ht:news_item_url>https://example.com/dangote</ht:news_item_url>
    <ht:news_item_source>Reuters</ht:news_item_source>
  </ht:news_item>
</item>
<item>
  <title>trabzonspor vs sebat genclikspor</title>
  <ht:approx_traffic>2000+</ht:approx_traffic>
  <pubDate>Thu, 24 Dec 2026 08:00:00 -0800</pubDate>
  <ht:news_item>
    <ht:news_item_title>Trabzonspor match preview</ht:news_item_title>
    <ht:news_item_url>https://example.com/match</ht:news_item_url>
    <ht:news_item_source>Sporx</ht:news_item_source>
  </ht:news_item>
</item>
<item>
  <title>nigeria academic publications database launch</title>
  <ht:approx_traffic>200+</ht:approx_traffic>
  <ht:news_item>
    <ht:news_item_title>FG unveils academic database</ht:news_item_title>
    <ht:news_item_url>https://example.com/database</ht:news_item_url>
    <ht:news_item_source>Punch</ht:news_item_source>
  </ht:news_item>
</item>
</channel></rss>"""

TOP_STORIES_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<item>
  <title>Appeal Court Upholds Judgement Sacking Mark-Led ADC Exco - Channels Television</title>
  <link>https://news.google.com/rss/articles/abc</link>
  <pubDate>Thu, 24 Dec 2026 09:10:00 GMT</pubDate>
  <source url="https://example.com">Channels Television</source>
</item>
<item>
  <title>Anambra Launches Digital Skills Programme - Voice of Nigeria</title>
  <link>https://news.google.com/rss/articles/def</link>
  <source url="https://example.com">Voice of Nigeria</source>
</item>
</channel></rss>"""

NEWS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<item><title>How to check BVN in Nigeria - Condia</title><link>https://example.com/1</link><source>Condia</source></item>
<item><title>How to check BVN in Nigeria - Condia</title><link>https://example.com/1b</link><source>Condia</source></item>
<item><title>How to update your BVN phone number - Technext</title><link>https://example.com/2</link><source>Technext</source></item>
<item><title>BVN rules explained - BBC</title><link>https://example.com/3</link><source>BBC</source></item>
</channel></rss>"""


def make_news(n=3):
    return [main.NewsItem(f"Headline {i}", f"Source {i}", f"https://example.com/{i}") for i in range(n)]


def long_body():
    parts = ["<p>" + ("intro context " * 60) + "</p>"]
    for i in range(3):
        parts.append(f"<h2>Section {i} heading</h2>")
        parts.append("<p>" + ("detail text " * 80) + "</p>")
        if i < 2:
            parts.append(f"<h3>Subsection {i} heading</h3>")
            parts.append("<p>" + ("more explanation " * 70) + "</p>")
    return "".join(parts)


class TrendTests(unittest.TestCase):
    def test_parse_trends_rss(self):
        trends = main.parse_trends_rss(TRENDS_XML.encode())
        self.assertEqual(len(trends), 3)
        self.assertEqual(trends[0].topic, "dangote free float compliance ngx")
        self.assertEqual(trends[0].traffic, 200)
        self.assertEqual(trends[0].news[0].source, "Reuters")
        self.assertEqual(trends[0].picture, "https://example.com/pic.jpg")
        self.assertEqual(trends[1].traffic, 2000)
        self.assertEqual(trends[0].started.tzinfo, timezone.utc)

    def test_local_trend_ranks_first(self):
        trends = main.parse_trends_rss(TRENDS_XML.encode())
        ranked = main.rank_trends(trends, prefer_local=True)
        self.assertTrue(ranked[0].trend.topic.startswith("dangote"))
        self.assertTrue(ranked[0].local)
        self.assertIsNone(ranked[0].skip_reason)

    def test_local_preference_can_be_disabled(self):
        trends = main.parse_trends_rss(TRENDS_XML.encode())
        ranked = main.rank_trends(trends, prefer_local=False)
        self.assertEqual(ranked[0].trend.topic, "trabzonspor vs sebat genclikspor")

    def test_recent_history_and_filters_skip(self):
        trends = main.parse_trends_rss(TRENDS_XML.encode())
        seen = {main.normalize_topic("dangote free float compliance ngx")}
        ranked = main.rank_trends(trends, seen_keys=seen, include_terms=("dangote",), history_days=21)
        eligible = [r for r in ranked if r.skip_reason is None]
        self.assertEqual(eligible, [])
        reasons = " ".join(r.skip_reason or "" for r in ranked)
        self.assertIn("posted in the last 21 days", reasons)
        self.assertIn("outside TOPIC_INCLUDE", reasons)

    def test_parse_top_stories(self):
        stories = main.parse_top_stories(TOP_STORIES_XML.encode())
        self.assertEqual(len(stories), 2)
        self.assertEqual(stories[0].topic, "Appeal Court Upholds Judgement Sacking Mark-Led ADC Exco")
        self.assertEqual(stories[0].news[0].source, "Channels Television")
        self.assertEqual(stories[1].topic, "Anambra Launches Digital Skills Programme")

    def test_parse_google_news_rss_counts_all_items(self):
        news, total = main.parse_google_news_rss(NEWS_XML.encode(), limit=2)
        self.assertEqual(total, 4)
        self.assertEqual(len(news), 2)
        self.assertEqual(news[0].title, "How to check BVN in Nigeria")

    def test_parse_bing_news_rss_unwraps_links(self):
        xml = b'''<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:News="https://www.bing.com/news/search?q=x"><channel>
<item><title>Nigeria shuts border crossings</title>
<link>http://www.bing.com/news/apiclick.aspx?ref=FexRss&amp;url=https%3a%2f%2fwww.example.com%2fstory</link>
<source>News</source><News:Source>BBC on MSN</News:Source>
<pubDate>Tue, 22 Dec 2026 01:13:47 GMT</pubDate></item>
<item><title>Second story</title><link>https://example.com/second</link><News:Source>Punch</News:Source></item>
</channel></rss>'''
        news, total = main.parse_bing_news_rss(xml, limit=1)
        self.assertEqual(total, 2)
        self.assertEqual(len(news), 1)
        self.assertEqual(news[0].title, "Nigeria shuts border crossings")
        self.assertEqual(news[0].source, "BBC on MSN")
        self.assertEqual(news[0].url, "https://www.example.com/story")
        self.assertEqual(main.unwrap_bing_link("https://example.com/x"), "https://example.com/x")

    def test_merge_sources_deduplicates(self):
        a = [main.NewsItem("Same headline", "A", "https://example.com/a")]
        b = [main.NewsItem("Same headline", "B", "https://example.com/b"),
             main.NewsItem("Other headline", "C", "https://example.com/c"),
             main.NewsItem("Bad", "D", "javascript:alert(1)")]
        merged = main.merge_news_sources(a, b, limit=6)
        self.assertEqual([x.title for x in merged], ["Same headline", "Other headline"])

    def test_parse_traffic(self):
        self.assertEqual(main.parse_traffic("5,000+"), 5000)
        self.assertEqual(main.parse_traffic("2K+"), 2000)
        self.assertEqual(main.parse_traffic(""), 0)


class TopicRankingTests(unittest.TestCase):
    def test_health_topics_are_always_excluded(self):
        self.assertTrue(main.is_health_topic("how to cure malaria at home"))
        self.assertTrue(main.is_health_topic("new hospital in Lagos"))
        self.assertFalse(main.is_health_topic("how to check bvn"))
        self.assertFalse(main.is_health_topic("how to link nIN to mtn number"))

    def test_competition_bonus_prefers_low_results(self):
        self.assertGreater(main.competition_bonus(2), main.competition_bonus(8))
        self.assertGreater(main.competition_bonus(8), main.competition_bonus(25))
        self.assertGreater(main.competition_bonus(25), main.competition_bonus(100))

    def test_collect_candidates_filters_and_flags_howto(self):
        trends = main.parse_trends_rss(TRENDS_XML.encode())
        stories = main.parse_top_stories(TOP_STORIES_XML.encode())
        howto = ["how to check bvn", "how to cure malaria at home", "how to apply for nelfund grant"]
        candidates = main.collect_topic_candidates(
            trends, stories, howto,
            seen_keys={main.normalize_topic("dangote free float compliance ngx")})
        by_topic = {c.topic: c for c in candidates}
        self.assertIn("posted in the last 21 days", by_topic["dangote free float compliance ngx"].skip_reason or "")
        self.assertIn("health topics are excluded", by_topic["how to cure malaria at home"].skip_reason or "")
        bvn = by_topic["how to check bvn"]
        self.assertIsNone(bvn.skip_reason)
        self.assertTrue(bvn.howto)
        self.assertEqual(bvn.source_kind, "howto")
        self.assertTrue(by_topic["how to apply for nelfund grant"].local)
        self.assertTrue(by_topic["how to check bvn"].howto)

    def test_low_coverage_howto_beats_high_coverage_story(self):
        howto = main.TopicCandidate(topic="how to apply for yeidep grant", key="how to apply for yeidep grant",
                                    source_kind="howto", howto=True, coverage=2)
        story = main.TopicCandidate(topic="big national story", key="big national story",
                                    source_kind="top_story", coverage=80)
        self.assertGreater(main.score_topic_candidate(howto), main.score_topic_candidate(story))

    def test_interleave_suggestions_and_seeds(self):
        queries = main.interleave_suggestions([["how to a", "how to c"], ["how to b"], []])
        self.assertEqual(queries, ["how to a", "how to b", "how to c"])
        trends = main.parse_trends_rss(TRENDS_XML.encode())
        seeds = main.autocomplete_seeds(0, trends)
        self.assertEqual(len(seeds), 7)
        self.assertIn("how to dangote free float compliance ngx", seeds)

    def test_select_candidate_pool(self):
        cands = []
        for i in range(8):
            cands.append(main.TopicCandidate(f"how to {i}", f"how to {i}", source_kind="howto", howto=True))
        for i in range(4):
            cands.append(main.TopicCandidate(f"trend {i}", f"trend {i}", source_kind="trend", traffic=100 + i))
        cands.append(main.TopicCandidate("seen topic", "seen topic", skip_reason="posted in the last 21 days"))
        pool = main.select_candidate_pool(cands)
        self.assertEqual(len(pool), 5 + 3)
        self.assertTrue(all(c.skip_reason is None for c in pool))


class ContentTests(unittest.TestCase):
    def test_sanitizer_strips_unsafe_markup(self):
        raw = ('<h2 onclick="x()">Heading</h2><script>alert(1)</script>'
               '<p>Hello <strong>world</strong><a href="https://x.test">link</a></p>'
               '<iframe src="https://x.test"></iframe><img src=x onerror=alert(1)>')
        result = main.sanitize_html(raw)
        self.assertIn("<h2>Heading</h2>", result)
        self.assertIn("<strong>world</strong>", result)
        self.assertIn("link", result)
        self.assertNotIn("script", result.lower())
        self.assertNotIn("iframe", result.lower())
        self.assertNotIn("onclick", result.lower())
        self.assertNotIn("onerror", result.lower())

    def test_parse_article_adds_sources_and_disclosure(self):
        raw = json.dumps({"title": "A careful headline about a trending Nigeria topic",
                          "excerpt": "A short summary of the story for readers.",
                          "labels": ["Nigeria", "Guides"], "content_html": long_body()})
        article = main.parse_article(raw, today=date(2026, 12, 24), sources=make_news(2),
                                     site_name="MaxBlogNaija", extra_labels=("Nigeria Trends", "How To"))
        self.assertGreaterEqual(article.word_count, 800)
        self.assertIn("Sources and further reading", article.content_html)
        self.assertIn("https://example.com/0", article.content_html)
        self.assertIn("generated automatically", article.content_html)
        self.assertIn("Nigeria Trends", article.labels)
        self.assertIn("How To", article.labels)
        self.assertLessEqual(len(article.labels), 5)

    def test_parse_article_rejects_thin_content(self):
        raw = json.dumps({"title": "A careful headline about a trending Nigeria topic",
                          "excerpt": "Summary", "labels": ["Nigeria"],
                          "content_html": "<h2>One</h2><p>Too short.</p>"})
        with self.assertRaises(main.GenerationError):
            main.parse_article(raw, today=date(2026, 12, 24), sources=make_news(1),
                               site_name="MaxBlogNaija")

    def test_parse_article_requires_h3_subheadings(self):
        body = "<h2>One</h2><p>" + ("word " * 450) + "</p><h2>Two</h2><p>" + ("more " * 450) + "</p><h2>Three</h2>"
        raw = json.dumps({"title": "A careful headline about a trending Nigeria topic",
                          "excerpt": "Summary", "labels": ["Nigeria"], "content_html": body})
        with self.assertRaises(main.GenerationError):
            main.parse_article(raw, today=date(2026, 12, 24), sources=make_news(1),
                               site_name="MaxBlogNaija")

    def test_gemini_text_ignores_thought_parts(self):
        data = {"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": "thinking", "thought": True}, {"text": "{\"title\":\"x\"}"}]}}]}
        self.assertEqual(main.extract_gemini_text(data), '{"title":"x"}')

    def test_gemini_block_is_reported(self):
        with self.assertRaises(main.GenerationError):
            main.extract_gemini_text({"promptFeedback": {"blockReason": "SAFETY"}})


class SeoTests(unittest.TestCase):
    def setUp(self):
        self.article = main.Article(
            "How to Check Your BVN Online in Nigeria",
            "A simple guide to checking your BVN online in Nigeria without stress.",
            ("Guides", "Nigeria Trends", "How To"),
            "<h2>What you need first</h2><p>Body text.</p><h3>Your phone number</h3><p>More text.</p>"
            "<h2>Steps to check BVN</h2><p>Steps text.</p><h3>Using USSD</h3><p>USSD text.</p>",
            900,
        )
        self.published = datetime(2026, 12, 25, 5, 0, 0, tzinfo=timezone.utc)

    def test_add_toc_and_heading_ids(self):
        body, toc = main.add_toc_and_heading_ids(self.article.content_html)
        self.assertIn('<h2 id="what-you-need-first">', body)
        self.assertIn('<h3 id="your-phone-number">', body)
        self.assertIn('href="#steps-to-check-bvn"', toc)
        self.assertIn('<h3 id="using-ussd">', body)
        self.assertIn('<div class="toc">', toc)
        self.assertLess(toc.count("<ul>"), 10)

    def test_build_post_html_has_image_meta_schema_breadcrumb_toc(self):
        html = main.build_post_html(
            self.article,
            image_url="https://raw.githubusercontent.com/example/img.jpg",
            image_credit="Punch",
            site_url="https://www.maxblognaija.com.ng/",
            post_url="https://www.maxblognaija.com.ng/2026/12/check-bvn.html",
            site_name="MaxBlogNaija",
            published=self.published,
        )
        self.assertIn('<meta name="description"', html)
        self.assertIn('property="og:image"', html)
        self.assertIn('<script type="application/ld+json">', html)
        self.assertIn('"@type": "NewsArticle"', html)
        self.assertIn('"@type": "BreadcrumbList"', html)
        self.assertIn('class="breadcrumb"', html)
        self.assertIn('href="https://www.maxblognaija.com.ng/search/label/Guides"', html)
        self.assertIn('class="toc"', html)
        self.assertIn("<figure>", html)
        self.assertIn("Image: Punch", html)
        self.assertIn("check-bvn.html", html)
        self.assertIn("2026-12-25T05:00:00Z", html)

    def test_research_extract_strips_boilerplate(self):
        page = ("<html><head><style>.x{}</style><script>alert(1)</script></head><body>"
                "<nav>Menu Menu Menu</nav><article><h1>Headline</h1><p>"
                + ("This is a useful paragraph with enough words to keep for research. " * 4)
                + "</p><p>" + ("Second useful paragraph with more facts for the writer. " * 4)
                + "</p></article><footer>Footer junk</footer></body></html>")
        text = main.extract_main_text(page, max_chars=600)
        self.assertIn("useful paragraph", text)
        self.assertNotIn("alert", text)
        self.assertNotIn("Menu Menu", text)
        self.assertNotIn("Footer junk", text)


class ImageTests(unittest.TestCase):
    def test_extract_og_image_handles_relative_and_property_order(self):
        page = (b'<html><head><meta content="/img/a.jpg" property="og:image">'
                b'<meta name="twitter:image" content="https://cdn.example/b.jpg"></head></html>')
        self.assertEqual(main.extract_og_image(page, "https://news.example/story"),
                         "https://news.example/img/a.jpg")
        self.assertEqual(main.extract_og_image(
            b'<meta content="https://cdn.example/b.jpg" name="twitter:image">', ""),
            "https://cdn.example/b.jpg")
        self.assertEqual(main.extract_og_image(b'<meta property="og:title" content="x">', ""), "")

    def test_detect_image_extension(self):
        self.assertEqual(main.detect_image_extension(b"\xff\xd8\xff\xe0" + b"0" * 10), ".jpg")
        self.assertEqual(main.detect_image_extension(b"\x89PNG\r\n\x1a\n" + b"0" * 10), ".png")
        self.assertEqual(main.detect_image_extension(b"RIFF1234WEBP" + b"0" * 10), ".webp")
        self.assertEqual(main.detect_image_extension(b"<html>nope</html>"), "")

    def test_build_image_html(self):
        html = main.build_image_html("https://raw.example/images/a.jpg", "A title", "Punch")
        self.assertIn("<figure>", html)
        self.assertIn('<img src="https://raw.example/images/a.jpg"', html)
        self.assertIn('alt="A title"', html)
        self.assertIn("Image: Punch", html)
        self.assertEqual(main.build_image_html("javascript:alert(1)", "x", ""), "")

    def test_save_image_writes_under_date_folder(self):
        with TemporaryDirectory() as tmp:
            rel = main.save_image(Path(tmp), b"\xff\xd8\xff" + b"0" * 10, ".jpg",
                                  "NNPC & Indorama deal!", date(2026, 12, 25),
                                  datetime(2026, 12, 25, 5, 0, 7, tzinfo=timezone.utc))
            self.assertTrue(rel.startswith("images/2026/12/20261225-050007-nnpc-indorama-deal"))
            self.assertTrue(rel.endswith(".jpg"))
            self.assertTrue((Path(tmp) / rel.removeprefix("images/")).exists())


class PublishingTests(unittest.TestCase):
    def test_blogger_url_and_payload(self):
        article = main.Article("Title", "Excerpt", ("Nigeria",), "<p>Body</p>", 1)
        self.assertIn("isDraft=true", main.blogger_posts_url("123", True))
        self.assertIn("isDraft=false", main.blogger_posts_url("123", False))
        payload = main.build_post_payload(article)
        self.assertEqual(payload["title"], "Title")
        self.assertEqual(payload["labels"], ["Nigeria"])
        self.assertEqual(payload["kind"], "blogger#post")

    def test_history_round_trip_and_recent_window(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "posted.json"
            history = main.load_history(path)
            history["posted"].append({"date": "2026-12-20", "key": "old topic", "topic": "Old topic"})
            main.save_history(path, history)
            loaded = main.load_history(path)
            self.assertIn("old topic", main.recent_keys(loaded, date(2026, 12, 24), 21))
            self.assertNotIn("old topic", main.recent_keys(loaded, date(2026, 12, 24), 2))


if __name__ == "__main__":
    unittest.main()
