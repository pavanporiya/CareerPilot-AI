import base64
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from collections import Counter
from urllib.parse import urlsplit
from sqlalchemy import or_
from .db import *
from .matching import (
    evaluate,
    company_key,
    title_key,
    digest,
    canonical,
    norm,
    similar,
    suggest,
    valid_mail,
    risk,
    safe_url,
)
from .connectors import mapping, Listing, CONNECT, BOARDS
from .forms import Review, Uncertain
from . import forms, gmail, writing

PENDING = ["Discovered", "Eligible", "Matched", "Queued", "Needs Attention", "Ready to Submit"]
RESPONSES = [
    "Under Review",
    "Shortlisted",
    "Assessment",
    "Interview",
    "HR Round",
    "Offer Received",
    "Rejected",
    "Withdrawn",
]
STATES = PENDING + ["Processing", "Applied", "Verification Required"] + RESPONSES + ["Failed", "Skipped"]


def now_local(settings):
    return datetime.now(ZoneInfo(settings["zone"]))


def midnight(settings):
    return now_local(settings).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def answers(s):
    return {a.key: a.data for a in s.query(Answer)}


def stop(s, state="Stopped"):
    c = s.get(Control, 1)
    c.state = state
    c.generation += 1
    c.sandbox = True
    s.query(Consent).filter(Consent.revoked == None).update({"revoked": time.time()})
    s.query(Task).filter_by(state="Queued").update({"state": "Cancelled"})
    s.query(Follow).filter_by(status="Scheduled").update({"status": "Cancelled"})
    log(s, "Automation " + state.lower() + " • live authorization cleared")


def approval_scope(c):
    return dict(employers=list(mapping()), configuration=digest(json.dumps(mapping(), sort_keys=True)))


def enabled(gen):
    with Session() as s:
        c = s.get(Control, 1)
        consent = s.query(Consent).filter_by(generation=gen, revoked=None).first()
        return bool(
            os.getenv("ENABLE_LIVE") == "true"
            and c
            and c.generation == gen
            and c.state == "Running"
            and not c.sandbox
            and consent
            and consent.scope.get("configuration") == approval_scope(c)["configuration"]
        )


def source(s, name):
    src = s.query(Source).filter_by(name=name).first()
    if not src:
        src = Source(name=name)
        s.add(src)
        s.flush()
    return src


def ingest(s, listing, name="Manual", trusted=False):
    j = listing.model_dump()
    key = company_key(j["company"])
    url = canonical(j["url"])
    sig = digest("|".join([key, title_key(j["title"]), norm(j["location"])]))
    ext = digest(key + "|" + norm(j["requisition"])) if j["requisition"] else None
    lock(s)
    old = (
        s.query(Job)
        .filter(or_(Job.canonical == url, Job.signature == sig, Job.external == ext if ext else False))
        .first()
    )
    firm = s.query(Company).filter_by(key=key).first()
    if firm and not old:
        for x in s.query(Job).filter_by(company_id=firm.id):
            same_mail = j["email"] and j["email"].lower() == x.details["email"].lower()
            if (same_mail or title_key(x.title) == title_key(j["title"])) and similar(
                j["description"], x.details["description"]
            ) > 0.84:
                old = x
                break
    if old:
        log(s, "Duplicate skipped", s.query(Application).filter_by(job=old.id).one().id)
        return None
    if not firm:
        firm = Company(name=j["company"], key=key)
        s.add(firm)
        s.flush()
    src = source(s, name)
    j["trusted"] = trusted
    job = Job(
        company_id=firm.id,
        title=j["title"],
        url=j["url"],
        source=src.id,
        signature=sig,
        external=ext,
        canonical=url,
        details=j,
        published=j["published"],
    )
    s.add(job)
    s.flush()
    a = Application(job=job.id, key=digest("application|" + sig))
    s.add(a)
    s.flush()
    m = Match(job=job.id)
    s.add(m)
    score(s, job, a, m)
    log(s, "Imported from " + name + " • " + a.status, a.id)
    return a.id


def score(s, job, a, m):
    result = evaluate(job.details, profile(s), preferences(s))
    m.score = result["score"]
    m.info = result
    m.eligible = result["eligible"]
    a.status = "Skipped" if result["rejected"] else "Matched" if m.eligible else "Needs Attention"
    a.reason = result["reason"]
    a.question = None
    return result


