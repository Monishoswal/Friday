import datetime
import email.message
import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App"))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import email_brief
from assistant_router import assistant_router


def _make_raw_email(sender: str, subject: str, body: str, hours_ago: float = 2.0) -> bytes:
    msg = email.message.EmailMessage()
    msg["From"] = sender
    msg["Subject"] = subject
    dt = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours_ago)
    msg["Date"] = email.utils.format_datetime(dt)
    msg.set_content(body)
    return msg.as_bytes()


class TestEmailBrief(unittest.TestCase):
    def test_fetch_unread_uses_readonly_and_body_peek(self):
        raw_recent = _make_raw_email("hr@techcorp.com", "Summer Internship Interview", "You are shortlisted.", hours_ago=3)
        raw_old = _make_raw_email("old@news.com", "Old Newsletter", "Unsubscribe here", hours_ago=72)

        mock_imap = MagicMock()
        mock_imap.search.return_value = ("OK", [b"1 2"])
        mock_imap.fetch.side_effect = [
            ("OK", [(b"2 (BODY[] {100})", raw_recent)]),
            ("OK", [(b"1 (BODY[] {100})", raw_old)]),
        ]

        with patch("email_brief.imaplib.IMAP4_SSL", return_value=mock_imap):
            items = email_brief.fetch_unread_recent_emails("me@gmail.com", "abcd efgh ijkl mnop", lookback_hours=48)

        mock_imap.select.assert_called_once_with("INBOX", readonly=True)
        for call in mock_imap.fetch.call_args_list:
            self.assertEqual(call.args[1], "(BODY.PEEK[])")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["subject"], "Summer Internship Interview")

    def test_offline_classifier_categories_and_spam_filter(self):
        sample = [
            {"from": "recruiter@acme.io", "subject": "Internship Offer Letter", "date": "Nov 30", "snippet": "Congratulations on your internship stipend."},
            {"from": "dean@college.ac.in", "subject": "Semester Exam Timetable", "date": "Nov 30", "snippet": "Final exams start Dec 10."},
            {"from": "team@unstop.com", "subject": "National Hackathon 2026", "date": "Nov 30", "snippet": "Register for the prize pool."},
            {"from": "deals@shop.com", "subject": "50% OFF Flash Sale!", "date": "Nov 30", "snippet": "Limited time offer. Unsubscribe."},
        ]
        with patch("groq_client.groq_client.is_enabled", return_value=False):
            res = email_brief.classify_and_summarize_emails(sample)

        self.assertEqual(len(res["grouped"]["INTERNSHIP"]), 1)
        self.assertEqual(len(res["grouped"]["COLLEGE"]), 1)
        self.assertEqual(len(res["grouped"]["HACKATHON"]), 1)
        self.assertEqual(len(res["spam"]), 1)

        headline = email_brief.build_spoken_headline(res)
        self.assertIn("1 internship email", headline)
        self.assertIn("1 college email", headline)
        self.assertIn("1 hackathon update", headline)

    def test_format_telegram_brief_chunks_long_output_without_truncation(self):
        long_items = [
            {
                "category": "INTERNSHIP",
                "from": f"company{i}@example.com",
                "subject": f"Internship Role #{i}",
                "date": "Nov 30",
                "summary": "Detailed update " + ("word " * 120),
            }
            for i in range(10)
        ]
        res = {
            "grouped": {"INTERNSHIP": long_items, "COLLEGE": [], "HACKATHON": [], "IMPORTANT": []},
            "spam": [{"from": "promo@store.com"}],
            "total_scanned": 11,
        }
        chunks = email_brief.format_telegram_brief(res, lookback_hours=48)
        self.assertGreater(len(chunks), 1)
        for ch in chunks:
            self.assertLessEqual(len(ch), 4096)
        combined = "\n".join(chunks)
        self.assertIn("Internship Role #9", combined)
        self.assertIn("Spam / Promos Filtered (1)", combined)

    def test_router_matches_email_brief(self):
        with patch("groq_client.groq_client.is_enabled", return_value=False):
            for phrase in ("check my emails", "email brief", "summarize my mails", "any internship emails", "/emails"):
                plan = assistant_router.classify_and_route(phrase)
                self.assertEqual(plan.get("type"), "EMAIL_BRIEF", f"Failed for {phrase}")

            r_plan = assistant_router.classify_and_route("read mail from Unstop")
            self.assertEqual(r_plan.get("type"), "EMAIL_READ")
            self.assertEqual(r_plan.get("query").lower(), "unstop")

            s_plan = assistant_router.classify_and_route("write a mail to hr@acme.com about internship")
            self.assertEqual(s_plan.get("type"), "EMAIL_SEND")
            self.assertEqual(s_plan.get("to"), "hr@acme.com")

    def test_draft_and_send_gmail_mocked(self):
        with patch("groq_client.groq_client.is_enabled", return_value=False):
            draft = email_brief.draft_email_with_ai("hr@acme.com", "applying for summer internship")
        self.assertEqual(draft["to"], "hr@acme.com")
        self.assertTrue(len(draft["body"]) > 10)

        mock_smtp = MagicMock()
        mock_smtp_ctx = MagicMock()
        mock_smtp_ctx.__enter__.return_value = mock_smtp
        with patch("email_brief.load_config", return_value={"email_address": "me@gmail.com", "email_app_password": "abcd efgh ijkl mnop"}), \
             patch("email_brief.smtplib.SMTP_SSL", return_value=mock_smtp_ctx):
            ok, msg = email_brief.send_gmail_message(draft["to"], draft["subject"], draft["body"])
        self.assertTrue(ok)
        mock_smtp.login.assert_called_once()
        mock_smtp.send_message.assert_called_once()


if __name__ == "__main__":
    unittest.main()
