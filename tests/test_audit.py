"""Offline tests for the scoring logic. Run: python3 -m unittest discover tests"""
import pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import audit  # noqa: E402

FILLER = " ".join(["servicio"] * 200)


class ScoreTests(unittest.TestCase):
    def test_no_website_is_max_need(self):
        self.assertEqual(audit.audit_site("")[:2], ("no_website", 100))

    def test_social_profile_counts_as_no_site(self):
        self.assertEqual(audit.audit_site("https://www.instagram.com/x")[:2], ("social_only", 90))

    def test_modern_site_scores_low(self):
        html = (f'<html><head><title>Clínica</title><meta name="viewport" content="width=device-width">'
                f'<meta name="description" content="x"><meta property="og:image" content="x"></head>'
                f'<body>{FILLER} reserva tu cita <a href="https://wa.me/56900000000">WhatsApp</a> © 2026</body></html>')
        status, need, _, _ = audit.analyze_html(html, "https://example.cl")
        self.assertEqual((status, need), ("ok_site", 0))

    def test_old_site_scores_high(self):
        html = f"<html><body><center><font>{FILLER}</font></center> © 2014</body></html>"
        status, need, reasons, _ = audit.analyze_html(html, "http://example.cl")
        self.assertEqual(status, "outdated_site")
        self.assertIn("no HTTPS", reasons)
        self.assertGreaterEqual(need, 35)

    def test_parked_domain(self):
        self.assertEqual(audit.analyze_html("<p>domain for sale</p>", "https://x.cl")[0], "empty_site")

    def test_lead_score_formula(self):
        row = {"name": "Dental", "category": "Clínica dental", "web_need": 100, "ticket": 3, "reviews": "64", "phone": "+56900000001"}
        self.assertEqual(audit.lead_score(row), 100)
        row.update(phone="", emails="")
        self.assertEqual(audit.lead_score(row), 30)

    def test_chains_and_public_services_are_excluded(self):
        row = {"name": "Hospital Regional", "category": "Hospital", "web_need": 100, "ticket": 3, "reviews": "50", "phone": "1"}
        self.assertEqual(audit.lead_score(row), 0)

    def test_big_review_count_means_chain(self):
        row = {"name": "Hotel", "category": "Hotel", "web_need": 85, "ticket": 3, "reviews": "2300", "phone": "1"}
        self.assertEqual(audit.lead_score(row), 17)


if __name__ == "__main__":
    unittest.main()
