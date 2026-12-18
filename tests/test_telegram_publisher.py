import unittest

from app.telegram_publisher import (
    PartialTelegramPublishError,
    markdown_to_telegram_html,
    parse_quiz_content,
    publish_quiz_post,
)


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
            parse_quiz_content("Post\n### Practice Quiz\n1. Question\nA) One\nB) Two")


class FakeBot:
    def __init__(self, fail_on_poll=None):
        self.messages = []
        self.polls = []
        self.fail_on_poll = fail_on_poll

    async def send_message(self, **kwargs):
        self.messages.append(kwargs)

    async def send_poll(self, **kwargs):
        if self.fail_on_poll == len(self.polls) + 1:
            raise RuntimeError("simulated Telegram API failure")
        self.polls.append(kwargs)


class TelegramPublishDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_partial_delivery_is_reported_with_confirmed_message_count(self):
        bot = FakeBot(fail_on_poll=2)
        with self.assertRaises(PartialTelegramPublishError) as caught:
            await publish_quiz_post(bot, "@test_channel", SAMPLE)
        self.assertEqual(caught.exception.sent_count, 2)
        self.assertEqual(len(bot.messages), 1)
        self.assertEqual(len(bot.polls), 1)

    async def test_failure_before_any_message_is_not_marked_partial(self):
        class FailingBot(FakeBot):
            async def send_message(self, **kwargs):
                raise RuntimeError("channel unavailable")

        with self.assertRaises(RuntimeError) as caught:
            await publish_quiz_post(FailingBot(), "@test_channel", SAMPLE)
        self.assertNotIsInstance(caught.exception, PartialTelegramPublishError)


if __name__ == "__main__":
    unittest.main()
