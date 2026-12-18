import unittest

from app.telegram_publisher import parse_quiz_content, markdown_to_telegram_html


SAMPLE = """📚 **APTIS ESOL ADVANCED (C1) VOCABULARY BATCH**

### 1. Exacerbate
Definition: To make a problem worse.

### 📝 Practice Quiz

**1.** The policy may ______ the problem.
A) mitigate
B) exacerbate
C) compile
D) sustain

**2.** The word ubiquitous means ______.
A) rare
B) harmful
C) found everywhere
D) uncertain

### 🔑 Answer Key (admin only)
1. B — Mitigate means reduce the severity.
2. C — Ubiquitous means found everywhere.
"""


class TelegramPublisherTests(unittest.TestCase):
    def test_quiz_is_extracted_and_answer_key_is_not_published(self):
        public_post, questions = parse_quiz_content(SAMPLE)
        self.assertEqual(len(questions), 2)
        self.assertEqual(questions[0].answer, 1)
        self.assertEqual(questions[0].explanation, "Mitigate means reduce the severity.")
        self.assertEqual(questions[1].answer, 2)
        self.assertEqual(questions[1].explanation, "Ubiquitous means found everywhere.")
        self.assertIn("https://t.me/APTIS_FOR_TEACHERSS", public_post)
        self.assertNotIn("Answer Key", public_post)
        self.assertNotIn("Practice Quiz", public_post)

    def test_markdown_is_converted_to_safe_html(self):
        rendered = markdown_to_telegram_html("**Bold** and *italic* <tag>")
        self.assertIn("<b>Bold</b>", rendered)
        self.assertIn("<i>italic</i>", rendered)
        self.assertIn("&lt;tag&gt;", rendered)

    def test_missing_answer_key_fails_closed(self):
        with self.assertRaises(ValueError):
            parse_quiz_content("Post\\n### Practice Quiz\\n1. Question\\nA) One\\nB) Two")


if __name__ == "__main__":
    unittest.main()
