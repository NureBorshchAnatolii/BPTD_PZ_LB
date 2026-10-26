import imaplib
import os
import smtplib
from email import message_from_bytes
from email.header import decode_header, make_header
from email.message import EmailMessage


def send(to, subject, body):
    msg = EmailMessage()
    msg["From"] = os.environ["EMAIL_USER"]
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], int(os.environ["SMTP_PORT"])) as server:
        server.login(os.environ["EMAIL_USER"], os.environ["EMAIL_PASS"])
        server.send_message(msg)


def _body(msg):
    part = next((p for p in msg.walk() if p.get_content_type() == "text/plain"), None)
    if part is None:
        return ""
    charset = part.get_content_charset() or "utf-8"
    return part.get_payload(decode=True).decode(charset, errors="replace").strip()


def fetch(limit=10):
    mails = []
    with imaplib.IMAP4_SSL(os.environ["IMAP_HOST"]) as box:
        box.login(os.environ["EMAIL_USER"], os.environ["EMAIL_PASS"])
        box.select("INBOX")
        _, data = box.search(None, "ALL")
        for num in data[0].split()[-limit:]:
            _, parts = box.fetch(num, "(RFC822)")
            msg = message_from_bytes(parts[0][1])
            mails.append({
                "from": str(make_header(decode_header(msg["From"] or ""))),
                "subject": str(make_header(decode_header(msg["Subject"] or ""))),
                "body": _body(msg),
            })
    return mails
