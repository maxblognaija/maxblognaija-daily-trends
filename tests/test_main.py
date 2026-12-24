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


def make_news(n=3):
    return [main.NewsItem(f"Headline {i}", f"Source {i}", f"https://example.com/{i}") for i in range(n)]


class TrendTests(unittest.TestCase):
    def test_parse_trends_rss(self):
        trends = main.parse_trends_rss(TRENDS_XML.encode())
        self.assertEqual(len(trends), 3)
        self.assertEqual(trends[0].topic, "dangote free float compliance ngx")
        self.assertEqual(trends[0].traffic, 200)
        self.assertEqual(trends[0].news[0].source, "Reuters")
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
        body = "<h2>What happened</h2>" + "<p>" + ("word " * 200) + "</p>"
        body += "<h2>Why it matters</h2>" + "<p>" + ("explain " * 170) + "</p>"
        raw = json.dumps({"title": "A careful headline about a trending Nigeria topic",
                          "excerpt": "A short summary of the story for readers.",
                          "labels": ["Nigeria", "Health"], "content_html": body})
        article = main.parse_article(raw, today=date(2026, 12, 24), sources=make_news(2),
                                     site_name="MaxBlogNaija")
        self.assertGreaterEqual(article.word_count, 400)
        self.assertIn("Sources and further reading", article.content_html)
        self.assertIn("https://example.com/0", article.content_html)
        self.assertIn("generated automatically", article.content_html)
        self.assertIn("Nigeria Trends", article.labels)
        self.assertLessEqual(len(article.labels), 5)

    def test_parse_article_rejects_thin_content(self):
        raw = json.dumps({"title": "A careful headline about a trending Nigeria topic",
                          "excerpt": "Summary", "labels": ["Nigeria"],
                          "content_html": "<h2>One</h2><p>Too short.</p>"})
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
