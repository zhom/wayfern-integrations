from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

TOKEN_NAMES = ("WAYFERN_API_TOKEN", "WAYFERN_TOKEN")
SPIDER = Path(__file__).with_name("spider.py")


def crawl(requests: Sequence[dict[str, Any]], settings: dict[str, Any]) -> dict[str, Any]:
    """Run a spider in its own process, because a reactor starts only once."""
    given = any("TOKEN" in name for name in settings)
    env = {k: v for k, v in os.environ.items() if not (given and k in TOKEN_NAMES)}
    done = subprocess.run(
        [sys.executable, str(SPIDER)],
        input=json.dumps({"requests": list(requests), "settings": settings}),
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
        check=False,
    )
    if not done.stdout:
        raise AssertionError(done.stderr[-3000:])
    return {**json.loads(done.stdout), "log": done.stderr}
