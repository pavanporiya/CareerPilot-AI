"""Database outbox shared by the local loop, FastAPI background tasks, and cloud cron."""

import threading, time, uuid
from datetime import timedelta
from sqlalchemy import or_
from .workflow import *
from . import gmail

_drain_lock = threading.Lock()
_BOOT_TIME = time.time()


def next_slot(c):
    if c.state != "Running":
        return None
    now = now_local(c.data)
    for add in range(8):
        d = now + timedelta(days=add)
        if not c.data.get("weekends", True) and d.weekday() >= 5:
            continue
        for name, stamp in sorted(c.data["schedule"].items(), key=lambda pair: pair[1]):
            when = d.replace(hour=int(stamp[:2]), minute=int(stamp[3:]), second=0, microsecond=0)
            if when > now:
                return dict(task=name, time=when.timestamp())


def enqueue(s, name, slot=None):
    c = s.get(Control, 1)
    s.add(Task(slot=slot or str(uuid.uuid4()), name=name, state="Queued", generation=c.generation))


def recover_tasks(s, retry_failed=False, on_startup=False, force=False):
    now = time.time()
    recovered = 0
    c = s.get(Control, 1)
    # Cancel queued tasks belonging to an older generation so they never block UI/queue.
    stale_queued = s.query(Task).filter(Task.state == "Queued", Task.generation != c.generation).all()
    for task in stale_queued:
        task.state = "Cancelled"
        task.error = "Superseded by newer automation state"
        task.ended = now
        recovered += 1

    for a in s.query(Application).filter(
        Application.status == "Processing", Application.reserved < now - 900
    ):
        a.status = "Verification Required"
        a.reason = "Worker interrupted • check confirmation"
        log(s, a.reason, a.id, True)
        recovered += 1

    running_q = s.query(Task).filter(Task.state == "Running")
    if not force:
        if on_startup:
            running_q = running_q.filter(Task.updated < _BOOT_TIME)
        else:
            running_q = running_q.filter(or_(Task.lease < now, Task.updated < now - 300))

    for task in running_q.all():
        if task.generation != c.generation:
            task.state = "Cancelled"
            task.lease = None
            task.ended = now
            task.error = "Cancelled after state change"
        elif task.attempts < 3:
            task.state = "Queued"
            task.lease = None
            task.error = "Recovered interrupted execution; queued for retry"
        else:
            task.state = "Failed"
            task.lease = None
            task.ended = now
            task.error = f"{task.name}: exceeded max retry attempts"
            s.add(Error(detail=task.error))
        recovered += 1

    run_q = s.query(Run).filter(Run.state == "Running")
    if not force and not on_startup:
        run_q = run_q.filter(Run.created < now - 300)
    elif on_startup:
        run_q = run_q.filter(Run.created < _BOOT_TIME)
    for run in run_q.all():
        run.state = "Failed"
        run.ended = now

    if retry_failed:
        for task in s.query(Task).filter(Task.state == "Failed", Task.created >= now - 7 * 86400):
            task.state = "Queued"
            task.attempts = 0
            task.lease = None
            task.error = None
            task.ended = None
            recovered += 1
        for a in s.query(Application).filter(Application.status == "Failed", Application.closed == False):
            a.status = "Queued"
            a.reason = "Queued for retry"
            recovered += 1
    return recovered


def tick():
    with Session() as s:
        lock(s)
        c = s.get(Control, 1)
        now = time.time()
        c.cron_at = now
        local = now_local(c.data)
        recover_tasks(s, retry_failed=False)
        if c.state == "Running" and (c.data.get("weekends", True) or local.weekday() < 5):
            for name, stamp in sorted(c.data["schedule"].items(), key=lambda pair: pair[1]):
                slot = local.date().isoformat() + "/" + name
                when = local.replace(hour=int(stamp[:2]), minute=int(stamp[3:]), second=0, microsecond=0)
                if (
                    when.timestamp() >= (c.started or c.created) - 60
                    and local >= when
                    and not s.query(Task).filter_by(slot=slot).first()
                ):
                    enqueue(s, name, slot)
        s.commit()


