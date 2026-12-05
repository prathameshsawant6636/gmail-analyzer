"""Gmail Analyzer — Streamlit app for merging, categorizing, and drafting replies for 2 Gmail accounts."""

from __future__ import annotations

import streamlit as st

from analyzer import CATEGORIES, PRIORITIES, analyze_and_merge_emails
from gmail_client import DEFAULT_FETCH_LIMIT, fetch_all_inboxes

PRIORITY_BADGE = {
    "High": "🔴 High",
    "Medium": "🟡 Medium",
    "Low": "🟢 Low",
}

CATEGORY_BADGE = {
    "Urgent": "🚨 Urgent",
    "Work": "💼 Work",
    "Personal": "🏡 Personal",
    "Promotions": "🏷️ Promotions",
    "Other": "📁 Other",
}


def _init_session_state() -> None:
    if "inbox_loaded" not in st.session_state:
        st.session_state["inbox_loaded"] = False
    if "emails" not in st.session_state:
        st.session_state["emails"] = []
    if "account_statuses" not in st.session_state:
        st.session_state["account_statuses"] = []
    if "using_sample" not in st.session_state:
        st.session_state["using_sample"] = False
    if "last_force_sample" not in st.session_state:
        st.session_state["last_force_sample"] = False
    if "draft_statuses" not in st.session_state:
        st.session_state["draft_statuses"] = {}
    if "draft_texts" not in st.session_state:
        st.session_state["draft_texts"] = {}


def _load_inboxes(force_sample: bool = False) -> None:
    raw_emails, statuses, using_sample = fetch_all_inboxes(
        limit=DEFAULT_FETCH_LIMIT,
        force_sample=force_sample,
    )
    analyzed = analyze_and_merge_emails(raw_emails)

    st.session_state["emails"] = analyzed
    st.session_state["account_statuses"] = statuses
    st.session_state["using_sample"] = using_sample
    st.session_state["inbox_loaded"] = True

    for item in analyzed:
        email_id = item["id"]
        if item["needs_reply"]:
            st.session_state["draft_texts"].setdefault(email_id, item["draft"])
            st.session_state["draft_statuses"].setdefault(email_id, "pending")


def _render_draft_card(item: dict) -> None:
    """Render an editable draft reply box with Approve and Discard buttons (never sends email)."""
    email_id = item["id"]
    status = st.session_state["draft_statuses"].get(email_id, "pending")
    text_key = f"draft_input_{email_id}"

    if text_key not in st.session_state:
        st.session_state[text_key] = st.session_state["draft_texts"].get(email_id, item["draft"])

    with st.container(border=True):
        header_cols = st.columns([3, 1, 1])
        header_cols[0].markdown(f"**{item['subject']}**")
        header_cols[1].markdown(f"`{item['account']}`")
        header_cols[2].markdown(f"{PRIORITY_BADGE.get(item['priority'], item['priority'])}")

        reasons_text = ", ".join(item["reply_reasons"])
        st.caption(
            f"From: {item['sender']}  |  Date: {item['date_display']}  |  "
            f"Category: {CATEGORY_BADGE.get(item['category'], item['category'])}  |  "
            f"Reply triggers: {reasons_text}"
        )
        if item["snippet"]:
            st.markdown(f"> {item['snippet']}")

        if status == "approved":
            st.success("Approved (marked approved only — never sent automatically).")
        elif status == "discarded":
            st.info("Discarded.")

        edited_text = st.text_area(
            "Reply Draft",
            key=text_key,
            height=150,
            disabled=(status == "discarded"),
            label_visibility="collapsed",
        )
        st.session_state["draft_texts"][email_id] = edited_text

        btn_cols = st.columns([1, 1, 4])
        if btn_cols[0].button(
            "Approve",
            key=f"approve_{email_id}",
            type="primary",
            disabled=(status == "approved"),
            use_container_width=True,
        ):
            st.session_state["draft_statuses"][email_id] = "approved"
            st.rerun()

        if btn_cols[1].button(
            "Discard",
            key=f"discard_{email_id}",
            disabled=(status == "discarded"),
            use_container_width=True,
        ):
            st.session_state["draft_statuses"][email_id] = "discarded"
            st.rerun()

        if status != "pending":
            if btn_cols[2].button("Reset to Pending", key=f"reset_{email_id}"):
                st.session_state["draft_statuses"][email_id] = "pending"
                st.rerun()


