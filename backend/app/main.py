import base64, csv, httpx, io, re, threading, urllib.parse as url
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from .scheduler import enqueue, next_slot, drain, drain_all, tick, recover_tasks
from .workflow import *
from .matching import key_for, DANGER, safe_url
from .connectors import capabilities, attribution
from .schemas import Setup
from . import gmail, writing


@asynccontextmanager
async def lifespan(app):
    init()
    try:
        with Session() as s:
            recover_tasks(s, retry_failed=False, on_startup=True)
            s.commit()
    except Exception:
        pass
    yield


app = FastAPI(
    title="CareerPilot AI",
    version="1.0",
    lifespan=lifespan,
    docs_url=None if PROD else "/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
rates = defaultdict(deque)
mutex = threading.Lock()


def error(message, status=400):
    raise HTTPException(status, message)


SESSION_REMEMBER_TTL = 2592000  # 30 days
SESSION_SHORT_TTL = 43200  # 12 hours
SESSION_MAX_AGE = 7776000  # 90 days absolute cap


def authenticated(req: Request):
    token = req.cookies.get("pilot", "")
    if not token:
        return False
    now = time.time()
    with Session() as s:
        row = (
            s.query(Auth)
            .filter(
                Auth.kind.in_(["session", "session_short"]),
                Auth.digest == digest(token),
                Auth.expires > now,
            )
            .first()
        )
        if not row or row.created + SESSION_MAX_AGE <= now:
            return False
        if row.kind == "session" and row.expires - now < 15 * 86400:
            new_exp = min(now + SESSION_REMEMBER_TTL, row.created + SESSION_MAX_AGE)
            row.expires = new_exp
            s.commit()
            req.state.renew_session = (token, int(new_exp - now))
        return True


def google_ready():
    return all(os.getenv(k) for k in ("OWNER_EMAIL", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"))


@app.middleware("http")
async def secure(req: Request, call_next):
    path = req.url.path
    is_cron = path == "/api/cron/tick"
    public = path in ("/api/auth", "/api/login", "/api/health", "/api/oauth/login", "/api/oauth/callback") or is_cron
    if not is_cron and req.method != "GET" and (
        req.headers.get("origin") != ORIGIN or req.headers.get("x-careerpilot") != "1"
    ):
        return JSONResponse({"detail": "Check origin and request header"}, 403)
    if int(req.headers.get("content-length", "0") or "0") > 7_000_000:
        return JSONResponse({"detail": "Upload limit exceeded"}, 413)
    if not is_cron and req.method != "GET" and "content-length" not in req.headers:
        return JSONResponse({"detail": "Content length required"}, 411)
    if path != "/api/health":
        with mutex:
            hits = rates[(req.client.host if req.client else "local", path if public else "private")]
            while hits and hits[0] < time.time() - 60:
                hits.popleft()
            if len(hits) >= (10 if path == "/api/login" else 300):
                return JSONResponse({"detail": "Slow down and retry in a minute"}, 429)
            hits.append(time.time())
    if not public and not authenticated(req):
        return JSONResponse({"detail": "Sign in again"}, 401)
    res = await call_next(req)
    renew = getattr(req.state, "renew_session", None)
    if renew:
        token, max_age = renew
        res.set_cookie(
            "pilot", token, httponly=True, secure=PROD, samesite="lax", max_age=max_age, path="/api"
        )
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
        }
    )
    return res


@app.exception_handler(RequestValidationError)
async def invalid(req, e):
    err = e.errors()[0]
    return JSONResponse({"detail": ".".join(map(str, err["loc"][1:])) + " " + err["msg"]}, 422)


@app.exception_handler(ValueError)
async def bad(req, e):
    return JSONResponse({"detail": str(e)[:150]}, 400)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/auth")
def auth(request: Request):
    return dict(signed=authenticated(request), google=google_ready(), local=not PROD)


def session_cookie(s, res, remember=True):
    token = secrets.token_urlsafe(36)
    ttl = SESSION_REMEMBER_TTL if remember else SESSION_SHORT_TTL
    kind = "session" if remember else "session_short"
    s.query(Auth).filter(Auth.expires < time.time()).delete()
    s.add(Auth(kind=kind, digest=digest(token), expires=time.time() + ttl))
    s.commit()
    res.set_cookie("pilot", token, httponly=True, secure=PROD, samesite="lax", max_age=ttl, path="/api")


@app.post("/api/login")
def login(body: dict, res: Response):
    if PROD or not secrets.compare_digest(str(body.get("key", "")).encode(), LOGIN_KEY.encode()):
        error("Invalid access key", 401)
    with Session() as s:
        session_cookie(s, res, bool(body.get("remember", True)))
    return {"ok": True}


@app.post("/api/logout")
def logout(request: Request, res: Response):
    token = request.cookies.get("pilot", "")
    with Session() as s:
        if token:
            s.query(Auth).filter_by(digest=digest(token)).delete()
            s.commit()
    res.delete_cookie("pilot", path="/api")
    return {"ok": True}


@app.post("/api/logout/all")
def logout_all(res: Response):
    with Session() as s:
        s.query(Auth).filter(Auth.kind.in_(["session", "session_short"])).delete()
        s.commit()
    res.delete_cookie("pilot", path="/api")
    return {"ok": True}


@app.get("/api/oauth/{action}")
def oauth(action: str, request: Request, state: str = "", code: str = "", remember: int = 1):
    if not google_ready():
        error("Google credentials missing")
    with Session() as s:
        if action in ("login", "gmail"):
            raw = secrets.token_urlsafe(30)
            flow_kind = "gmail" if action == "gmail" else ("login_remember" if remember else "login_short")
            s.add(Auth(kind=flow_kind, digest=digest(raw), expires=time.time() + 600))
            s.commit()
            r = RedirectResponse(gmail.google_url(raw, action == "gmail"))
            r.set_cookie(
                "flow", raw, max_age=600, httponly=True, secure=PROD, samesite="lax", path="/api/oauth"
            )
            return r
        flow = s.query(Auth).filter_by(digest=digest(state)).filter(Auth.expires > time.time()).first()
        if (
            action != "callback"
            or not flow
            or flow.kind not in ("login", "login_remember", "login_short", "gmail")
            or request.cookies.get("flow") != state
        ):
            error("Expired OAuth request")
        kind = flow.kind
        s.delete(flow)
        s.commit()
        try:
            user, tokens = gmail.exchange(code)
        except Exception:
            return RedirectResponse(ORIGIN + "/?error=oauth")
        owner = s.get(User, 1)
        if owner.subject and owner.subject != user["sub"]:
            error("Account mismatch", 403)
        owner.subject = user["sub"]
        r = RedirectResponse(ORIGIN + "/#integrations" if kind == "gmail" else ORIGIN + "/")
        if kind == "gmail":
            existing = s.get(Mail, 1)
            refresh = tokens.get("refresh_token") or (existing.tokens.get("refresh_token") if existing else "")
            if (
                not authenticated(request)
                or not refresh
                or not all(k in tokens.get("scope", "") for k in ("gmail.readonly", "gmail.send"))
            ):
                error("Reconnect and grant Gmail permissions")
            s.merge(Mail(id=1, tokens={"refresh_token": refresh, "email": user["email"]}))
            stop(s)
        session_cookie(s, r, remember=(kind != "login_short"))
        r.delete_cookie("flow", path="/api/oauth")
        return r


def revoke(s):
    row = s.get(Mail, 1)
    if row:
        try:
            httpx.post(
                "https://oauth2.googleapis.com/revoke",
                data={"token": row.tokens["refresh_token"]},
                timeout=10,
            ).raise_for_status()
        except Exception:
            error("Google revocation failed. Revoke access in your Google account and retry.", 502)
        s.delete(row)


@app.post("/api/disconnect")
def disconnect():
    with Session() as s:
        lock(s)
        stop(s)
        s.commit()
        revoke(s)
        s.commit()
    return {"ok": True}


@app.post("/api/resumes")
def upload(file: UploadFile):
    name = (file.filename or "").replace("\\", "/").split("/")[-1][:145]
    raw = file.file.read(6_000_001)
    if not name.lower().endswith((".docx", ".pdf")) or not raw or len(raw) > 6_000_000:
        error("Use a PDF or DOCX up to 6 MB")
    content = base64.b64encode(raw).decode()
    with Session() as s:
        val = digest(content)
        r = s.query(Resume).filter_by(checksum=val).first()
        if not r:
            try:
                extracted = writing.parse(name, content)
            except Exception:
                error("Could not read this resume. Check file, password or OCR support.")
            r = Resume(name=name, checksum=val, content=content, extracted=extracted)
            s.add(r)
            log(s, "Resume parsed • confirmation required")
            s.commit()
        return dict(id=r.id, name=r.name, **r.extracted)


@app.get("/api/resumes/{rid}")
def original(rid: int):
    with Session() as s:
        r = s.get(Resume, rid)
        if not r:
            error("Resume missing", 404)
        return attachment(base64.b64decode(r.content), r.name)


@app.post("/api/setup")
def setup(body: Setup):
    with Session() as s:
        lock(s)
        pr = s.get(Profile, 1)
        c = s.get(Control, 1)
        if body.resume and not s.get(Resume, body.resume):
            error("Select a saved resume")
        stop(s)
        data = body.profile
        pref = body.preferences.model_dump()
        save_sections(s, data)
        save_sections(s, pref)
        pr.data = {k: v for k, v in data.items() if k not in SECTIONS}
        pr.verified = body.verified
        pr.resume = body.resume
        s.get(Pref, 1).data = {k: v for k, v in pref.items() if k != "blocked"}
        c.data = body.settings.model_dump()
        for a in s.query(Application).filter(
            Application.status.in_(PENDING + ["Skipped"]), Application.applied == None
        ):
            if a.closed:
                continue
            for model in (Letter, Submitted, Version):
                s.query(model).filter_by(app=a.id).delete()
            score(s, s.get(Job, a.job), a, s.query(Match).filter_by(job=a.job).one())
        log(s, "Profile confirmed" if body.verified else "Draft saved")
        s.commit()
    return {"ok": True}


@app.post("/api/answer")
def answer(body: dict):
    q = str(body.get("question", "")).strip()
    value = str(body.get("answer", "")).strip()
    if not q or len(q) > 600 or len(value) > 3000 or re.search(DANGER, norm(q)):
        error("Review this question on the employer site")
    with Session() as s:
        lock(s)
        k = key_for(q)
        a = s.query(Answer).filter_by(key=k).first()
        if not value:
            if a:
                s.delete(a)
        else:
            a = a or Answer(key=k)
            a.data = dict(question=q, answer=value)
            s.add(a)
        log(s, "Answer bank updated")
        s.commit()
    return {"ok": True}


@app.post("/api/sources")
def sources(body: dict):
    config = {}
    for k, v in body.items():
        if not v:
            continue
        if k not in CONNECT:
            error("Unsupported source")
        if k in BOARDS and not re.fullmatch(r"[\w-]+(?:,\s*[\w-]+){0,9}", str(v)):
            error("Use comma-separated board names")
        config[k] = v if k in BOARDS else True
    with Session() as s:
        lock(s)
        stop(s)
        s.get(Integration, 1).config = config
        log(s, "Discovery sources saved")
        s.commit()
    return {"ok": True}


@app.post("/api/jobs/reevaluate")
def reevaluate_jobs():
    with Session() as s:
        lock(s)
        total = 0
        eligible = 0
        for a in s.query(Application).filter(Application.applied == None, Application.closed == False):
            for model in (Letter, Submitted, Version):
                s.query(model).filter_by(app=a.id).delete()
            res = score(s, s.get(Job, a.job), a, s.query(Match).filter_by(job=a.job).one())
            total += 1
            if res["eligible"]:
                eligible += 1
        log(s, f"Re-evaluated {total} jobs • {eligible} eligible")
        s.commit()
    return {"ok": True, "evaluated": total, "eligible": eligible}


@app.post("/api/jobs")
def add(item: Listing):
    with Session() as s:
        aid = ingest(s, item, attribution(item.url))
        s.commit()
        if not aid:
            error("Duplicate vacancy skipped", 409)
        return {"id": aid}


@app.get("/api/jobs/{aid}")
def detail(aid: int):
    with Session() as s:
        a = s.get(Application, aid)
        if not a:
            error("No application", 404)
        j = s.get(Job, a.job)
        v = one(s, Version, aid)
        l = one(s, Letter, aid)
        claims = one(s, Submitted, aid)
        proof = one(s, Proof, aid)
        return dict(
            description=j.details["description"],
            channel=channel(j.details, s.get(Control, 1)),
            documents=v.data if v else None,
            resume=v.resume if v else None,
            letter=l.body if l else "",
            answers=claims.data if claims else {},
            proof=proof.evidence if proof else None,
            events=[
                dict(text=o.text, time=o.created)
                for o in s.query(Log).filter_by(app=aid).order_by(Log.id.desc())
            ],
        )


@app.post("/api/jobs/{aid}/{action}")
def update(aid: int, action: str, body: dict):
    with Session() as s:
        lock(s)
        a = s.get(Application, aid)
        c = s.get(Control, 1)
        if not a:
            error("Unknown application")
        if action == "notes":
            a.notes = str(body.get("text", ""))[:4000]
        elif action == "skip" and not a.applied and not a.reserved:
            a.closed = True
            a.status = "Skipped"
            a.reason = "Skipped by owner"
        elif action == "close":
            a.closed = True
            gmail.stop_follow(s, a)
        elif action == "confirm" and not a.applied and a.status != "Processing":
            proof = str(body.get("proof", "")).strip()
            if len(proof) < 6 or len(proof) > 500:
                error("Enter the actual receipt reference")
            s.add(Proof(app=aid, evidence={"ownerReported": proof}))
            a.applied = time.time()
            a.reserved = None
            a.status = "Applied"
            a.reason = "Owner recorded an external receipt"
        elif action == "status" and a.applied and body.get("status") in RESPONSES:
            a.status = body["status"]
            a.reason = "Status updated by owner"
            gmail.stop_follow(s, a)
        elif (
            action in ("prepare", "approve", "retry") and not a.applied and not a.reserved and not a.closed
        ):
            if a.status == "Failed" and action == "retry":
                a.status = "Queued"
            if a.status not in PENDING:
                error("Not eligible for preparation")
            if action == "approve" and (c.sandbox or c.state != "Running" or a.status != "Ready to Submit"):
                error("Live approval unavailable")
            generation = c.generation
            s.commit()
            process(aid, action == "approve", generation)
            return {"ok": True}
        else:
            error("Action unavailable for this status")
        log(s, "Owner • " + action + " • " + a.status, aid)
        s.commit()
    return {"ok": True}


def attachment(content, name):
    name = re.sub(r"[^\w.-]", "_", name)
    mime = {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "csv": "text/csv",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "json": "application/json",
    }.get(name.split(".")[-1].lower(), "text/plain")
    return Response(
        content,
        media_type=mime,
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + url.quote(name)},
    )


