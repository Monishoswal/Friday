"""
Smart Email Briefing & Spam Filter for Friday (Gmail IMAP + App Password).
Scans unread emails from the last 48 hours without marking them read (BODY.PEEK[]),
classifies useful vs spam (Internships, College, Hackathons, Important, Spam),
sends a straight, unlimited-length brief to Telegram, and speaks a short headline.
"""
import datetime
import email
import email.message
from email.header import decode_header
from email.utils import parsedate_to_datetime
import html
import imaplib
import json
import re
import smtplib
import threading
from typing import Any, Dict, List, Optional, Tuple

from config import load_config

GMAIL_IMAP_HOST = "imap.gmail.com"
GMAIL_IMAP_PORT = 993
GMAIL_SMTP_HOST = "smtp.gmail.com"
GMAIL_SMTP_PORT = 465

PRIORITY_ORDER = ("INTERNSHIP", "COLLEGE", "HACKATHON", "IMPORTANT")

CATEGORY_LABELS = {
    "INTERNSHIP": "💼 Internships & Placements",
    "COLLEGE": "🎓 College & Deadlines",
    "HACKATHON": "🏆 Hackathons & Scholarships",
    "IMPORTANT": "📌 Other Important Emails",
}


def _decode_mime_header(raw_val: Optional[str]) -> str:
    if not raw_val:
        return ""
    parts = []
    for chunk, enc in decode_header(raw_val):
        if isinstance(chunk, bytes):
            try:
                parts.append(chunk.decode(enc or "utf-8", errors="replace"))
            except Exception:
                parts.append(chunk.decode("utf-8", errors="replace"))
        else:
            parts.append(str(chunk))
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def _strip_html(raw_html: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw_html)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"[\u200b-\u200f\ufeff\u034f]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _clean_sender_name(raw_from: str) -> str:
    """Extracts a clean human-readable sender name without raw angle-bracket email clutter."""
    s = (raw_from or "Unknown").strip()
    if "<" in s:
        name = s.split("<", 1)[0].strip().strip('"').strip("'").strip()
        if name:
            return name
        return s.split("<", 1)[1].split(">", 1)[0].strip() or "Unknown"
    return s.strip('"').strip("'") or "Unknown"


