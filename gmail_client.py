"""Gmail IMAP client and .env credential loader (never logs or exposes passwords)."""

from __future__ import annotations

from dataclasses import dataclass
import email
from email.header import decode_header, make_header
from email.message import Message
from html.parser import HTMLParser
import imaplib
import json
import os
from pathlib import Path
import re
from typing import Any

from dotenv import dotenv_values

IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993
DEFAULT_FETCH_LIMIT = 20
DEFAULT_SAMPLE_FILE = Path(__file__).resolve().parent / "sample_emails.json"


@dataclass(frozen=True)
class AccountCredential:
    """Credential record for a single Gmail account. Never serialize or print password."""

    label: str
    email: str
    password: str = ""

    def __repr__(self) -> str:
        return f"AccountCredential(label={self.label!r}, email={self.email!r}, password='***')"


@dataclass
class AccountStatus:
    """Safe connection status for UI reporting (contains no secrets)."""

    label: str
    email: str
    connected: bool
    fetched_count: int
    message: str


class _HTMLTextExtractor(HTMLParser):
    """Minimal HTML-to-text converter for email snippet extraction."""

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in ("script", "style"):
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._parts.append(data)

    def get_text(self) -> str:
        return " ".join(self._parts)


def _decode_mime_header(raw_value: str | None, fallback: str = "") -> str:
    if not raw_value:
        return fallback
    try:
        return str(make_header(decode_header(raw_value))).strip()
    except Exception:
        return raw_value.strip()


def _extract_snippet(msg: Message, max_chars: int = 220) -> str:
    """Extract a clean plain-text snippet from a MIME email message."""
    plain_text = ""
    html_text = ""

    if msg.is_multipart():
        for part in msg.walk():
            content_disposition = str(part.get("Content-Disposition", "")).lower()
            if "attachment" in content_disposition:
                continue
            content_type = part.get_content_type()
            payload = part.get_payload(decode=True)
            if payload is None:
                continue
            charset = part.get_content_charset() or "utf-8"
            try:
                decoded = payload.decode(charset, errors="replace")
            except LookupError:
                decoded = payload.decode("utf-8", errors="replace")

            if content_type == "text/plain" and not plain_text:
                plain_text = decoded
                break
            if content_type == "text/html" and not html_text:
                html_text = decoded
    else:
        payload = msg.get_payload(decode=True)
        if payload is not None:
            charset = msg.get_content_charset() or "utf-8"
            try:
                decoded = payload.decode(charset, errors="replace")
            except LookupError:
                decoded = payload.decode("utf-8", errors="replace")
            if msg.get_content_type() == "text/html":
                html_text = decoded
            else:
                plain_text = decoded

    text = plain_text
    if not text and html_text:
        parser = _HTMLTextExtractor()
        parser.feed(html_text)
        text = parser.get_text()

    collapsed = re.sub(r"\s+", " ", text).strip()
    if len(collapsed) > max_chars:
        return collapsed[: max_chars - 3].rstrip() + "..."
    return collapsed


def load_credentials_from_env(env_path: str | Path | None = None) -> list[AccountCredential]:
    """Read EMAIL1/PASS1 and EMAIL2/PASS2 from .env (and process env) without logging secrets."""
    target_env = Path(env_path) if env_path else Path(__file__).resolve().parent / ".env"
    file_values: dict[str, str | None] = {}
    if target_env.exists():
        file_values = dotenv_values(target_env)

    def _get_var(key: str) -> str:
        val = os.environ.get(key)
        if val is None or not val.strip():
            val = file_values.get(key) or ""
        return val.strip()

    accounts: list[AccountCredential] = []
    for idx in (1, 2):
        addr = _get_var(f"EMAIL{idx}")
        pwd = _get_var(f"PASS{idx}")
        accounts.append(AccountCredential(label=f"Account {idx}", email=addr, password=pwd))
    return accounts