@app.get("/api/file/{aid}/{ext}")
def file(aid: int, ext: str):
    with Session() as s:
        v = one(s, Version, aid)
        a = s.get(Application, aid)
        if not v or ext not in ["pdf", "docx", "txt", "json"]:
            error("Prepare documents first")
        j = s.get(Job, a.job).details
        name = "_".join((v.data["rows"][0][1], j["title"], j["company"]))[:150]
        if ext == "json":
            return attachment(
                json.dumps(dict(description=j["description"], **v.data), indent=2), name + ".json"
            )
        if ext == "txt":
            return attachment(one(s, Letter, aid).body, name + "_Letter.txt")
        return attachment(writing.document(ext, v.data["rows"]), name + "." + ext)


@app.get("/api/export/{ext}")
def export(ext: str, ids: str = ""):
    with Session() as s:
        if ext == "json":
            import sqlalchemy

            data = {
                m.class_.__tablename__: [
                    {k: getattr(x, k) for k in m.columns.keys() if k not in ("checksum", "subject")}
                    for x in s.query(m.class_)
                ]
                for m in Base.registry.mappers
                if m.class_ not in (Auth, Mail)
            }
            return attachment(json.dumps(data, ensure_ascii=False), "CareerPilot_private.json")
        if ext not in ("xlsx", "csv"):
            error("Choose CSV or XLSX")
        rows = [
            [
                "ID",
                "Company",
                "Role",
                "Location",
                "Mode",
                "Compensation",
                "Source",
                "Score",
                "Applied",
                "Status",
                "Job URL",
                "Notes",
            ]
        ]
        for r in records(s):
            if ids and str(r["id"]) not in ids.split(","):
                continue
            salary = r["salary"] or (str(r["amount"]) + " " + r["unit"] if r["amount"] is not None else "")
            row = [
                r["id"],
                r["company"],
                r["title"],
                r["location"],
                r["mode"],
                salary,
                r["source"],
                r["match"]["score"],
                datetime.fromtimestamp(r["applied"], ZoneInfo("UTC")).isoformat() if r["applied"] else "",
                r["status"],
                r["url"],
                r["notes"] or "",
            ]
            rows.append(
                [
                    "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "@", "-", "+")) else v
                    for v in row
                ]
            )
        if ext == "xlsx":
            return attachment(writing.document("xlsx", rows), "Applications.xlsx")
        out = io.StringIO()
        csv.writer(out).writerows(rows)
        return attachment(out.getvalue().encode("utf-8-sig"), "Applications.csv")