def discover():
    with Session() as s:
        config = s.get(Integration, 1).config
        roles = preferences(s)["roles"]
        queries = list(dict.fromkeys(roles[:3])) or ["Data Analyst"]
        eligible_count = s.query(Match).filter_by(eligible=True).count()
        target_limit = s.get(Control, 1).data.get("limit", 20)
        query_sources = {"Remotive", "Jobicy", "Adzuna", "JSearch"}
        for name, arg in config.items():
            if not arg or name not in CONNECT:
                continue
            src = source(s, name)
            cooldown = 3600 if (name == "Remotive" and eligible_count < target_limit) else (21600 if name == "Remotive" else 1800)
            if src.checked and time.time() - src.checked < cooldown:
                continue
            src.checked = time.time()
            src.status = "Checking"
            s.commit()
            try:
                total = 0
                skipped = 0
                args = list(mapping()) if name == "Employer" else arg.split(",") if name in BOARDS else [""]
                search_terms = queries if name in query_sources else [queries[0]]
                for org in args[:10]:
                    for q in search_terms:
                        for raw in CONNECT[name](org.strip(), q):
                            try:
                                item = Listing(**raw)
                            except ValueError:
                                skipped += 1
                                continue
                            if ingest(s, item, name, name == "Employer"):
                                total += 1
                            s.commit()
                src.status = f"{total} new • {skipped} invalid"
                log(s, name + " • " + src.status)
            except Exception as e:
                s.rollback()
                src = source(s, name)
                src.status = "Unavailable • " + type(e).__name__
                log(s, name + " • " + src.status, notice=True)
            s.commit()


def one(s, model, app):
    return s.query(model).filter_by(app=app).first()


def put(s, model, app, **values):
    row = one(s, model, app)
    if not row:
        row = model(app=app)
        s.add(row)
    for k, v in values.items():
        setattr(row, k, v)


def attention(s, a, reason, question=None):
    a.status = "Needs Attention"
    a.reason = reason
    a.question = question
    log(s, reason, a.id, True)


def channel(j, c):
    host = urlsplit(j["url"]).hostname
    cfg = mapping().get(host, {})
    trusted_employer = (
        j.get("trusted") and cfg.get("company") == j["company"] and cfg.get("permission")
    )
    if c.data.get("email") and valid_mail(j) and not j.get("questions"):
        if trusted_employer and not cfg.get("acceptsEmail", True):
            pass
        else:
            return "email"
    if (
        trusted_employer
        and c.data.get("employerApiEnabled", True)
        and cfg.get("steps")
        and forms.allowed(j["url"], host, cfg)
    ):
        return "form"
    return "manual"


def verify_listing(j):
    """Immediately before sending, verify the listing is valid and not expired."""
    host = urlsplit(j["url"]).hostname
    if j.get("trusted") or host in mapping():
        try:
            for raw in CONNECT["Employer"](host, ""):
                if raw.get("url") != j["url"]:
                    continue
                current = Listing(**raw).model_dump()
                return all(current[k] == j.get(k) for k in current)
        except Exception:
            return False
        return False
    try:
        safe_url(j["url"])
    except Exception:
        return False
    if j.get("deadline") and j["deadline"] < time.time():
        return False
    try:
        import httpx
        r = httpx.head(j["url"], timeout=6, follow_redirects=True)
        if r.status_code in (404, 410):
            return False
    except Exception:
        pass
    return valid_mail(j) and risk(j) == "Low Risk"


def within_cap(s, src, c):
    start = midnight(c.data)
    slots = (
        s.query(Application)
        .join(Job, Job.id == Application.job)
        .filter(or_(Application.applied >= start, Application.reserved >= start))
    )
    return (
        slots.count() < min(c.data["limit"], 50)
        and slots.filter(Job.source == src).count() < c.data["perSource"]
    )