def fetch_account_emails(
    account: AccountCredential,
    limit: int = DEFAULT_FETCH_LIMIT,
    host: str = IMAP_HOST,
    port: int = IMAP_PORT,
    timeout: int = 15,
) -> list[dict[str, Any]]:
    """Connect over IMAP SSL and fetch up to `limit` latest emails for one account."""
    if not account.email or not account.password:
        raise ValueError(f"Missing credentials for {account.label}.")

    client: imaplib.IMAP4_SSL | None = None
    try:
        client = imaplib.IMAP4_SSL(host, port, timeout=timeout)
        client.login(account.email, account.password)
        status, _ = client.select("INBOX", readonly=True)
        if status != "OK":
            raise RuntimeError("Unable to open INBOX.")

        status, data = client.search(None, "ALL")
        if status != "OK" or not data or not data[0]:
            return []

        msg_nums = data[0].split()
        latest_nums = msg_nums[-limit:][::-1]
        fetched: list[dict[str, Any]] = []

        for num in latest_nums:
            fetch_status, msg_data = client.fetch(num, "(BODY.PEEK[])")
            if fetch_status != "OK" or not msg_data:
                continue

            raw_bytes = None
            for part in msg_data:
                if isinstance(part, tuple) and len(part) >= 2 and isinstance(part[1], (bytes, bytearray)):
                    raw_bytes = bytes(part[1])
                    break
            if raw_bytes is None:
                continue

            msg = email.message_from_bytes(raw_bytes)
            sender = _decode_mime_header(msg.get("From"), fallback="Unknown Sender")
            subject = _decode_mime_header(msg.get("Subject"), fallback="(No Subject)")
            date_str = _decode_mime_header(msg.get("Date"), fallback="")
            snippet = _extract_snippet(msg)
            msg_id = _decode_mime_header(msg.get("Message-ID"), fallback="")
            num_text = num.decode("ascii", errors="ignore")

            fetched.append(
                {
                    "id": f"{account.email}:{msg_id or num_text}",
                    "account": account.email,
                    "sender": sender,
                    "subject": subject,
                    "date": date_str,
                    "snippet": snippet,
                }
            )
        return fetched
    finally:
        if client is not None:
            try:
                client.logout()
            except Exception:
                pass


def load_sample_emails(sample_path: str | Path = DEFAULT_SAMPLE_FILE) -> list[dict[str, Any]]:
    """Load fallback emails from sample_emails.json."""
    path = Path(sample_path)
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError("sample_emails.json must contain a JSON array.")
    return data


def fetch_all_inboxes(
    limit: int = DEFAULT_FETCH_LIMIT,
    env_path: str | Path | None = None,
    sample_path: str | Path = DEFAULT_SAMPLE_FILE,
    force_sample: bool = False,
) -> tuple[list[dict[str, Any]], list[AccountStatus], bool]:
    """
    Fetch emails from both configured Gmail accounts.
    Falls back to sample_emails.json if login fails and no live emails are retrieved
    (or if force_sample=True). Returns (emails, account_statuses, using_sample_data).
    """
    if force_sample:
        samples = load_sample_emails(sample_path)
        statuses = [
            AccountStatus(
                label="Sample Mode",
                email="sample_emails.json",
                connected=False,
                fetched_count=len(samples),
                message="Sample mode enabled manually.",
            )
        ]
        return samples, statuses, True

    accounts = load_credentials_from_env(env_path)
    all_emails: list[dict[str, Any]] = []
    statuses: list[AccountStatus] = []
    any_login_failed = False

    for account in accounts:
        if not account.email or not account.password:
            any_login_failed = True
            statuses.append(
                AccountStatus(
                    label=account.label,
                    email=account.email or "Not configured",
                    connected=False,
                    fetched_count=0,
                    message=f"Missing EMAIL/PASS in .env for {account.label}.",
                )
            )
            continue

        try:
            emails = fetch_account_emails(account, limit=limit)
            all_emails.extend(emails)
            statuses.append(
                AccountStatus(
                    label=account.label,
                    email=account.email,
                    connected=True,
                    fetched_count=len(emails),
                    message=f"Connected via IMAP ({len(emails)} emails fetched).",
                )
            )
        except imaplib.IMAP4.error:
            any_login_failed = True
            statuses.append(
                AccountStatus(
                    label=account.label,
                    email=account.email,
                    connected=False,
                    fetched_count=0,
                    message="IMAP login failed (verify Gmail App Password and IMAP access).",
                )
            )
        except (OSError, TimeoutError, ValueError, RuntimeError) as exc:
            any_login_failed = True
            statuses.append(
                AccountStatus(
                    label=account.label,
                    email=account.email,
                    connected=False,
                    fetched_count=0,
                    message=f"Connection failed ({type(exc).__name__}).",
                )
            )

    if not all_emails and any_login_failed:
        samples = load_sample_emails(sample_path)
        return samples, statuses, True

    return all_emails, statuses, False
