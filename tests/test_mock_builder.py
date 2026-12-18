import unittest

from app.mock_builder import build_mock_html


class MockBuilderTests(unittest.TestCase):
    def test_reading_mock_is_self_contained_and_interactive(self):
        html = build_mock_html("reading", {
            "time_minutes": 30,
            "passage": "A short passage.",
            "questions": [{
                "question": "What is the main idea?",
                "options": ["A", "B", "C", "D"],
                "answer": 1,
                "explanation": "The text supports B.",
            }],
        })
        self.assertIn("Check answers", html)
        self.assertIn("Your score:", html)
        self.assertIn("A short passage.", html)
        self.assertNotIn("https://", html)

    def test_writing_mock_has_word_counter(self):
        html = build_mock_html("writing", {
            "time_minutes": 45,
            "task": "Write a formal email.",
            "criteria": ["Task fulfilment", "Coherence"],
            "model_answer": "Dear Sir or Madam, ...",
        })
        self.assertIn("Word count:", html)
        self.assertIn("Sample C1 response", html)

    def test_speaking_mock_has_recording_controls(self):
        html = build_mock_html("speaking", {
            "preparation_seconds": 60,
            "response_seconds": 90,
            "prompt": "Describe a challenging decision.",
            "sample_answer": "One challenging decision...",
        })
        self.assertIn("getUserMedia", html)
        self.assertIn("Start audio recording", html)

    def test_script_injection_is_escaped_in_json(self):
        html = build_mock_html("writing", {
            "task": "</script><script>alert(1)</script>",
            "model_answer": "Safe sample",
            "criteria": [],
        })
        self.assertNotIn("</script><script>alert(1)</script>", html)


if __name__ == "__main__":
    unittest.main()
