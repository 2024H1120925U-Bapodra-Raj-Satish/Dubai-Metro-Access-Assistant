#!/bin/sh
set -eu
image=${1:-metro-assistant}
context=${DOCKER_CONTEXT:-default}
container=$(docker --context "$context" run --rm -d -e METRO_MODE=mock -p 127.0.0.1::8000 "$image")
trap 'docker --context "$context" stop "$container" >/dev/null' EXIT
address=$(docker --context "$context" port "$container" 8000/tcp)
python3 - "$address" <<'PY'
import json
import sys
import time
from urllib.request import Request, urlopen

base = f"http://{sys.argv[1]}"
for attempt in range(30):
    try:
        with urlopen(base + "/healthz", timeout=2) as response:
            assert json.load(response) == {"status": "ok", "mode": "mock"}
        break
    except OSError:
        if attempt == 29:
            raise
        time.sleep(1)
with urlopen(base + "/") as response:
    assert "Dubai Metro Access Assistant" in response.read().decode()
for question, expected in [
    ("I have a suitcase and my friend uses a wheelchair.", "Mock response"),
    ("Is the Union station lift working now?", "800 9090"),
]:
    request = Request(base + "/api/chat", json.dumps({"question": question}).encode(),
                      {"Content-Type": "application/json"})
    with urlopen(request, timeout=5) as response:
        body = json.load(response)
    assert expected in body["answer"] and body["citations"]
    if "suitcase" in question:
        assert len(body["checklist"]) == 3
print("Docker smoke passed: health, bundled UI, luggage plus accessibility, live lift guidance")
PY
