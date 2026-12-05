"""Unit tests for Gmail Analyzer backend modules."""

from __future__ import annotations

import imaplib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from analyzer import (
    analyze_and_merge_emails,
    assign_priority,
    categorize_email,
    detect_needs_reply,
    generate_reply_draft,
)
from gmail_client import (
    AccountCredential,
    fetch_all_inboxes,
    load_credentials_from_env,
    load_sample_emails,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestAnalyzer(unittest.TestCase):
    def test_categorize_all_five_categories(self) -> None:
        self.assertEqual(categorize_email("URGENT: Server down", "Check logs"), "Urgent")
        self.assertEqual(categorize_email("Flash Sale 40% off", "Unsubscribe here"), "Promotions")
        self.assertEqual(categorize_email("Sprint roadmap meeting", "Agenda attached"), "Work")
        self.assertEqual(categorize_email("Mom's birthday dinner", "Family photos"), "Personal")
        self.assertEqual(categorize_email("Transit pass receipt", "Payment $65.00"), "Other")

    def test_detect_needs_reply_triggers(self) -> None:
        self.assertEqual(detect_needs_reply("Quick question?", "Let me know")[0], True)
        self.assertEqual(detect_needs_reply("Status update", "Please reply by EOD")[0], True)
        self.assertEqual(detect_needs_reply("Urgent outage", "Gateway 502")[0], True)
        self.assertEqual(detect_needs_reply("Team meeting tomorrow", "Room 4B")[0], True)
        self.assertEqual(detect_needs_reply("40% off sale!", "Limited time offer")[0], False)

    def test_priority_levels(self) -> None:
        self.assertEqual(assign_priority("Urgent", "Urgent issue", "Fix ASAP", True), "High")
        self.assertEqual(assign_priority("Work", "PR merged", "CI passed", False), "Medium")
        self.assertEqual(assign_priority("Promotions", "Big deal", "50% off", False), "Low")

    def test_draft_generation_and_merge_sorting(self) -> None:
        raw = [
            {
                "id": "older",
                "account": "two@gmail.com",
                "sender": "Alice Smith <alice@example.com>",
                "subject": "Meeting Friday",
                "date": "2026-12-04T10:00:00+00:00",
                "snippet": "Can we have a meeting at 3 PM?",
            },
            {
                "id": "newer",
                "account": "one@gmail.com",
                "sender": "Bob <bob@example.com>",
                "subject": "Monthly receipt",
                "date": "2026-12-05T10:00:00+00:00",
                "snippet": "Your payment succeeded.",
            },
        ]
        merged = analyze_and_merge_emails(raw)
        self.assertEqual([e["id"] for e in merged], ["newer", "older"])
        self.assertFalse(merged[0]["needs_reply"])
        self.assertEqual(merged[0]["draft"], "")
        self.assertTrue(merged[1]["needs_reply"])
        self.assertIn("Hi Alice,", merged[1]["draft"])
        self.assertIn("two@gmail.com", merged[1]["draft"])

        draft = generate_reply_draft(raw[0], ["Meeting"])
        self.assertIn("Alice", draft)


class TestGmailClient(unittest.TestCase):
    def test_sample_emails_has_ten_items(self) -> None:
        samples = load_sample_emails(PROJECT_ROOT / "sample_emails.json")
        self.assertEqual(len(samples), 10)
        for item in samples:
            for field in ("account", "sender", "subject", "date", "snippet"):
                self.assertIn(field, item)
                self.assertTrue(str(item[field]).strip())

    def test_credentials_repr_masks_password(self) -> None:
        cred = AccountCredential(label="Account 1", email="u1@gmail.com", password="super-secret-password")
        self.assertNotIn("super-secret-password", repr(cred))

    def test_load_credentials_and_fallback_on_imap_login_failure(self) -> None:
        secret_pw1 = "very-secret-pass-1"
        secret_pw2 = "very-secret-pass-2"

        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                f"EMAIL1=acc1@gmail.com\nPASS1={secret_pw1}\nEMAIL2=acc2@gmail.com\nPASS2={secret_pw2}\n",
                encoding="utf-8",
            )

            with patch.dict("os.environ", {}, clear=False):
                creds = load_credentials_from_env(env_file)
                self.assertEqual(len(creds), 2)
                self.assertEqual(creds[0].email, "acc1@gmail.com")
                self.assertEqual(creds[1].email, "acc2@gmail.com")

                with patch("gmail_client.imaplib.IMAP4_SSL") as mock_imap:
                    mock_imap.return_value.login.side_effect = imaplib.IMAP4.error("Invalid credentials")
                    emails, statuses, using_sample = fetch_all_inboxes(
                        env_path=env_file,
                        sample_path=PROJECT_ROOT / "sample_emails.json",
                    )

            self.assertTrue(using_sample)
            self.assertEqual(len(emails), 10)
            self.assertEqual(len(statuses), 2)
            for status in statuses:
                self.assertFalse(status.connected)
                self.assertNotIn(secret_pw1, status.message)
                self.assertNotIn(secret_pw2, status.message)


class TestStreamlitApp(unittest.TestCase):
    def test_app_renders_and_approve_discard_buttons_work(self) -> None:
        from streamlit.testing.v1 import AppTest

        with patch("gmail_client.imaplib.IMAP4_SSL") as mock_imap:
            mock_imap.return_value.login.side_effect = imaplib.IMAP4.error("Invalid credentials")
            at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=15)
            at.run()

            self.assertFalse(at.exception)
            self.assertEqual(at.title[0].value, "Gmail Analyzer")
            self.assertTrue(any("sample_emails.json" in w.value for w in at.warning))

            # Sample data has 5 emails needing reply -> 5 draft text areas
            self.assertEqual(len(at.text_area), 5)

            # Click Approve on the first draft
            approve_btn = next(b for b in at.button if b.label == "Approve")
            approve_btn.click().run()
            self.assertFalse(at.exception)
            self.assertTrue(any("Approved" in s.value for s in at.success))

            # Click Discard on a subsequent draft
            discard_buttons = [b for b in at.button if b.label == "Discard"]
            discard_buttons[1].click().run()
            self.assertFalse(at.exception)
            self.assertTrue(any("Discarded" in i.value for i in at.info))


if __name__ == "__main__":
    unittest.main()
