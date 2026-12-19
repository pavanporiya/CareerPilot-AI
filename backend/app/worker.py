from celery import Celery
import os
import ssl
from .scheduler import cycle

REDIS_URL = os.environ["REDIS_URL"]
celery = Celery("pilot", broker=REDIS_URL)
_ssl_opts = {"ssl_cert_reqs": ssl.CERT_REQUIRED} if REDIS_URL.startswith("rediss://") else None
celery.conf.update(
    timezone="UTC",
    broker_connection_retry_on_startup=True,
    **({"broker_use_ssl": _ssl_opts} if _ssl_opts else {}),
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    beat_schedule={"check-database": dict(task="pilot.cycle", schedule=30, options={"expires": 60})},
)


@celery.task(name="pilot.cycle")
def work():
    cycle()
