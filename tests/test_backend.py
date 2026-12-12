import unittest
from fastapi.testclient import TestClient
from backend.main import app
from modules.ats_emulator import ATSEmulator
from modules.skill_analyzer import SkillAnalyzer
from modules.soft_skill_analyzer import SoftSkillAnalyzer
from config import Settings, COMPANY_ATS_KEYWORDS

class TestApexResumeStudioBackend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.ats_emulator = ATSEmulator()
        cls.skill_analyzer = SkillAnalyzer()
        cls.soft_skill_analyzer = SoftSkillAnalyzer()

    def test_status_endpoint(self):
        """Test API status health check endpoint."""
        response = self.client.get("/api/status")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "online")
        self.assertEqual(data["ai_engine"], "online")
        self.assertIn("has_nim_key", data)

    def test_ats_emulator_scan(self):
        """Test ATS simulation scoring with company keywords."""
        sample_resume = "Experienced software engineer with strong background in distributed systems, algorithms, and gcp."
        result = self.ats_emulator.simulate_scan(sample_resume, "Google")
        self.assertIn("score", result)
        self.assertIn("found_keywords", result)
        self.assertIn("missing_keywords", result)
        self.assertIn("distributed systems", result["found_keywords"])
        self.assertIn("gcp", result["found_keywords"])

    def test_skill_analyzer_proficiency(self):
        """Test proficiency calculation based on keyword occurrences and context."""
        sample_text = "Proficient in Python with 5 years experience. Developed Python microservices using FastAPI."
        skills = ["Python"]
        proficiency = self.skill_analyzer.analyze_proficiency(sample_text, skills)
        self.assertIn("Python", proficiency)
        self.assertIn(proficiency["Python"], ["Intermediate", "Advanced", "Expert", "Beginner"])

    def test_soft_skill_analyzer(self):
        """Test soft skill pattern detection and tone analysis."""
        sample_text = "Led and mentored a cross-functional team. Solved complex distributed data pipeline bottlenecks."
        results = self.soft_skill_analyzer.analyze(sample_text)
        self.assertIn("Leadership", results)
        self.assertIn("Problem Solving", results)
        self.assertIn("ToneAnalysis", results)
        self.assertTrue(results["Leadership"]["score"] > 0)
        self.assertTrue(results["Problem Solving"]["score"] > 0)

    def test_company_ats_keywords_coverage(self):
        """Ensure default FAANG company keywords exist."""
        for company in ["Google", "Amazon", "Meta", "Apple", "Microsoft"]:
            self.assertIn(company, COMPANY_ATS_KEYWORDS)
            self.assertTrue(len(COMPANY_ATS_KEYWORDS[company]) > 0)

    def test_security_headers_present(self):
        """Verify security headers are attached to API responses."""
        response = self.client.get("/api/status")
        self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(response.headers.get("Cache-Control"), "no-store")

    def test_ssrf_private_ip_blocked(self):
        """Ensure /api/fetch-jd rejects loopback and metadata IP addresses."""
        for blocked_url in [
            "http://127.0.0.1/admin",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost:8000/api/status",
            "ftp://example.com/file",
        ]:
            response = self.client.post("/api/fetch-jd", json={"url": blocked_url})
            self.assertEqual(response.status_code, 400, f"Expected 400 for {blocked_url}")

    def test_invalid_pdf_magic_bytes_rejected(self):
        """Ensure non-PDF payloads disguised with .pdf extension are rejected."""
        response = self.client.post(
            "/api/analyze-resume",
            files={"file": ("fake.pdf", b"not-a-pdf-payload", "application/pdf")},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid PDF", response.json()["detail"])

    def test_invalid_github_username_rejected(self):
        """Ensure malformed GitHub usernames are rejected before API calls."""
        response = self.client.post("/api/github-analyze", data={"username": "../admin?foo=bar"})
        self.assertEqual(response.status_code, 400)

if __name__ == "__main__":
    unittest.main()