@app.post("/api/cron/tick")
def cron_tick(request: Request, bg: BackgroundTasks):
    secret_val = os.getenv("CRON_SECRET", "").strip()
    if not secret_val:
        error("CRON_SECRET not configured", 503)
    auth_hdr = request.headers.get("authorization", "")
    provided = auth_hdr[7:].strip() if auth_hdr.lower().startswith("bearer ") else request.headers.get("x-cron-secret", "").strip()
    if not provided or not secrets.compare_digest(provided.encode(), secret_val.encode()):
        error("Unauthorized cron trigger", 401)
    tick()
    bg.add_task(drain_all, 25)
    with Session() as s:
        queued = s.query(Task).filter_by(state="Queued").count()
    return {"ok": True, "queued": queued, "ts": time.time()}


@app.post("/api/gmail/test")
def test_gmail():
    try:
        res = gmail.send_test()
        with Session() as s:
            log(s, "Test email sent to owner • " + res["message"], notice=True)
            s.commit()
        return {"ok": True, "message": res["message"]}
    except Exception as exc:
        error(str(exc), 400)


@app.post("/api/control/{action}")
def control(action: str, body: dict, bg: BackgroundTasks):
    with Session() as s:
        lock(s)
        c = s.get(Control, 1)
        if action in ("stop", "pause"):
            stop(s, "Stopped" if action == "stop" else "Paused")
        elif action == "revoke":
            c.sandbox = True
            c.generation += 1
            s.query(Consent).filter(Consent.revoked == None).update({"revoked": time.time()})
            log(s, "Live authorization revoked • switched to sandbox")
        elif action in ("sandbox", "live"):
            if action == "live":
                if os.getenv("ENABLE_LIVE") != "true" or not s.get(Profile, 1).verified:
                    error("Confirm profile and enable ENABLE_LIVE on the server")
                if body.get("consent") != "AUTHORIZE" or body.get("generation") != c.generation:
                    error("Review and authorize the current settings")
                if any(c.data.get(k) for k in ("email", "followups", "reportEmail")) and not s.get(Mail, 1):
                    error("Connect Gmail first")
            stop(s)
            c.sandbox = action != "live"
            c.state = "Running"
            c.started = time.time()
            if not c.sandbox:
                s.add(
                    Consent(
                        generation=c.generation,
                        scope=dict(settings=c.data, preferences=preferences(s), **approval_scope(c)),
                    )
                )
        elif action in ("all", "discover", "mail", "report"):
            recover_tasks(s, retry_failed=False)
            active = s.query(Task).filter(Task.state.in_(["Queued", "Running"]), Task.name == action).first()
            if active:
                if active.state == "Queued" and active.created < time.time() - 120:
                    active.state = "Cancelled"
                    active.error = "Superseded by manual run"
                else:
                    error("Run already in progress")
            enqueue(s, action)
            bg.add_task(drain_all)
        elif action == "recover":
            count = recover_tasks(s, retry_failed=True, force=True)
            if count or s.query(Task).filter_by(state="Queued").first():
                bg.add_task(drain_all)
        elif action == "read":
            s.query(Notice).update({"seen": True})
        else:
            error("Unknown operation")
        if action != "read":
            log(s, "Control • " + action)
        s.commit()
    return {"ok": True}


