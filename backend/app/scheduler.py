"""Database outbox shared by the local loop and Celery Beat."""

import os, time, uuid
from datetime import datetime, timedelta
from .workflow import *
from . import gmail


def next_slot(c):
    if c.state != "Running":
        return None
    now = now_local(c.data)
    for add in range(8):
        d = now + timedelta(days=add)
        if not c.data["weekends"] and d.weekday() >= 5:
            continue
        for name, stamp in sorted(c.data["schedule"].items(), key=lambda pair: pair[1]):
            when = d.replace(hour=int(stamp[:2]), minute=int(stamp[3:]), second=0, microsecond=0)
            if when > now:
                return dict(task=name, time=when.timestamp())


def enqueue(s, name, slot=None):
    c = s.get(Control, 1)
    s.add(Task(slot=slot or str(uuid.uuid4()), name=name, state="Queued", generation=c.generation))


def tick():
    with Session() as s:
        lock(s)
        c = s.get(Control, 1)
        c.heartbeat = time.time()
        local = now_local(c.data)
        for a in s.query(Application).filter(
            Application.status == "Processing", Application.reserved < time.time() - 900
        ):
            a.status = "Verification Required"
            a.reason = "Worker interrupted • check confirmation"
            log(s, a.reason, a.id, True)
        for task in s.query(Task).filter(Task.state == "Running", Task.lease < time.time()):
            task.state = "Queued" if task.attempts < 3 else "Failed"
        if c.state == "Running" and (c.data["weekends"] or local.weekday() < 5):
            for name, stamp in c.data["schedule"].items():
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
    if name in ("discover", "refresh", "all"):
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
                    if not a.applied and not a.reserved:
                        a.status = "Failed"
                        a.reason = "Preparation failed"
                    log(s, "Check application • " + type(e).__name__, aid, True)
                    s.commit()
    if name in ("mail", "all"):
        with Session() as s:
            if s.get(Mail, 1):
                gmail.sync(s)
        followups()
    if name in ("report", "all"):
        generate()


def drain():
    with Session() as s:
        lock(s)
        task = s.query(Task).filter_by(state="Queued").order_by(Task.id).first()
        if not task:
            return False
        if task.generation != s.get(Control, 1).generation:
            task.state = "Cancelled"
            s.commit()
            return True
        task.state = "Running"
        task.attempts += 1
        task.lease = time.time() + 1800
        run = Run(name=task.name, state="Running")
        s.add(run)
        s.commit()
        try:
            perform(task.name, task.generation)
            run.state = task.state = "Completed"
        except Exception as exc:
            s.rollback()
            run.state = "Failed"
            task.state = (
                "Queued" if task.name in ("mail", "analyze", "rank") and task.attempts < 3 else "Failed"
            )
            s.add(Error(detail=type(exc).__name__))
            log(s, "Check " + task.name + " • " + type(exc).__name__, notice=True)
        run.ended = time.time()
        log(s, task.name.title() + " • " + run.state)
        s.commit()
        return True


def cycle():
    tick()
    for _ in range(12):
        if not drain():
            break


if __name__ == "__main__":
    init()
    while True:
        try:
            cycle()
        except Exception as e:
            print("Scheduler retry", type(e).__name__, flush=True)
        time.sleep(10)
