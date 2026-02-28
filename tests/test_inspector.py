import unittest

from app.inspector import build_report, normalize_url


class InspectorTests(unittest.TestCase):
    def test_normalize_url_adds_https(self):
        out = normalize_url("example.com")
        self.assertEqual(out, "https://example.com")

    def test_blocks_localhost(self):
        with self.assertRaises(ValueError):
            normalize_url("http://localhost:8000")

    def test_parses_cf_cache_status(self):
        fetch_result = {
            "final_url": "https://example.com/file.js",
            "status_code": 200,
            "response_headers": {
                "cf-cache-status": "HIT",
                "server": "cloudflare",
                "cache-control": "public, max-age=3600",
                "age": "123",
            },
            "timing_ms": 20,
            "error": None,
        }
        report = build_report("https://example.com/file.js", fetch_result)
        self.assertEqual(report["cf_cache_status"], "HIT")
        self.assertTrue(report["cdn_cached"])
        self.assertEqual(report["age"], 123)


if __name__ == "__main__":
    unittest.main()