def process(aid, manual=False, expected=None):
    with Session() as s:
        lock(s)
        a = s.get(Application, aid)
        c = s.get(Control, 1)
        if not a or a.status not in PENDING or a.applied or a.reserved or a.closed:
            return
        gen = c.generation
        if expected is not None and gen != expected:
            return
        job = s.get(Job, a.job)
        j = job.details
        m = s.query(Match).filter_by(job=job.id).one()
        result = score(s, job, a, m)
        pr = s.get(Profile, 1)
        if result["rejected"] or not pr.verified or not pr.resume:
            if not result["rejected"]:
                attention(s, a, "Upload a resume and confirm your profile")
            s.commit()
            return
        p = profile(s)
        bank = answers(s)
        settings = c.data
        s.commit()
        data, letter = writing.build(p, j, result, settings)
        lock(s)
        if c.generation != gen or a.applied or a.reserved or a.status not in PENDING:
            return
        put(s, Version, aid, data=data, resume=pr.resume)
        put(s, Letter, aid, body=letter)
        pairs = {q: suggest(q, p, bank) for q in j["questions"]}
        put(s, Submitted, aid, data=pairs)
        unknown = next((q for q, v in pairs.items() if not v), None)
        via = channel(j, c)
        if unknown:
            attention(s, a, "Answer or review this question", unknown)
        elif not m.eligible:
            attention(s, a, result["reason"])
        elif j["letterRequired"] and not letter:
            attention(s, a, "Enable the required cover letter")
        elif via == "manual":
            attention(s, a, "Documents ready • finish on the original job site")
        elif c.sandbox or c.state != "Running" or (settings["mode"] == "Manual" and not manual):
            a.status = "Ready to Submit"
            a.reason = "Prepared • awaiting live approval"
        elif not within_cap(s, job.source, c):
            a.status = "Queued"
            a.reason = "Daily or source limit reached"
        elif not enabled(gen):
            attention(s, a, "Server settings changed. Authorize again.")
        else:
            a.status = "Processing"
            a.reserved = time.time()
            a.reason = "Awaiting confirmation"
            s.commit()

            def guard():
                if not enabled(gen):
                    return False
                with Session() as fresh:
                    pending = fresh.get(Application, aid)
                    return bool(
                        pending
                        and pending.status == "Processing"
                        and not pending.closed
                        and evaluate(j, profile(fresh), preferences(fresh))["eligible"]
                    )

            try:
                if not verify_listing(j):
                    raise Review("Employer listing changed, closed or unavailable. Verify manually.")
                pdf = writing.document("pdf", data["rows"])
                if via == "email":
                    files = {"Resume.pdf": pdf}
                    if j["letterRequired"]:
                        files["CoverLetter.pdf"] = writing.document(
                            "pdf", [["text", t] for t in letter.splitlines()]
                        )
                    evidence = gmail.send(j["email"], data["subject"], data["short"], guard, files)
                else:
                    host = urlsplit(job.url).hostname
                    evidence = forms.submit(job.url, host, mapping()[host], p, bank, pdf, guard, pairs)
                if not evidence or not evidence.get("message") and not evidence.get("confirmation"):
                    raise Uncertain()
            except Review as e:
                a.reserved = None
                attention(s, a, str(e), str(e) if via == "form" else None)
            except Uncertain:
                a.status = "Verification Required"
                a.reason = "Submission result unknown. Verify externally before resolving."
                log(s, a.reason, aid, True)
            except Exception as exc:
                a.status = "Failed"
                a.reserved = None
                a.reason = "Pre-submission failure • " + type(exc).__name__
                log(s, a.reason, aid, True)
            else:
                a.thread = evidence.get("thread")
                a.status = "Applied"
                a.applied = time.time()
                a.reserved = None
                a.reason = "Gmail accepted the message" if a.thread else "Employer confirmation captured"
                s.add(Proof(app=aid, evidence=evidence))
                put(s, Submitted, aid, data=dict(pairs))
                gmail.schedule(s, a, settings)
                log(s, a.reason, aid, True)
        s.commit()


