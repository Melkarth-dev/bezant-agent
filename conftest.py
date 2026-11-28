import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

TMP_DB = "/tmp/shop_agent_test_merchant.db"
TMP_TRACE = "/tmp/shop_agent_test_tool_calls.db"
os.environ["SHOP_DB_PATH"] = TMP_DB
os.environ["TRACE_DB_PATH"] = TMP_TRACE
os.environ["FORCE_FALLBACK"] = "1"

from merchant.app.seed import seed

seed(db_path=TMP_DB, force=True)

MERCHANT_PORT = 8899


@pytest.fixture(scope="session")
def merchant_url():
    import httpx

    url = f"http://127.0.0.1:{MERCHANT_PORT}"
    os.environ["MERCHANT_URL"] = url
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(MERCHANT_PORT)],
        cwd=REPO_ROOT / "merchant",
        env={**os.environ, "SHOP_DB_PATH": TMP_DB},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        try:
            if httpx.get(f"{url}/health", timeout=1).status_code == 200:
                break
        except Exception:
            time.sleep(0.5)
    else:
        proc.terminate()
        raise RuntimeError("merchant test server failed to start")
    yield url
    proc.terminate()