def generate():
    with Session() as s:
        c = s.get(Control, 1)
        gen = c.generation
        today = now_local(c.data).date().isoformat()
        for days in (1, 7, 30):
            period = today + "/" + str(days)
            obj = s.query(Report).filter_by(period=period).first() or Report(period=period)
            obj.data = report(s, days)
            s.add(obj)
            s.commit()
            if days == 1 and c.data["reportEmail"] and not obj.emailed and enabled(gen) and s.get(Mail, 1):
                obj.emailed = True
                s.commit()
                gmail.send(
                    s.get(Mail, 1).tokens["email"],
                    "CareerPilot AI — Daily Job Report " + today,
                    "\n".join(f"{k} — {v}" for k, v in obj.data.items()),
                    lambda: enabled(gen),
                )


def perform(name, gen):
    with Session() as s:
        settings = s.get(Control, 1).data
    if name in ("discover", "refresh", "all") and settings.get("discoverEnabled", True):
        discover()
    if name in ("analyze", "deduplicate", "rank", "apply", "remaining", "all"):
        with Session() as s:
            if name == "deduplicate":
                log(s, "Duplicate check • unique job keys enforced at import")
                s.commit()
                return
            q = (
                s.query(Application, Job, Match)
                .join(Job, Application.job == Job.id)
                .join(Match, Match.job == Job.id)
                .filter(Application.status.in_(PENDING))
            )
            if name == "analyze":
                if settings.get("matchEnabled", True):
                    for a, j, m in q:
                        if not a.question:
                            score(s, j, a, m)
                s.commit()
                return
            rows = sorted(
                q.all(), key=lambda x: (-x[2].score, -x[2].info.get("priority", 0), -x[1].created)
            )
            if name == "rank":
                for a, j, m in rows:
                    if m.eligible and a.status == "Matched":
                        a.status = "Queued"
                s.commit()
                return
            ids = [a.id for a, j, m in rows if m.eligible and a.status != "Needs Attention"]
        for aid in ids:
            with Session() as s:
                if s.get(Control, 1).generation != gen:
                    break
            try:
                process(aid, expected=gen)
            except Exception as e:
                with Session() as s:
                    a = s.get(Application, aid)
                    if a and not a.applied and not a.reserved:
                        a.status = "Failed"
                        a.reason = "Preparation failed"
                    log(s, "Check application • " + type(e).__name__, aid, True)
                    s.commit()
    if name in ("mail", "all"):
        with Session() as s:
            if s.get(Mail, 1) and s.get(Control, 1).data.get("interviewTracking", True):
                gmail.sync(s)
        followups()
    if name in ("report", "all"):
        generate()


def drain():
    with Session() as s:
        lock(s)
        now = time.time()
        c = s.get(Control, 1)
        c.heartbeat = now
        q = (
            s.query(Task)
            .filter(Task.state == "Queued", or_(Task.lease == None, Task.lease <= now))
            .order_by(Task.id)
        )
        if not DB.startswith("sqlite"):
            q = q.with_for_update(skip_locked=True)
        task = q.first()
        if not task:
            s.commit()
            return False
        if task.generation != c.generation:
            task.state = "Cancelled"
            task.error = "Superseded by newer automation state"
            task.ended = now
            s.commit()
            return True
        task.state = "Running"
        task.attempts += 1
        task.started = now
        task.ended = None
        task.error = None
        task.lease = now + 600
        run = Run(name=task.name, state="Running")
        s.add(run)
        s.commit()
        try:
            perform(task.name, task.generation)
            run.state = task.state = "Completed"
            task.lease = None
            task.ended = time.time()
        except Exception as exc:
            s.rollback()
            run.state = "Failed"
            retry = task.attempts < 3
            task.state = "Queued" if retry else "Failed"
            task.lease = time.time() + (60 * (2**task.attempts)) if retry else None
            task.ended = None if retry else time.time()
            detail = f"{task.name}: {type(exc).__name__}: {str(exc)[:180]}"
            task.error = detail
            s.add(Error(detail=detail))
            log(s, "Check " + task.name + " • " + type(exc).__name__, notice=True)
        run.ended = time.time()
        s.get(Control, 1).heartbeat = run.ended
        log(s, task.name.title() + " • " + run.state)
        s.commit()
        return True


def drain_all(max_tasks=25):
    if not _drain_lock.acquire(blocking=False):
        return 0
    count = 0
    try:
        for _ in range(max_tasks):
            if not drain():
                break
            count += 1
    finally:
        _drain_lock.release()
    return count


def cycle():
    tick()
    drain_all(25)


if __name__ == "__main__":
    init()
    while True:
        try:
            cycle()
        except Exception as e:
            print("Scheduler retry", type(e).__name__, flush=True)
        time.sleep(10)
