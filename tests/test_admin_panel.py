import os
import unittest

os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-token")
os.environ.setdefault("ADMIN_USER_IDS", "1")
os.environ.setdefault("CHANNEL_ID", "@test_channel")
os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("GEMINI_MODEL", "gemini-3.8-flash")
os.environ.setdefault("ADMIN_PANEL_USERNAME", "test-admin")
os.environ.setdefault("ADMIN_PANEL_PASSWORD", "test-password")

from fastapi import HTTPException

from app.admin_panel import csrf_token, e, page, verify_csrf


class AdminPanelHelperTests(unittest.TestCase):
    def test_csrf_token_is_accepted(self):
        verify_csrf(csrf_token())

    def test_invalid_csrf_token_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            verify_csrf("invalid-token")
        self.assertEqual(error.exception.status_code, 403)

    def test_html_values_are_escaped(self):
        self.assertEqual(e('<script>alert("x")</script>'), '&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;')

    def test_notice_is_escaped_in_dashboard_shell(self):
        response = page("<p>dashboard</p>", '<img src=x onerror=alert(1)>')
        self.assertNotIn('<img src=x onerror=alert(1)>', response.body.decode("utf-8"))
        self.assertIn("&lt;img", response.body.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