def _strip_tracking_urls(text: str) -> str:
    """Removes long tracking/redirect URLs that clutter mobile Telegram messages."""
    def _repl(m):
        u = m.group(0)
        if len(u) > 45 or "?" in u:
            return ""
        return u
    cleaned = re.sub(r"https?://\S+", _repl, text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_body_snippet(msg: email.message.Message, max_chars: int = 1200) -> str:
    plain_parts: List[str] = []
    html_parts: List[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = (part.get_content_type() or "").lower()
            disp = (part.get("Content-Disposition") or "").lower()
            if "attachment" in disp:
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if ctype == "text/plain":
                plain_parts.append(decoded)
            elif ctype == "text/html":
                html_parts.append(decoded)
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="replace")
            if (msg.get_content_type() or "").lower() == "text/html":
                html_parts.append(decoded)
            else:
                plain_parts.append(decoded)

    raw_text = "\n".join(plain_parts).strip() if plain_parts else _strip_html("\n".join(html_parts))
    clean = _strip_tracking_urls(re.sub(r"[\u200b-\u200f\ufeff\u034f]", "", raw_text))
    return clean[:max_chars]


def test_imap_connection(
    email_addr: str,
    app_password: str,
) -> Tuple[bool, str]:
    """Tests Gmail IMAP SSL login credentials without modifying mailbox state."""
    addr = (email_addr or "").strip()
    pwd = (app_password or "").strip().replace(" ", "")
    if not addr or not pwd:
        return False, "Gmail address and App Password are required."
    try:
        conn = imaplib.IMAP4_SSL(GMAIL_IMAP_HOST, GMAIL_IMAP_PORT, timeout=10)
        try:
            conn.login(addr, pwd)
            conn.select("INBOX", readonly=True)
            return True, f"Connected to {addr} successfully!"
        finally:
            try:
                conn.logout()
            except Exception:
                pass
    except Exception as e:
        return False, f"IMAP login failed: {str(e)[:80]}"


def fetch_unread_recent_emails(
    email_addr: str,
    app_password: str,
    lookback_hours: int = 48,
    max_emails: int = 30,
) -> List[Dict[str, Any]]:
    """
    Fetches unread Gmail emails from INBOX within the last `lookback_hours`.
    Uses readonly INBOX + BODY.PEEK[] so emails remain UNREAD.
    """
    addr = (email_addr or "").strip()
    pwd = (app_password or "").strip().replace(" ", "")
    if not addr or not pwd:
        return []

    now_utc = datetime.datetime.now(datetime.timezone.utc)
    cutoff = now_utc - datetime.timedelta(hours=max(1, int(lookback_hours)))
    # IMAP SINCE uses date granularity; subtract 1 extra day for timezone safety
    since_str = (cutoff - datetime.timedelta(days=1)).strftime("%d-%b-%Y")

    conn = imaplib.IMAP4_SSL(GMAIL_IMAP_HOST, GMAIL_IMAP_PORT, timeout=15)
    emails: List[Dict[str, Any]] = []
    try:
        conn.login(addr, pwd)
        conn.select("INBOX", readonly=True)
        status, data = conn.search(None, "UNSEEN", "SINCE", since_str)
        if status != "OK" or not data or not data[0]:
            return []

        msg_ids = data[0].split()
        # Most recent first, capped at max_emails
        for mid in reversed(msg_ids[-max_emails:]):
            f_status, msg_data = conn.fetch(mid, "(BODY.PEEK[])")
            if f_status != "OK" or not msg_data:
                continue
            raw_bytes = None
            for item in msg_data:
                if isinstance(item, tuple) and len(item) >= 2:
                    raw_bytes = item[1]
                    break
            if not raw_bytes:
                continue

            parsed = email.message_from_bytes(raw_bytes)
            date_raw = parsed.get("Date", "")
            dt_utc = None
            if date_raw:
                try:
                    dt_parsed = parsedate_to_datetime(date_raw)
                    if dt_parsed.tzinfo is None:
                        dt_parsed = dt_parsed.replace(tzinfo=datetime.timezone.utc)
                    dt_utc = dt_parsed.astimezone(datetime.timezone.utc)
                except Exception:
                    dt_utc = None

            if dt_utc is not None and dt_utc < cutoff:
                continue

            dt_local_str = (
                dt_utc.astimezone().strftime("%b %d, %I:%M %p")
                if dt_utc is not None
                else (date_raw[:22] or "Recent")
            )
            emails.append({
                "id": mid.decode("ascii", errors="ignore"),
                "from": _decode_mime_header(parsed.get("From", "Unknown")),
                "subject": _decode_mime_header(parsed.get("Subject", "(No Subject)")),
                "date": dt_local_str,
                "snippet": _extract_body_snippet(parsed),
            })
    finally:
        try:
            conn.logout()
        except Exception:
            pass

    return emails


def _classify_offline(item: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic fallback classifier when Groq is offline/unavailable."""
    blob = f"{item.get('from', '')} {item.get('subject', '')} {item.get('snippet', '')}".lower()

    spam_kw = (
        "unsubscribe", "% off", "discount", "flash sale", "limited time offer",
        "newsletter", "promotional", "promotion", "marketing", "shop now",
        "deal of the day", "coupon", "mega sale", "black friday", "cyber monday",
    )
    intern_kw = (
        "intern", "internship", "placement", "shortlist", "interview",
        "offer letter", "stipend", "recruiter", "hiring", "job opportunity",
        "application status", "assessment link", "coding round", "oa invite",
    )
    college_kw = (
        "college", "university", "semester", "exam", "examination", "assignment",
        "professor", "dean", "hod", "timetable", "attendance", "syllabus",
        "campus", "hostel", "tuition", "fee", "registration", "deadline",
        ".edu", ".ac.in", "classroom", "moodle", "canvas",
    )
    hack_kw = (
        "hackathon", "scholarship", "fellowship", "contest", "competition",
        "devpost", "unstop", "hackerearth", "mlh", "prize pool", "grant",
    )

    if any(k in blob for k in intern_kw):
        cat = "INTERNSHIP"
    elif any(k in blob for k in college_kw):
        cat = "COLLEGE"
    elif any(k in blob for k in hack_kw):
        cat = "HACKATHON"
    elif any(k in blob for k in spam_kw):
        cat = "SPAM"
    else:
        cat = "IMPORTANT"

    snip = (item.get("snippet") or "").strip()
    summary = snip[:280] + ("..." if len(snip) > 280 else "") if snip else item.get("subject", "")
    return {
        "category": cat,
        "from": item.get("from", "Unknown"),
        "subject": item.get("subject", "(No Subject)"),
        "date": item.get("date", ""),
        "summary": summary,
    }


def classify_and_summarize_emails(emails: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Classifies emails into INTERNSHIP, COLLEGE, HACKATHON, IMPORTANT, or SPAM
    and produces clear, unlimited-length summaries using Groq (with offline fallback).
    """
    grouped: Dict[str, List[Dict[str, Any]]] = {k: [] for k in PRIORITY_ORDER}
    spam_items: List[Dict[str, Any]] = []

    if not emails:
        return {"grouped": grouped, "spam": spam_items, "total_scanned": 0}

    used_ai = False
    try:
        from groq_client import groq_client
        if groq_client.is_enabled():
            compact_input = [
                {
                    "idx": i,
                    "from": e.get("from", "")[:120],
                    "subject": e.get("subject", "")[:180],
                    "date": e.get("date", ""),
                    "body": e.get("snippet", "")[:800],
                }
                for i, e in enumerate(emails)
            ]
            sys_prompt = (
                "You are Friday, an executive assistant summarizing unread emails for Monish (a college student seeking internships). "
                "Return strict JSON: {\"items\": [{\"idx\": 0, \"category\": \"INTERNSHIP|COLLEGE|HACKATHON|IMPORTANT|SPAM\", "
                "\"summary\": \"1-3 crisp, straight, readable bullet-ready sentences stating what the email is about and any deadline or action.\"}]}. "
                "Rules:\n"
                "- INTERNSHIP: internships, placements, interviews, OA invites, offer letters, recruiter outreach.\n"
                "- COLLEGE: university/college notices, professors, exams, assignments, deadlines, attendance, fees.\n"
                "- HACKATHON: genuine hackathons, coding contests, scholarships, fellowships (NOT paid promo discounts).\n"
                "- IMPORTANT: useful personal, account security, or urgent non-spam emails.\n"
                "- SPAM: marketing, promotions, discounts (e.g. 'Save up to 65%'), newsletters, community event promos, automated digests.\n"
                "- NEVER paste raw URLs or tracking links.\n"
                "- NEVER write meta-commentary like 'The email body is truncated HTML' or 'This email indicates'. State only the actual facts directly."
            )
            api_key = groq_client.get_api_key()
            payload = {
                "model": groq_client.get_model(),
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": json.dumps(compact_input, ensure_ascii=False)},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.1,
                "max_tokens": 1800,
            }
            resp = groq_client._get_session().post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=12.0,
            )
            if resp.status_code == 200:
                raw_json = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(raw_json)
                ai_map = {int(it["idx"]): it for it in parsed.get("items", []) if "idx" in it}
                for i, orig in enumerate(emails):
                    ai_it = ai_map.get(i)
                    if ai_it:
                        cat = str(ai_it.get("category", "IMPORTANT")).upper()
                        if cat not in (*PRIORITY_ORDER, "SPAM"):
                            cat = "IMPORTANT"
                        entry = {
                            "category": cat,
                            "from": orig.get("from", "Unknown"),
                            "subject": orig.get("subject", "(No Subject)"),
                            "date": orig.get("date", ""),
                            "summary": str(ai_it.get("summary") or orig.get("snippet") or orig.get("subject", "")).strip(),
                        }
                    else:
                        entry = _classify_offline(orig)
                    if entry["category"] == "SPAM":
                        spam_items.append(entry)
                    else:
                        grouped[entry["category"]].append(entry)
                used_ai = True
    except Exception:
        used_ai = False

    if not used_ai:
        for orig in emails:
            entry = _classify_offline(orig)
            if entry["category"] == "SPAM":
                spam_items.append(entry)
            else:
                grouped[entry["category"]].append(entry)

    return {
        "grouped": grouped,
        "spam": spam_items,
        "total_scanned": len(emails),
        "used_ai": used_ai,
    }


def format_telegram_brief(result: Dict[str, Any], lookback_hours: int = 48) -> List[str]:
    """
    Formats the email brief into unlimited-length HTML chunks (each <= 3800 chars)
    so Telegram never truncates important details.
    """
    grouped = result.get("grouped", {})
    spam = result.get("spam", [])
    total = result.get("total_scanned", 0)

    useful_count = sum(len(grouped.get(k, [])) for k in PRIORITY_ORDER)
    if total == 0:
        return [f"📬 <b>Email Brief (Last {lookback_hours}h):</b>\nNo unread emails found, Sir."]

    if useful_count == 0:
        return [
            f"📬 <b>Email Brief (Last {lookback_hours}h):</b>\n"
            f"No important emails found, Sir.\n"
            f"🧹 Filtered <b>{len(spam)}</b> spam/promotional email(s)."
        ]

    blocks: List[str] = [
        f"📬 <b>Gmail Brief — Last {lookback_hours}h</b>\n"
        f"<i>Scanned {total} unread · {useful_count} important · {len(spam)} spam/promo filtered</i>"
    ]

    for cat in PRIORITY_ORDER:
        items = grouped.get(cat, [])
        if not items:
            continue
        blocks.append(f"\n━━━━━━━━━━━━━━\n<b>{CATEGORY_LABELS[cat]} ({len(items)})</b>")
        for idx, it in enumerate(items, 1):
            subj = html.escape(it.get("subject", "(No Subject)"))
            frm = html.escape(_clean_sender_name(it.get("from", "Unknown")))
            dt = html.escape(it.get("date", ""))
            summ = html.escape(_strip_tracking_urls(it.get("summary", "")))
            meta = f"<i>{frm}</i>" + (f" · <code>{dt}</code>" if dt else "")
            blocks.append(
                f"\n<b>{idx}. {subj}</b>\n"
                f"{meta}\n"
                f"• {summ}"
            )

    if spam:
        spam_senders = ", ".join(html.escape(_clean_sender_name(s.get("from", ""))) for s in spam[:6])
        extra = f" (+{len(spam) - 6} more)" if len(spam) > 6 else ""
        blocks.append(f"\n━━━━━━━━━━━━━━\n🧹 <b>Spam / Promos Filtered ({len(spam)}):</b> <i>{spam_senders}{extra}</i>")

    # Chunk safely under Telegram's 4096-char limit without cutting entries
    chunks: List[str] = []
    curr = ""
    for blk in blocks:
        candidate = f"{curr}\n{blk}".strip() if curr else blk
        if len(candidate) <= 3800:
            curr = candidate
        else:
            if curr:
                chunks.append(curr)
            if len(blk) <= 3800:
                curr = blk
            else:
                # Split oversized single block cleanly
                for i in range(0, len(blk), 3700):
                    chunks.append(blk[i:i + 3700])
                curr = ""
    if curr:
        chunks.append(curr)
    return chunks


def build_spoken_headline(result: Dict[str, Any], lookback_hours: int = 48) -> str:
    """Builds a concise 1-sentence spoken headline for TTS."""
    grouped = result.get("grouped", {})
    spam_cnt = len(result.get("spam", []))
    parts = []
    if grouped.get("INTERNSHIP"):
        n = len(grouped["INTERNSHIP"])
        parts.append(f"{n} internship {'email' if n == 1 else 'emails'}")
    if grouped.get("COLLEGE"):
        n = len(grouped["COLLEGE"])
        parts.append(f"{n} college {'email' if n == 1 else 'emails'}")
    if grouped.get("HACKATHON"):
        n = len(grouped["HACKATHON"])
        parts.append(f"{n} hackathon {'update' if n == 1 else 'updates'}")
    if grouped.get("IMPORTANT"):
        n = len(grouped["IMPORTANT"])
        parts.append(f"{n} other important {'email' if n == 1 else 'emails'}")

    if not parts:
        if spam_cnt > 0:
            return f"No important emails in the last {lookback_hours} hours, Sir. I filtered out {spam_cnt} promotional emails."
        return f"Your inbox has no unread emails from the last {lookback_hours} hours, Sir."

    joined = ", ".join(parts[:-1]) + (f", and {parts[-1]}" if len(parts) > 1 else parts[0])
    return f"Sir, you have {joined}. I have sent the full brief to your Telegram."


def check_and_deliver_email_brief(
    telegram_bridge: Optional[Any] = None,
    tts_engine: Optional[Any] = None,
    chat_id: Optional[str] = None,
    speak_headline: bool = True,
    on_reply: Optional[Any] = None,
    include_recent_if_empty: bool = False,
) -> Tuple[bool, Dict[str, Any], List[str]]:
    """
    Runs the full email fetch -> classify -> Telegram brief -> TTS headline pipeline.
    """
    cfg = load_config()
    addr = cfg.get("email_address", "").strip()
    pwd = cfg.get("email_app_password", "").strip()
    lookback = int(cfg.get("email_lookback_hours", 48) or 48)

    if not addr or not pwd:
        msg = "Gmail updates are not configured yet. Add your Gmail & App Password in Friday Settings, Sir."
        if on_reply:
            on_reply(msg)
        return False, {"error": "not_configured"}, [msg]

    emails = fetch_unread_recent_emails(addr, pwd, lookback_hours=lookback)
    if not emails and include_recent_if_empty:
        emails = fetch_emails_by_query(addr, pwd, query="", limit=10, include_read=True)
    result = classify_and_summarize_emails(emails)
    chunks = format_telegram_brief(result, lookback_hours=lookback)
    headline = build_spoken_headline(result, lookback_hours=lookback)

    target_chat = chat_id or (getattr(telegram_bridge, "allowed_user_id", "") if telegram_bridge else "") or cfg.get("telegram_allowed_user_id", "")
    if telegram_bridge and target_chat:
        for ch in chunks:
            try:
                telegram_bridge.send_message(target_chat, ch, parse_mode="HTML")
            except Exception:
                pass
    elif on_reply:
        for ch in chunks:
            on_reply(ch)

    if speak_headline and tts_engine is not None:
        try:
            tts_engine.speak_async(headline)
        except Exception:
            pass

    return True, result, chunks


def fetch_emails_by_query(
    email_addr: str,
    app_password: str,
    query: str = "",
    limit: int = 5,
    include_read: bool = True,
) -> List[Dict[str, Any]]:
    """
    Fetches recent Gmail messages (read or unread) matching `query` in sender/subject/body
    using BODY.PEEK[] so unread state is never modified.
    """
    addr = (email_addr or "").strip()
    pwd = (app_password or "").strip().replace(" ", "")
    if not addr or not pwd:
        return []

    q_clean = (query or "").strip().lower()
    if q_clean in ("latest", "last", "recent", "newest", "all"):
        q_clean = ""

    conn = imaplib.IMAP4_SSL(GMAIL_IMAP_HOST, GMAIL_IMAP_PORT, timeout=15)
    matches: List[Dict[str, Any]] = []
    try:
        conn.login(addr, pwd)
        conn.select("INBOX", readonly=True)
        criteria = "ALL" if include_read else "UNSEEN"
        status, data = conn.search(None, criteria)
        if status != "OK" or not data or not data[0]:
            return []

        msg_ids = data[0].split()
        # Scan up to last 40 messages, newest first
        for mid in reversed(msg_ids[-40:]):
            f_status, msg_data = conn.fetch(mid, "(BODY.PEEK[])")
            if f_status != "OK" or not msg_data:
                continue
            raw_bytes = None
            for item in msg_data:
                if isinstance(item, tuple) and len(item) >= 2:
                    raw_bytes = item[1]
                    break
            if not raw_bytes:
                continue

            parsed = email.message_from_bytes(raw_bytes)
            frm = _decode_mime_header(parsed.get("From", "Unknown"))
            subj = _decode_mime_header(parsed.get("Subject", "(No Subject)"))
            body_full = _extract_body_snippet(parsed, max_chars=2800)

            if q_clean:
                hay = f"{frm} {subj} {body_full}".lower()
                if q_clean not in hay:
                    continue

            date_raw = parsed.get("Date", "")
            dt_local_str = date_raw[:22] or "Recent"
            if date_raw:
                try:
                    dt_p = parsedate_to_datetime(date_raw)
                    if dt_p.tzinfo is None:
                        dt_p = dt_p.replace(tzinfo=datetime.timezone.utc)
                    dt_local_str = dt_p.astimezone().strftime("%b %d, %I:%M %p")
                except Exception:
                    pass

            matches.append({
                "id": mid.decode("ascii", errors="ignore"),
                "from": frm,
                "subject": subj,
                "date": dt_local_str,
                "snippet": body_full,
            })
            if len(matches) >= limit:
                break
    finally:
        try:
            conn.logout()
        except Exception:
            pass
    return matches


def format_single_email_read(item: Dict[str, Any]) -> List[str]:
    """Formats a single full email cleanly for Telegram (chunked under 3800 chars)."""
    subj = html.escape(item.get("subject", "(No Subject)"))
    frm = html.escape(_clean_sender_name(item.get("from", "Unknown")))
    dt = html.escape(item.get("date", ""))
    body = html.escape((item.get("snippet") or "(Empty body)").strip())
    header = f"📧 <b>{subj}</b>\n<i>From:</i> {frm}" + (f" · <code>{dt}</code>" if dt else "") + "\n━━━━━━━━━━━━━━\n"
    full = header + body
    if len(full) <= 3800:
        return [full]
    chunks = []
    for i in range(0, len(full), 3700):
        chunks.append(full[i:i + 3700])
    return chunks


def draft_email_with_ai(to_addr: str, instruction: str, subject_hint: str = "") -> Dict[str, str]:
    """Uses Groq (with clean fallback) to draft a professional email subject and body."""
    to_clean = (to_addr or "").strip()
    inst = (instruction or "").strip()
    subj_fallback = subject_hint.strip() or (inst[:60].capitalize() if inst else "Quick Note")
    body_fallback = f"Hi,\n\n{inst}\n\nBest regards,\nMonish"

    try:
        from groq_client import groq_client
        if groq_client.is_enabled():
            api_key = groq_client.get_api_key()
            sys_prompt = (
                "You are Friday, drafting a clear, polite, concise email on behalf of Monish. "
                "Return strict JSON: {\"subject\": \"...\", \"body\": \"...\"}. "
                "Sign off as Monish unless instructed otherwise."
            )
            payload = {
                "model": groq_client.get_model(),
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": f"Recipient: {to_clean}\nSubject hint: {subject_hint}\nInstruction: {inst}"},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.3,
                "max_tokens": 700,
            }
            resp = groq_client._get_session().post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=payload,
                timeout=10.0,
            )
            if resp.status_code == 200:
                parsed = json.loads(resp.json()["choices"][0]["message"]["content"])
                s = str(parsed.get("subject") or subj_fallback).strip()
                b = str(parsed.get("body") or body_fallback).strip()
                return {"to": to_clean, "subject": s, "body": b}
    except Exception:
        pass

    return {"to": to_clean, "subject": subj_fallback, "body": body_fallback}


