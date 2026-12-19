"""Bridge Playwright to FastAPI with no listening ports or outside network."""

import os, sys, json, base64, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as root:
    os.environ.update(
        DATA_DIR=root,
        ENVIRONMENT="test",
        DATABASE_URL="sqlite:///" + (Path(root) / "browser.db").as_posix(),
        ENABLE_LIVE="false",
        AI_PROVIDER="local",
        EMPLOYERS_JSON="{}",
        PUBLIC_ORIGIN="http://pilot.test",
    )
    from fastapi.testclient import TestClient
    from backend.app.main import app, LOGIN_KEY, engine, writing

    with TestClient(app) as c:
        print(
            json.dumps(
                dict(
                    key=LOGIN_KEY,
                    resume=base64.b64encode(
                        writing.document(
                            "pdf",
                            [
                                ["title", "Example User"],
                                ["text", "user@example.com"],
                                ["text", "Python and SQL"],
                            ],
                        )
                    ).decode(),
                )
            ),
            flush=True,
        )
        for line in sys.stdin:
            q = json.loads(line)
            response = c.request(
                q["method"], q["path"], headers=q["headers"], content=base64.b64decode(q["body"])
            )
            print(
                json.dumps(
                    dict(
                        status=response.status_code,
                        headers=dict(response.headers),
                        body=base64.b64encode(response.content).decode(),
                    )
                ),
                flush=True,
            )
    engine.dispose()