def main() -> None:
    st.set_page_config(page_title="Gmail Analyzer", page_icon="📬", layout="wide")
    _init_session_state()

    with st.sidebar:
        st.title("📬 Gmail Analyzer")
        st.caption("Unified 2-account inbox analyzer & local draft reviewer. Never sends email automatically.")

        force_sample = st.toggle("Use sample_emails.json", value=False)
        toggle_changed = force_sample != st.session_state["last_force_sample"]
        if (
            st.button("🔄 Refresh Inbox", use_container_width=True)
            or not st.session_state["inbox_loaded"]
            or toggle_changed
        ):
            st.session_state["last_force_sample"] = force_sample
            with st.spinner("Fetching emails..."):
                _load_inboxes(force_sample=force_sample)

        st.divider()
        st.subheader("Account Status")
        for acc_status in st.session_state["account_statuses"]:
            icon = "✅" if acc_status.connected else "⚠️"
            st.markdown(f"{icon} **{acc_status.label}** (`{acc_status.email}`)")
            st.caption(acc_status.message)

        emails = st.session_state["emails"]
        st.divider()
        st.subheader("Filters")
        available_accounts = sorted({e["account"] for e in emails})
        selected_accounts = st.multiselect(
            "Account",
            options=available_accounts,
            default=available_accounts,
        )
        selected_categories = st.multiselect(
            "Category",
            options=list(CATEGORIES),
            default=list(CATEGORIES),
        )
        selected_priorities = st.multiselect(
            "Priority",
            options=list(PRIORITIES),
            default=list(PRIORITIES),
        )
        only_needs_reply = st.checkbox("Only emails needing reply", value=False)
        search_query = st.text_input("Search sender / subject / snippet", value="").strip().lower()

    st.title("Gmail Analyzer")

    if st.session_state["using_sample"]:
        st.warning(
            "IMAP login failed or credentials were not configured — loaded sample emails from `sample_emails.json`."
        )

    emails = st.session_state["emails"]
    filtered_emails = [
        e
        for e in emails
        if e["account"] in selected_accounts
        and e["category"] in selected_categories
        and e["priority"] in selected_priorities
        and (not only_needs_reply or e["needs_reply"])
        and (
            not search_query
            or search_query in e["sender"].lower()
            or search_query in e["subject"].lower()
            or search_query in e["snippet"].lower()
        )
    ]

    reply_emails = [e for e in filtered_emails if e["needs_reply"]]
    approved_count = sum(
        1
        for e in emails
        if e["needs_reply"] and st.session_state["draft_statuses"].get(e["id"]) == "approved"
    )
    high_priority_count = sum(1 for e in filtered_emails if e["priority"] == "High")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Emails Shown", len(filtered_emails))
    m2.metric("High Priority", high_priority_count)
    m3.metric("Needs Reply", len(reply_emails))
    m4.metric("Approved Drafts", approved_count)

    tab_inbox, tab_drafts = st.tabs([
        f"📥 Unified Inbox ({len(filtered_emails)})",
        f"✍️ Reply Drafts ({len(reply_emails)})",
    ])

    with tab_inbox:
        if not filtered_emails:
            st.info("No emails match the current filters.")
        else:
            for item in filtered_emails:
                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([3.5, 1.8, 1.1, 1.0])
                    c1.markdown(f"**{item['subject']}**")
                    c2.markdown(f"`{item['account']}`")
                    c3.markdown(CATEGORY_BADGE.get(item["category"], item["category"]))
                    c4.markdown(PRIORITY_BADGE.get(item["priority"], item["priority"]))

                    meta = f"From: **{item['sender']}**  |  {item['date_display']}"
                    if item["needs_reply"]:
                        draft_state = st.session_state["draft_statuses"].get(item["id"], "pending")
                        meta += f"  |  Reply Draft: **{draft_state.upper()}**"
                    st.caption(meta)

                    if item["snippet"]:
                        st.write(item["snippet"])

    with tab_drafts:
        st.info(
            "Review suggested reply drafts below. Clicking **Approve** only marks a draft as approved — "
            "this app never sends emails automatically."
        )
        if not reply_emails:
            st.write("No emails matching your current filters require a reply.")
        else:
            for item in reply_emails:
                _render_draft_card(item)


if __name__ == "__main__":
    main()
