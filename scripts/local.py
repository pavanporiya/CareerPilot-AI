"""Run the packaged dashboard and API on loopback, with a local scheduler."""

import os, sys, webbrowser, threading, time, socket
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
os.chdir(root)
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from backend.app.main import app as api
from backend.app.db import LOGIN_KEY, PROD, ORIGIN, init
from backend.app.scheduler import cycle


def site():
    dist = root / "frontend/.next"
    if not (dist / "server/app/index.html").is_file():
        raise RuntimeError("Build frontend with npm run build or extract the complete release archive")
    shell = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @shell.get("/")
    async def index():
        return FileResponse(
            dist / "server/app/index.html",
            headers={
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'",
            },
        )

    shell.mount("/_next/static", StaticFiles(directory=dist / "static"))
    shell.mount("/", api)
    return shell


def runner(server):
    while not server.started:
        if server.should_exit:
            return
        time.sleep(0.1)
    webbrowser.open(ORIGIN + "/#access=" + LOGIN_KEY)
    while not server.should_exit:
        try:
            cycle()
        except Exception as exc:
            print("Worker retry", type(exc).__name__, flush=True)
        time.sleep(15)


if __name__ == "__main__":
    if PROD or ORIGIN != "http://127.0.0.1:3000":
        raise RuntimeError("Use the local development origin with this launcher")
    with socket.socket() as check:
        check.bind(("127.0.0.1", 3000))
    init()
    server = uvicorn.Server(uvicorn.Config(site(), host="127.0.0.1", port=3000, access_log=False))
    threading.Thread(target=runner, args=(server,), daemon=True).start()
    server.run()
