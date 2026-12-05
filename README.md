# Gmail Analyzer

A Python Streamlit application that connects to two Gmail accounts via IMAP (`imap.gmail.com:993`), merges their latest 20 emails each into one chronological inbox, categorizes and prioritizes messages with keyword rules, and generates editable reply drafts for human approval without ever sending emails automatically.

## Features

- **Dual-Account IMAP Fetch**: Reads `EMAIL1`, `PASS1`, `EMAIL2`, and `PASS2` from `.env` using `python-dotenv` (passwords are never printed, logged, or displayed).
- **Unified Inbox**: Fetches the latest 20 emails (`sender`, `subject`, `date`, `snippet`) per account, merges them, and sorts newest first while showing the source account for every email.
- **Keyword Categorization & Priority**:
  - Categories: `Work`, `Personal`, `Promotions`, `Urgent`, `Other`
  - Priority: `High`, `Medium`, `Low`
- **Reply Draft Generator & Review**:
  - Flags emails needing a reply (`?`, `"please reply"`, `"urgent"`, `"meeting"`).
  - Generates a template-based reply draft in an editable text box with **Approve** and **Discard** buttons.
  - **Approve** only marks the draft as approved in the UI—no email is ever sent automatically.
- **Automatic Sample Fallback**: If IMAP login fails or credentials are missing, loads 10 realistic sample emails from `sample_emails.json`.

## Setup

1. Create and activate a virtual environment:

   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   # macOS/Linux:
   source venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Configure `.env` in the project root with Gmail App Passwords (never commit `.env`):

   ```env
   EMAIL1=first.account@gmail.com
   PASS1=your_16_char_app_password_1
   EMAIL2=second.account@gmail.com
   PASS2=your_16_char_app_password_2
   ```

4. Run the Streamlit app:

   ```bash
   streamlit run app.py
   ```

## Project Structure

- `app.py` — Streamlit UI for unified inbox, filters, and draft approval/discard workflow.
- `gmail_client.py` — `.env` loader, IMAP SSL (`imap.gmail.com:993`) fetcher, and `sample_emails.json` fallback.
- `analyzer.py` — Keyword categorization, priority assignment, reply detection, and template draft generation.
- `sample_emails.json` — 10 realistic fallback sample emails.
- `requirements.txt` — Python dependencies.
- `tests/test_gmail_analyzer.py` — Unit tests for analyzer, credential handling, and fallback behavior.

## Running Tests

```bash
python -m unittest discover -s tests -v
```