def send_gmail_message(to_addr: str, subject: str, body: str) -> Tuple[bool, str]:
    """Sends an email via Gmail SMTP_SSL using saved Gmail credentials."""
    cfg = load_config()
    sender = cfg.get("email_address", "").strip()
    pwd = cfg.get("email_app_password", "").strip().replace(" ", "")
    if not sender or not pwd:
        return False, "Gmail credentials are not configured in Settings."
    if not to_addr or "@" not in to_addr:
        return False, f"Invalid recipient email address: {to_addr}"

    msg = email.message.EmailMessage()
    msg["From"] = sender
    msg["To"] = to_addr.strip()
    msg["Subject"] = (subject or "(No Subject)").strip()
    msg.set_content(body or "")

    try:
        with smtplib.SMTP_SSL(GMAIL_SMTP_HOST, GMAIL_SMTP_PORT, timeout=15) as smtp:
            smtp.login(sender, pwd)
            smtp.send_message(msg)
        return True, f"Email sent to {to_addr.strip()}!"
    except Exception as e:
        return False, f"Failed to send email: {str(e)[:80]}"


def trigger_startup_email_brief_async(
    telegram_bridge: Optional[Any] = None,
    tts_engine: Optional[Any] = None,
    delay_seconds: float = 5.0,
):
    """Launches the startup email check in a background daemon thread without blocking boot."""
    cfg = load_config()
    if not cfg.get("email_enabled", False):
        return
    if not cfg.get("email_address", "").strip() or not cfg.get("email_app_password", "").strip():
        return

    def _worker():
        import time
        if delay_seconds > 0:
            time.sleep(delay_seconds)
        try:
            check_and_deliver_email_brief(
                telegram_bridge=telegram_bridge,
                tts_engine=tts_engine,
                speak_headline=True,
            )
        except Exception as e:
            print(f"[EmailBrief] Startup check error: {e}")

    threading.Thread(target=_worker, daemon=True).start()


