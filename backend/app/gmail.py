import re, base64, os, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from email.message import EmailMessage
from email.utils import parseaddr
from urllib.parse import urlencode
import httpx
from .db import Mail, Message, Interview, Follow, Application, Control, log, ORIGIN, Session
from .forms import Review, Uncertain

BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
TOKEN = "https://oauth2.googleapis.com/token"
REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "").strip() or (ORIGIN + "/api/oauth/callback")


def credentials():
    return dict(client_id=os.environ["GOOGLE_CLIENT_ID"], client_secret=os.environ["GOOGLE_CLIENT_SECRET"])


def google_url(state, gmail):
    scope = "openid email"
    if gmail:
        scope += (
            " https://www.googleapis.com/auth/gmail.readonly https://www.googleapis.com/auth/gmail.send"
        )
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        dict(
            client_id=credentials()["client_id"],
            redirect_uri=REDIRECT_URI,
            response_type="code",
            scope=scope,
            state=state,
            access_type="offline",
            prompt="consent" if gmail else "select_account",
        )
    )


def exchange(code):
    data = (
        httpx.post(
            TOKEN,
            data={
                **credentials(),
                "grant_type": "authorization_code",
                "redirect_uri": REDIRECT_URI,
                "code": code,
            },
        )
        .raise_for_status()
        .json()
    )
    user = (
        httpx.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": "Bearer " + data["access_token"]},
        )
        .raise_for_status()
        .json()
    )
    if (
        user.get("email_verified") is not True
        or user["email"].casefold() != os.environ["OWNER_EMAIL"].casefold()
    ):
        raise ValueError("Use the configured Google account")
    return user, data


def headers():
    with Session() as s:
        row = s.get(Mail, 1)
        if not row:
            raise Review("Connect Gmail in Integrations")
        r = httpx.post(
            TOKEN,
            data={
                **credentials(),
                "grant_type": "refresh_token",
                "refresh_token": row.tokens["refresh_token"],
            },
        )
        if r.status_code != 200:
            raise Review("Reconnect Gmail")
        return {"Authorization": "Bearer " + r.json()["access_token"]}


def send(to, subject, body, guard, files=None, thread=None):
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    for name, data in (files or {}).items():
        msg.add_attachment(data, maintype="application", subtype="pdf", filename=name)
    auth = headers()
    payload = {"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()}
    if thread:
        payload["threadId"] = thread
    if not guard():
        raise Review("Sending disabled")
    try:
        r = httpx.post(BASE + "/messages/send", headers=auth, json=payload, timeout=20)
        if r.status_code in (400, 401, 403, 429):
            raise Review("Gmail declined request. Check permissions or quota.")
        data = r.raise_for_status().json()
        if not data.get("id") or not data.get("threadId"):
            raise Uncertain()
        return dict(message=data["id"], thread=data["threadId"])
    except Review:
        raise
    except Exception as e:
        raise Uncertain() from e


patterns = [
    (
        "Potential Scam",
        "security deposit|bank details|processing fee|registration fee|aadhaar|pay now",
        None,
    ),
    (
        "Application Failed",
        "delivery status notification|undeliverable|delivery incomplete|address not found",
        "Failed",
    ),
    (
        "Rejected",
        "not selected|unfortunately|not moving forward|decided (?:not|to pursue)|unsuccessful|other candidates",
        "Rejected",
    ),
    ("Offer Received", "offer letter|pleased to offer|job offer", "Offer Received"),
    ("HR Discussion", "hr (?:discussion|round|call)", "HR Round"),
    ("Interview Scheduled", "interview|meet.google.com|zoom.us/", "Interview"),
    ("Assessment Invitation", "test link|assessment|coding test", "Assessment"),
    ("Shortlisted", "shortlist", "Shortlisted"),
    ("Additional Information Required", "additional information|more information|missing document", None),
    ("Application Under Review", "under review|reviewing", "Under Review"),
    (
        "Application Received",
        "received your application|thank you for applying|application received",
        "Applied",
    ),
]


def classify(text):
    for category, pattern, status in patterns:
        if re.search(pattern, text, re.I):
            return category, status
    return "Follow-up Required", None


def business(start, count, zone):
    d = datetime.fromtimestamp(start, ZoneInfo(zone))
    while count:
        d += timedelta(days=1)
        if d.weekday() < 5:
            count -= 1
    return d.timestamp()


def schedule(s, a, settings):
    if not a.thread or not settings["followups"]:
        return
    for i, n in enumerate(["first", "second"], 1):
        s.add(
            Follow(
                app=a.id,
                ordinal=i,
                due=business(a.applied, settings[n], settings["zone"]),
                status="Scheduled",
            )
        )


def stop_follow(s, a):
    s.query(Follow).filter_by(app=a.id, status="Scheduled").update({"status": "Cancelled"})


def read_message(s, a, m, own):
    if (
        "SENT" in m.get("labelIds", [])
        or "DRAFT" in m.get("labelIds", [])
        or s.query(Message).filter_by(remote=m["id"]).first()
    ):
        return
    h = {v["name"].lower(): v["value"] for v in m["payload"]["headers"]}
    sender = parseaddr(h.get("from", ""))
    if sender[1].lower() == own.lower():
        return
    snippet = m.get("snippet", "")
    subject = h.get("subject", "")
    cat, status = classify(subject + " " + snippet)

    def first(regex):
        hit = re.search(regex, snippet, re.I)
        return hit[0] if hit else ""

    details = dict(
        subject=subject[:250],
        snippet=snippet[:700],
        sender=sender[0] or sender[1],
        date=first(
            r"\b(?:\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*)\b"
        ),
        time=first(r"\b\d{1,2}:\d{2}(?:\s?[ap]m)?"),
        link=first(r"https://(?:meet.google.com|[\w.]*zoom.us|teams.microsoft.com)/[^\s<>]+"),
        deadline=first(r"(?:deadline|complete by)[^.!?]{0,60}"),
    )
    s.add(Message(remote=m["id"], category=cat, data=details, app=a.id))
    a.reply = True
    stop_follow(s, a)
    if status and status != "Applied" and a.status not in ("Rejected", "Withdrawn", "Offer Received"):
        a.status = status
    if cat == "Interview Scheduled":
        s.add(Interview(app=a.id, details=details))
    log(s, f"Gmail • {cat}", a.id, True)


def sync(s, one=None):
    account = s.get(Mail, 1)
    if not account:
        raise Review("Gmail is disconnected")
    auth = headers()
    apps = [one] if one else s.query(Application).filter(Application.thread.isnot(None)).all()
    for a in apps:
        r = httpx.get(BASE + "/threads/" + a.thread, params={"format": "full"}, headers=auth, timeout=12)
        for m in r.raise_for_status().json()["messages"]:
            read_message(s, a, m, account.tokens["email"])
        s.commit()
