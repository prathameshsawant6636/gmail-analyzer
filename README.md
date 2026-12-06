<h1 align="center">📬 Gmail Analyzer</h1>

<p align="center">
  <b>Two Gmail accounts → one smart inbox → ready-made reply drafts → your final approval.</b><br>
  <i>No email is ever sent automatically.</i>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit">
  <img src="https://img.shields.io/badge/Protocol-IMAP%20SSL-2ea44f" alt="IMAP">
  <img src="https://img.shields.io/badge/Auto--send-never-critical" alt="No auto send">
</p>

<!--
  DEMO GIF: drag & drop your GIF into this editor, GitHub will give a link.
  Then replace this comment with:
  <p align="center"><img src="PASTE_LINK_HERE" width="850" alt="Gmail Analyzer demo"></p>
-->

---

## 📌 What is this?

Gmail Analyzer is a **Python Streamlit** app that connects to two Gmail accounts via IMAP (`imap.gmail.com:993`), merges the latest 20 emails from each into **one chronological inbox**, categorizes and prioritizes them with keyword rules, and generates **editable reply drafts** for human approval.

**Why it exists:** managing two inboxes means important mails get missed. This tool shows everything in one place, tells you what matters first, and drafts replies, while keeping the human in control.

---

## 🔄 How it works

```mermaid
flowchart TD
    A([▶ streamlit run app.py]) --> B{Credentials in .env?}
    B -- No --> F[📄 sample_emails.json<br/>10 demo emails]
    B -- Yes --> C[🔐 IMAP SSL login<br/>imap.gmail.com:993]
    C -- Login fails --> F
    C -- Success --> D[📥 Latest 20 emails<br/>from each account]
    D --> E[🔀 Merge + sort newest first]
    E --> G
    F --> G[🧠 analyzer.py]
    G --> G1[🏷 Category<br/>Work · Personal · Promotions · Urgent · Other]
    G --> G2[🚦 Priority<br/>High · Medium · Low]
    G --> G3{Needs a reply?<br/>? · please reply · urgent · meeting}
    G3 -- Yes --> H[✍️ Template draft]
    G3 -- No --> I
    H --> I[🖥 Streamlit UI]
    I --> J{Your decision}
    J -- Edit --> H
    J -- Approve --> K[✅ Marked approved in UI<br/>❌ Nothing is sent]
    J -- Discard --> L[🗑 Draft removed]
```

---

## ✨ Features

<details open>
<summary><b>📥 Dual-Account IMAP Fetch</b></summary>

Reads `EMAIL1`, `PASS1`, `EMAIL2`, and `PASS2` from `.env` using `python-dotenv`. Passwords are never printed, logged, or displayed.
</details>

<details>
<summary><b>🔀 Unified Inbox</b></summary>

Fetches the latest 20 emails (`sender`, `subject`, `date`, `snippet`) per account, merges them, and sorts newest first, showing the source account for every email.
</details>

<details>
<summary><b>🏷 Keyword Categorization & Priority</b></summary>

| Categories | Priority |
|---|---|
| `Work` · `Personal` · `Promotions` · `Urgent` · `Other` | `High` · `Medium` · `Low` |
</details>

<details>
<summary><b>✍️ Reply Draft Generator & Review</b></summary>

- Flags emails needing a reply (`?`, `"please reply"`, `"urgent"`, `"meeting"`).
- Generates a template-based draft in an editable text box with **Approve** and **Discard** buttons.
- **Approve** only marks the draft as approved in the UI. No email is ever sent automatically.
</details>

<details>
<summary><b>🛟 Automatic Sample Fallback</b></summary>

If IMAP login fails or credentials are missing, the app loads 10 realistic sample emails from `sample_emails.json`, so it never opens blank and can be demoed without any Gmail account.
</details>

---

## 🚀 Quick Start

```bash
git clone https://github.com/prathameshsawant6636/gmail-analyzer.git
cd gmail-analyzer
```

**1. Create and activate a virtual environment**

```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
source venv/bin/activate
```

**2. Install dependencies**

```bash
pip install -r requirements.txt
```

**3. Run the app**

```bash
streamlit run app.py
```

> 💡 **No Gmail needed to try it.** Without a `.env` file the app starts in **sample mode** with demo emails.

### 🔐 Connect your real Gmail accounts (optional)

1. Turn on **2-Step Verification** for both Google accounts.
2. Create a 16-character **App Password** (Google Account → Security → App Passwords).
3. Create a `.env` file in the project root (**never commit it**):

```env
EMAIL1=first.account@gmail.com
PASS1=your_16_char_app_password_1
EMAIL2=second.account@gmail.com
PASS2=your_16_char_app_password_2
```

> ⚠️ Make sure `.env` is listed in `.gitignore`.

---

## 🗂 Project Structure

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI: unified inbox, filters, draft approve/discard workflow |
| `gmail_client.py` | `.env` loader, IMAP SSL (`imap.gmail.com:993`) fetcher, `sample_emails.json` fallback |
| `analyzer.py` | Keyword categorization, priority assignment, reply detection, template draft generation |
| `sample_emails.json` | 10 realistic fallback sample emails |
| `requirements.txt` | Python dependencies |
| `tests/test_gmail_analyzer.py` | Unit tests for analyzer, credential handling, and fallback behavior |

---

## 🧪 Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## 🛡 Safety by Design

| Risk | Guard |
|---|---|
| An email gets sent by mistake | Approve only marks the draft in the UI |
| Password leak | Loaded from `.env` only, never printed, logged, or displayed |
| Login failure crashes the app | Automatic fallback to sample emails |

---

## ⚠️ Known Limitations

- Categorization uses **simple keyword rules**, so it can misclassify emails (for example, a promotional mail containing the word "urgent").
- Only the **latest 20 emails per account** are fetched.
- Drafts are **templates**, not context-aware replies.

## 🗺 Roadmap

- [ ] Replace keyword rules with ML / LLM-based classification
- [ ] Custom keywords from a settings page
- [ ] Save approved drafts to the Gmail **Drafts** folder (still no sending)
- [ ] Support for 3+ accounts

---

<p align="center">⭐ If you found this useful, consider starring the repo.</p>