def build_morning_briefing(
    telegram_bridge: Optional[Any] = None,
    tts_engine: Optional[Any] = None,
    chat_id: Optional[str] = None,
    speak_headline: bool = True,
    on_reply: Optional[Any] = None,
) -> Tuple[bool, List[str]]:
    """
    Combines Weather + Battery + Pending Reminders + Gmail Brief into one Morning Briefing.
    """
    import datetime as _dt
    now_str = _dt.datetime.now().strftime("%A, %b %d · %I:%M %p")
    sections = [f"☀️ <b>Good Morning Brief</b> — <code>{html.escape(now_str)}</code>"]

    # 1. Weather
    try:
        from assistant_tools import get_weather_summary
        ok_w, w_str = get_weather_summary()
        if ok_w:
            sections.append(f"🌤️ <b>Weather:</b> {html.escape(w_str)}")
    except Exception:
        pass

    # 2. Battery
    try:
        from battery_service import battery_service
        b = battery_service.get_battery_status()
        if b.get("available"):
            p_str = "Plugged In" if b.get("plugged") else "On Battery"
            sections.append(f"🔋 <b>Power:</b> {b.get('percent')}% ({p_str})")
    except Exception:
        pass

    # 3. Pending Reminders
    try:
        from reminders import reminder_manager
        pending = reminder_manager.list_pending()
        if pending:
            rem_lines = [f"⏰ <b>Reminders ({len(pending)}):</b>"]
            for r in pending[:5]:
                rem_lines.append(f"• {html.escape(r.get('message', ''))} (<code>{html.escape(r.get('due_str', ''))}</code>)")
            sections.append("\n".join(rem_lines))
        else:
            sections.append("⏰ <b>Reminders:</b> None pending today.")
    except Exception:
        pass

    # 4. Gmail Brief
    cfg = load_config()
    addr = cfg.get("email_address", "").strip()
    pwd = cfg.get("email_app_password", "").strip()
    mail_headline = ""
    if addr and pwd:
        emails = fetch_unread_recent_emails(addr, pwd, lookback_hours=48)
        res = classify_and_summarize_emails(emails)
        mail_chunks = format_telegram_brief(res, lookback_hours=48)
        mail_headline = build_spoken_headline(res, lookback_hours=48)
        all_chunks = ["\n\n".join(sections)] + mail_chunks
    else:
        all_chunks = ["\n\n".join(sections) + "\n\n📬 <b>Gmail:</b> Not configured yet."]

    target_chat = chat_id or (getattr(telegram_bridge, "allowed_user_id", "") if telegram_bridge else "") or cfg.get("telegram_allowed_user_id", "")
    if telegram_bridge and target_chat:
        for ch in all_chunks:
            try:
                telegram_bridge.send_message(target_chat, ch, parse_mode="HTML")
            except Exception:
                pass
    elif on_reply:
        for ch in all_chunks:
            on_reply(ch)

    if speak_headline and tts_engine is not None:
        spoken = f"Good morning, Sir. {mail_headline or 'Your daily briefing is ready on Telegram.'}"
        try:
            tts_engine.speak_async(spoken)
        except Exception:
            pass

    return True, all_chunks