@app.post("/api/delete")
def delete(body: dict):
    if body.get("confirm") != "DELETE":
        error("Confirm deletion")
    with Session() as s:
        lock(s)
        stop(s)
        s.commit()
        revoke(s)
        s.flush()
        s.delete(s.get(User, 1))
        s.commit()
        seed(s)
    return {"ok": True}


@app.get("/api/report/{days}")
def get_report(days: int):
    if days not in (1, 7, 30):
        error("Choose 1, 7 or 30 days")
    with Session() as s:
        return report(s, days)


@app.get("/api/state")
def state():
    with Session() as s:
        c = s.get(Control, 1)
        p = profile(s)
        pr = s.get(Profile, 1)
        bank = answers(s)
        account = s.get(Mail, 1)
        last = s.query(Run).filter_by(state="Completed").order_by(Run.ended.desc()).first()
        last_run = s.query(Run).order_by(Run.id.desc()).first()
        last_err = s.query(Error).order_by(Error.id.desc()).first()
        active_tasks = s.query(Task).filter(Task.state.in_(["Queued", "Running"])).count()
        running_tasks = s.query(Task).filter_by(state="Running").count()
        completed_tasks = s.query(Task).filter_by(state="Completed").count()
        failed_tasks = s.query(Task).filter_by(state="Failed").count()
        now = time.time()
        stuck_tasks = s.query(Task).filter(
            ((Task.state == "Running") & ((Task.lease < now) | (Task.updated < now - 300)))
            | ((Task.state == "Queued") & (Task.created < now - 900))
        ).count()
        recent_tasks = [
            dict(
                id=t.id,
                name=t.name,
                slot=t.slot,
                state=t.state,
                attempts=t.attempts,
                error=t.error,
                created=t.created,
                started=t.started,
                ended=t.ended,
                lease=t.lease,
            )
            for t in s.query(Task).order_by(Task.id.desc()).limit(15)
        ]
        try:
            s.execute(text("SELECT 1"))
            db_ok = True
        except Exception:
            db_ok = False
        today_ts = midnight(c.data)
        all_rows = (
            s.query(Application, Match, Job, Source)
            .join(Match, Match.job == Application.job)
            .join(Job, Job.id == Application.job)
            .join(Source, Source.id == Job.source)
            .all()
        )
        daily_summary = dict(
            discovered=sum(1 for a, _, _, _ in all_rows if a.created >= today_ts),
            eligible=sum(1 for a, m, _, _ in all_rows if a.created >= today_ts and m.eligible),
            applied=sum(1 for a, _, _, _ in all_rows if a.applied and a.applied >= today_ts),
            failed=sum(1 for a, _, _, _ in all_rows if a.status == "Failed" and a.updated >= today_ts),
        )
        rej_counts = {}
        src_stats = {}
        for a, m, j, src in all_rows:
            st = src_stats.setdefault(
                src.name, dict(name=src.name, discovered=0, eligible=0, applied=0, failed=0, status=src.status)
            )
            st["discovered"] += 1
            if m.eligible:
                st["eligible"] += 1
            else:
                for r in (m.info.get("rejected") or m.info.get("review") or [m.info.get("reason") or "Unknown"]):
                    rej_counts[r] = rej_counts.get(r, 0) + 1
            if a.applied:
                st["applied"] += 1
            if a.status == "Failed":
                st["failed"] += 1
        top_rejections = sorted(
            [dict(reason=k, count=v) for k, v in rej_counts.items()], key=lambda x: -x["count"]
        )[:8]
        hb_ok = bool(c.heartbeat and time.time() - c.heartbeat < 1200)
        cron_ok = bool(c.cron_at and time.time() - c.cron_at < 1800)
        if c.state == "Paused":
            truthful = "Paused"
        elif c.state == "Stopped":
            truthful = "Stopped"
        elif running_tasks > 0:
            truthful = "Processing"
        elif not hb_ok and not cron_ok and c.state == "Running":
            truthful = "Worker offline"
        elif not pr.verified:
            truthful = "Authorization required"
        elif c.data.get("email") and not account:
            truthful = "Gmail disconnected"
        elif c.state == "Running":
            truthful = "Scheduled"
        else:
            truthful = c.state
        why_stopped = None
        if c.state == "Stopped":
            why_stopped = "Automation stopped (after setup/source change or emergency stop). Click Start sandbox schedule or Enable Live Mode."
        elif c.state == "Paused":
            why_stopped = "Automation paused by owner."
        why_run_disabled = (
            f"{running_tasks} task(s) currently running — wait or click Recover & retry."
            if running_tasks > 0
            else None
        )
        live_env = os.getenv("ENABLE_LIVE") == "true"
        owner_env = os.getenv("OWNER_EMAIL", "").strip().lower()
        gmail_email = account.tokens.get("email") if account else None
        live_checklist = [
            dict(label="Server ENABLE_LIVE=true", ok=live_env),
            dict(label="Profile verified", ok=bool(pr.verified)),
            dict(label="Active resume uploaded", ok=bool(pr.resume)),
            dict(label="Gmail connected", ok=bool(account) or not c.data.get("email")),
            dict(label="Eligible jobs available", ok=any(m.eligible for _, m, _, _ in all_rows)),
        ]
        return dict(
            profile=p,
            preferences=preferences(s),
            settings={**DEFAULT["settings"], **c.data},
            verified=pr.verified,
            resume=pr.resume,
            control=dict(
                state=c.state,
                truthfulStatus=truthful,
                workerOnline=hb_ok,
                cronOnline=cron_ok,
                cronHeartbeat=c.cron_at,
                sandbox=c.sandbox,
                generation=c.generation,
                heartbeat=c.heartbeat,
                lastTrigger=c.cron_at or (last_run.created if last_run else None),
                lastError=last_err.detail if last_err else None,
                next=next_slot(c),
                last=last.ended if last else None,
                live=live_env,
                employers=list(mapping()),
                today=midnight(c.data),
                pending=active_tasks,
                running=running_tasks,
                completedTasks=completed_tasks,
                failedTasks=failed_tasks,
                stuckTasks=stuck_tasks,
                tasks=recent_tasks,
                whyStopped=why_stopped,
                whyRunDisabled=why_run_disabled,
                rejectionReasons=top_rejections,
                sourceStats=sorted(src_stats.values(), key=lambda x: -x["discovered"]),
                liveChecklist=live_checklist,
                gmailReadiness=dict(
                    connected=bool(account),
                    email=gmail_email,
                    ownerMatch=bool(gmail_email and owner_env and gmail_email.lower() == owner_env),
                    hasRefresh=bool(account and account.tokens.get("refresh_token")),
                ),
                dailyReport=report(s, 1),
                dbHealthy=db_ok,
                dailySummary=daily_summary,
                gmailEmail=gmail_email,
            ),
            sources=capabilities({x.name: x for x in s.query(Source)}, s.get(Integration, 1).config),
            resumes=[dict(id=x.id, name=x.name, created=x.created, **x.extracted) for x in s.query(Resume)],
            answers=list(bank.values()),
            suggestions={q: suggest(q, p, bank) for q in DEFAULT["questions"]},
            jobs=records(s),
            states=STATES,
            responses=RESPONSES,
            google=google_ready(),
            gmail=bool(account),
            ai=os.getenv("AI_PROVIDER", "local"),
            logs=[
                dict(text=x.text, time=x.created, id=x.app)
                for x in s.query(Log).order_by(Log.id.desc()).limit(200)
            ],
            notices=[
                dict(text=x.text, time=x.created)
                for x in s.query(Notice).filter_by(seen=False).order_by(Notice.id.desc()).limit(30)
            ],
            mail=[
                dict(id=x.app, remote=x.remote, category=x.category, created=x.created, **x.data)
                for x in s.query(Message).order_by(Message.id.desc()).limit(200)
            ],
            interviews=[dict(id=x.app, **x.details) for x in s.query(Interview)],
            followups=[
                dict(id=x.app, due=x.due, status=x.status, number=x.ordinal) for x in s.query(Follow)
            ],
            docs=[
                dict(
                    id=x.app,
                    letter=one(s, Letter, x.app).body if one(s, Letter, x.app) else "",
                    ats=x.data["ats"],
                )
                for x in s.query(Version)
            ],
        )
