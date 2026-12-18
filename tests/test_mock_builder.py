import base64
import unittest

from app.mock_builder import attach_listening_audio, build_mock_html


class MockBuilderTests(unittest.TestCase):
    def test_reading_mock_is_self_contained_and_interactive(self):
        html = build_mock_html("reading", {
            "time_minutes": 30,
            "passage": "A short passage.",
            "questions": [{"question": "Main idea?", "options": ["A", "B", "C", "D"], "answer": 1, "explanation": "B."}],
        })
        self.assertIn("Check answers", html)
        self.assertIn("Your score:", html)
        self.assertIn("A short passage.", html)
        self.assertNotIn("https://", html)

    def test_grammar_and_vocabulary_mocks_have_timer_and_answer_checking(self):
        for kind in ("grammar", "vocabulary"):
            with self.subTest(kind=kind):
                html = build_mock_html(kind, {
                    "time_minutes": 20,
                    "questions": [{"question": "Choose the best answer.", "options": ["A", "B", "C", "D"], "answer": 2, "explanation": "C is correct."}],
                })
                self.assertIn("Check answers", html)
                self.assertIn("Your score:", html)
                self.assertIn("Choose the best answer.", html)
                self.assertIn("APTIS-STYLE "+kind.upper()+" MOCK", html)

    def test_listening_mock_embeds_mp3_and_reveals_transcript(self):
        questions = [
            {
                "question": f"Listening question {i + 1}?",
                "options": ["A", "B", "C", "D"],
                "answer": i % 4,
                "explanation": "Evidence from the recording.",
            }
            for i in range(17)
        ]
        html = build_mock_html("listening", {
            "time_minutes": 30,
            "transcript": "Speaker one: The project has changed considerably.",
            "questions": questions,
        })
        self.assertIn("APTIS-STYLE LISTENING MOCK", html)
        self.assertIn('id="listening-audio"', html)
        self.assertIn("Reveal transcript", html)
        self.assertIn("Your score:", html)

        audio = b"sample-mp3-bytes"
        completed = attach_listening_audio(html, audio)
        self.assertIn("data:audio/mpeg;base64,", completed)
        self.assertIn(base64.b64encode(audio).decode("ascii"), completed)
        self.assertNotIn('id="listening-audio" controls preload="metadata"></audio>', completed)

    def test_listening_audio_rejects_wrong_mime_or_missing_player(self):
        with self.assertRaises(ValueError):
            attach_listening_audio('<audio id="listening-audio" controls preload="metadata"></audio>', b"audio", "audio/ogg")
        with self.assertRaises(ValueError):
            attach_listening_audio("<html></html>", b"audio")

    def test_writing_mock_has_word_counter(self):
        html = build_mock_html("writing", {
            "time_minutes": 45, "task": "Write a formal email.",
            "criteria": ["Task fulfilment", "Coherence"], "model_answer": "Dear Sir or Madam, ...",
        })
        self.assertIn("Word count:", html)
        self.assertIn("Sample C1 response", html)

    def test_speaking_mock_has_recording_controls(self):
        html = build_mock_html("speaking", {
            "preparation_seconds": 60, "response_seconds": 90,
            "prompt": "Describe a challenging decision.", "sample_answer": "One challenging decision...",
        })
        self.assertIn("getUserMedia", html)
        self.assertIn("Start audio recording", html)

    def test_script_injection_is_escaped_in_json(self):
        html = build_mock_html("writing", {
            "task": "</script><script>alert(1)</script>", "model_answer": "Safe sample", "criteria": [],
        })
        self.assertNotIn("</script><script>alert(1)</script>", html)

    def test_unknown_mock_type_is_rejected(self):
        with self.assertRaises(ValueError):
            build_mock_html("unknown", {})


if __name__ == "__main__":
    unittest.main()