def followups():
    with Session() as s:
        c = s.get(Control, 1)
        gen = c.generation
        if not c.data["followups"] or not enabled(gen):
            return
        for row in (
            s.query(Follow)
            .filter(Follow.status == "Scheduled", Follow.due <= time.time())
            .order_by(Follow.ordinal)
        ):
            a = s.get(Application, row.app)
            job = s.get(Job, a.job)
            j = job.details
            gmail.sync(s, a)
            lock(s)
            if row.status != "Scheduled":
                continue
            if (
                a.reply
                or a.closed
                or a.status != "Applied"
                or (j.get("deadline") and j["deadline"] < time.time())
                or channel(j, c) != "email"
                or not verify_listing(j)
            ):
                row.status = "Cancelled"
                s.commit()
                continue
            if not enabled(gen):
                return
            if row.ordinal == 2:
                first = s.query(Follow).filter_by(app=a.id, ordinal=1).one()
                if first.status != "Sent" or first.updated + 86400 > time.time():
                    continue
            row.status = "Verification Required"
            s.commit()
            try:
                data = gmail.send(
                    j["email"],
                    "Re: " + one(s, Version, a.id).data["subject"],
                    f"Dear hiring team,\n\nI’m following up on my application for {job.title}. I would welcome any update on the hiring timeline.\n\nRegards,\n{profile(s)['name']}",
                    lambda: enabled(gen),
                    thread=a.thread,
                )
                row.remote = data["message"]
                row.status = "Sent"
                log(s, "Follow-up accepted by Gmail", a.id)
            except Exception:
                log(s, "Check follow-up delivery", a.id, True)
            s.commit()


def records(s):
    q = (
        s.query(Application, Job, Match, Source)
        .join(Job, Job.id == Application.job)
        .join(Match, Match.job == Job.id)
        .join(Source, Source.id == Job.source)
    )
    return [
        dict(
            id=a.id,
            created=a.created,
            applied=a.applied,
            status=a.status,
            reason=a.reason,
            question=a.question,
            source=src.name,
            match=m.info,
            notes=a.notes,
            reply=a.reply,
            **{k: v for k, v in j.details.items() if k not in ("description", "questions", "trusted")},
        )
        for a, j, m, src in q.order_by(Application.id.desc())
    ]


def report(s, days):
    settings = s.get(Control, 1).data
    start = midnight(settings) - (days - 1) * 86400
    items = records(s)
    new = [r for r in items if r["created"] >= start]
    sent = [r for r in items if (r["applied"] or 0) >= start]
    c = s.get(Control, 1)

    def top(data):
        return ", ".join(f"{x} ({n})" for x, n in Counter(data).most_common(6)) or "—"

    zero_reason = "—"
    if not sent:
        if c.sandbox:
            zero_reason = "Sandbox mode active"
        elif c.state != "Running":
            zero_reason = f"Automation {c.state.lower()}"
        elif not s.get(Mail, 1) and settings.get("email"):
            zero_reason = "Gmail disconnected"
        elif not any(i["match"]["eligible"] for i in new):
            zero_reason = "No eligible jobs discovered"
        else:
            zero_reason = "Manual approval or site submission required"

    return {
        "Jobs discovered": len(new),
        "Eligible jobs": sum(i["match"]["eligible"] for i in new),
        "Applications submitted": len(sent),
        "Emails sent": sum(1 for r in sent if r.get("email")),
        "Companies contacted": ", ".join(dict.fromkeys(r["company"] for r in sent)) or "—",
        "Daily target": settings["limit"],
        "Reasons for zero applications": zero_reason,
        "Excellent matches": sum(i["match"]["score"] >= 90 for i in new),
        "Strong matches": sum(80 <= i["match"]["score"] < 90 for i in new),
        "Manual actions required": sum(
            i["status"] in ("Needs Attention", "Verification Required") for i in items
        ),
        "Duplicates skipped": s.query(Log).filter(Log.created >= start).count()
        and sum(i.text == "Duplicate skipped" for i in s.query(Log).filter(Log.created >= start)),
        "Irrelevant jobs skipped": sum(
            i["status"] == "Skipped" and i["match"]["risk"] != "High Risk" for i in new
        ),
        "Suspicious jobs blocked": sum(i["match"]["risk"] == "High Risk" for i in new),
        "Recruiter responses": s.query(Message).filter(Message.created >= start).count(),
        **{
            k: sum(
                i["status"] == k and i["updated"] >= start
                for i in [dict(status=a.status, updated=a.updated) for a in s.query(Application)]
            )
            for k in ("Shortlisted", "Interview", "Rejected", "Failed")
        },
        "Average match score": round(sum(i["match"]["score"] for i in new) / len(new)) if new else None,
        "Top hiring companies": top(i["company"] for i in new),
        "Most demanded skills": top(k for i in new for k in i["match"]["matched"] + i["match"]["missing"]),
        "Missing skills": top(k for i in new for k in i["match"]["missing"]),
        "Next discovery": settings["schedule"]["discover"] + " " + settings["zone"],
        "Applications": ORIGIN + "/#applications",
        "Pending actions": ORIGIN + "/#attention",
    }
