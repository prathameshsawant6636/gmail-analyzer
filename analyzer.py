"""Email categorization, priority scoring, reply detection, and draft templates."""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parseaddr, parsedate_to_datetime
import re
from typing import Any

CATEGORIES = ("Urgent", "Promotions", "Work", "Personal", "Other")
PRIORITIES = ("High", "Medium", "Low")

URGENT_KEYWORDS = (
    "urgent",
    "asap",
    "immediately",
    "action required",
    "critical",
    "emergency",
    "overdue",
    "time-sensitive",
    "high priority",
)

PROMOTION_KEYWORDS = (
    "sale",
    "discount",
    "% off",
    "promo",
    "promotion",
    "offer",
    "deal",
    "unsubscribe",
    "coupon",
    "limited time",
    "newsletter",
    "free shipping",
    "shop now",
)

WORK_KEYWORDS = (
    "meeting",
    "project",
    "sprint",
    "roadmap",
    "invoice",
    "report",
    "client",
    "proposal",
    "sow",
    "deploy",
    "deployment",
    "github",
    "pull request",
    "pr #",
    "standup",
    "quarterly",
    "agenda",
    "sync",
    "qa",
    "review",
    "deadline",
)

PERSONAL_KEYWORDS = (
    "family",
    "dinner",
    "birthday",
    "weekend",
    "trek",
    "vacation",
    "flight",
    "doctor",
    "gym",
    "mom",
    "dad",
    "friend",
    "lunch",
    "party",
    "wedding",
)


def parse_email_date(value: str | datetime | None) -> datetime:
    """Parse an ISO-8601 or RFC-2822 date into a timezone-aware UTC datetime."""
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        text = value.strip()
        dt = None
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            try:
                dt = parsedate_to_datetime(text)
            except (TypeError, ValueError):
                dt = None
        if dt is None:
            return datetime.min.replace(tzinfo=timezone.utc)
    else:
        return datetime.min.replace(tzinfo=timezone.utc)

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _contains_keyword(text_lower: str, keywords: tuple[str, ...]) -> bool:
    for kw in keywords:
        if " " in kw or "%" in kw or "#" in kw:
            if kw in text_lower:
                return True
        else:
            if re.search(rf"\b{re.escape(kw)}\b", text_lower):
                return True
    return False


def categorize_email(subject: str, snippet: str, sender: str = "") -> str:
    """Assign one of Work, Personal, Promotions, Urgent, or Other via keyword rules."""
    combined = f"{subject} {snippet} {sender}".lower()

    if _contains_keyword(combined, URGENT_KEYWORDS):
        return "Urgent"
    if _contains_keyword(combined, PROMOTION_KEYWORDS):
        return "Promotions"
    if _contains_keyword(combined, WORK_KEYWORDS):
        return "Work"
    if _contains_keyword(combined, PERSONAL_KEYWORDS):
        return "Personal"
    return "Other"


def detect_needs_reply(subject: str, snippet: str) -> tuple[bool, list[str]]:
    """Return (needs_reply, reasons) using ?, 'please reply', 'urgent', or 'meeting'."""
    combined = f"{subject} {snippet}"
    combined_lower = combined.lower()
    reasons: list[str] = []

    if "?" in combined:
        reasons.append("Question (?)")
    if "please reply" in combined_lower:
        reasons.append("Please reply")
    if re.search(r"\burgent\b", combined_lower):
        reasons.append("Urgent")
    if re.search(r"\bmeeting\b", combined_lower):
        reasons.append("Meeting")

    return bool(reasons), reasons


def assign_priority(category: str, subject: str, snippet: str, needs_reply: bool) -> str:
    """Assign High, Medium, or Low priority."""
    combined_lower = f"{subject} {snippet}".lower()

    if category == "Urgent" or _contains_keyword(combined_lower, URGENT_KEYWORDS):
        return "High"
    if category in ("Work", "Personal") or needs_reply:
        return "Medium"
    return "Low"


def _extract_sender_first_name(sender: str) -> str:
    display_name, _ = parseaddr(sender or "")
    cleaned = display_name.strip().strip('"').strip("'")
    if cleaned:
        return cleaned.split()[0]
    return "there"


def generate_reply_draft(
    email_item: dict[str, Any],
    reasons: list[str] | None = None,
) -> str:
    """Generate a simple template-based reply draft for an email needing a reply."""
    sender_name = _extract_sender_first_name(str(email_item.get("sender", "")))
    subject = str(email_item.get("subject", "(No Subject)")).strip() or "(No Subject)"
    account = str(email_item.get("account", "Me")).strip() or "Me"
    trigger_reasons = reasons or []

    if "Urgent" in trigger_reasons:
        body = (
            f"Thanks for flagging this urgently. I am looking into \"{subject}\" "
            "right away and will follow up with an update shortly."
        )
    elif "Meeting" in trigger_reasons:
        body = (
            f"Thanks for reaching out regarding \"{subject}\". The meeting details "
            "look good to me — please let me know if there is anything I should review beforehand."
        )
    else:
        body = (
            f"Thanks for your message regarding \"{subject}\". I have received your note "
            "and will get back to you with a full response soon."
        )

    return f"Hi {sender_name},\n\n{body}\n\nBest,\n{account}"


def analyze_and_merge_emails(raw_emails: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Enrich emails with category, priority, reply triggers, and drafts, sorted newest first."""
    analyzed: list[dict[str, Any]] = []

    for idx, item in enumerate(raw_emails):
        subject = str(item.get("subject", "(No Subject)")).strip() or "(No Subject)"
        sender = str(item.get("sender", "Unknown Sender")).strip() or "Unknown Sender"
        snippet = str(item.get("snippet", "")).strip()
        account = str(item.get("account", "Unknown Account")).strip() or "Unknown Account"
        raw_date = item.get("date", "")
        parsed_dt = parse_email_date(raw_date)

        category = categorize_email(subject, snippet, sender)
        needs_reply, reply_reasons = detect_needs_reply(subject, snippet)
        priority = assign_priority(category, subject, snippet, needs_reply)
        draft = generate_reply_draft(
            {"sender": sender, "subject": subject, "account": account},
            reply_reasons,
        ) if needs_reply else ""

        email_id = str(item.get("id") or f"{account}-{idx}-{parsed_dt.isoformat()}")

        analyzed.append(
            {
                "id": email_id,
                "account": account,
                "sender": sender,
                "subject": subject,
                "date": parsed_dt.isoformat(),
                "date_display": parsed_dt.astimezone().strftime("%Y-%m-%d %H:%M")
                if parsed_dt.year > 1
                else "Unknown date",
                "parsed_dt": parsed_dt,
                "snippet": snippet,
                "category": category,
                "priority": priority,
                "needs_reply": needs_reply,
                "reply_reasons": reply_reasons,
                "draft": draft,
            }
        )

    analyzed.sort(key=lambda e: e["parsed_dt"], reverse=True)
    return analyzed
