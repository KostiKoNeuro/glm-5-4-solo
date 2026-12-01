"""Minimal kie.ai client for the sprite pipeline (build-time tool, never shipped).

The API key is read from .env and only ever used in the Authorization header.
Nothing in this module logs, prints or returns the key.
"""
import json
import os
import time
import urllib.error
import urllib.request

BASE = "https://api.kie.ai"
T2I = "gpt-image-2-5-flare-text-to-image"
I2I = "gpt-image-2-5-flare-image-to-image"


class KieError(Exception):
    pass


def load_key(start_dir=None):
    """Find .env in start_dir or its parents and return KIE_API_KEY."""
    d = os.path.abspath(start_dir or os.path.dirname(__file__))
    while True:
        env = os.path.join(d, ".env")
        if os.path.isfile(env):
            with open(env, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("KIE_API_KEY="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    raise KieError("KIE_API_KEY not found in any .env")


def _request(key, method, path, body=None, timeout=90, retries=4):
    url = BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode("utf-8")
            return json.loads(raw)
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            # 429 / 5xx are transient; 4xx other than 429 are not
            if e.code != 429 and e.code < 500:
                raise KieError(f"HTTP {e.code} on {path}: {detail}") from None
            last = KieError(f"HTTP {e.code} on {path}: {detail}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = KieError(f"network error on {path}: {type(e).__name__}")
        time.sleep(2 + 3 * attempt)
    raise last


def credits(key):
    d = _request(key, "GET", "/api/v1/chat/credit")
    if d.get("code") != 200:
        raise KieError(f"credit check failed: {d.get('msg')}")
    return float(d["data"])


def create_task(key, model, prompt, input_urls=None, aspect="1:1", resolution="1K"):
    inp = {"prompt": prompt, "aspect_ratio": aspect, "resolution": resolution,
           "background": "transparent"}
    if input_urls:
        inp["input_urls"] = list(input_urls)
    d = _request(key, "POST", "/api/v1/jobs/createTask",
                 {"model": model, "input": inp})
    if d.get("code") != 200 or not d.get("data", {}).get("taskId"):
        raise KieError(f"createTask failed: code={d.get('code')} msg={d.get('msg')}")
    return d["data"]["taskId"]


def wait_task(key, task_id, poll=4.0, max_seconds=900):
    """Poll until success/fail. Returns dict(state, urls, credits_consumed, fail_msg)."""
    t0 = time.time()
    while True:
        d = _request(key, "GET", f"/api/v1/jobs/recordInfo?taskId={task_id}")
        data = d.get("data") or {}
        state = data.get("state")
        if state == "success":
            res = data.get("resultJson")
            urls = []
            if res:
                try:
                    urls = json.loads(res).get("resultUrls") or []
                except ValueError:
                    urls = []
            return {"state": "success", "urls": urls,
                    "credits_consumed": data.get("creditsConsumed"), "fail_msg": ""}
        if state == "fail":
            return {"state": "fail", "urls": [],
                    "credits_consumed": data.get("creditsConsumed"),
                    "fail_msg": f"{data.get('failCode')}: {data.get('failMsg')}"}
        if time.time() - t0 > max_seconds:
            return {"state": "timeout", "urls": [], "credits_consumed": None,
                    "fail_msg": "poll timeout"}
        time.sleep(poll)


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        f.write(r.read())


def upload(key, path, name="reference.png"):
    import base64
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    body = {"base64Data": "data:image/png;base64," + b64,
            "uploadPath": "images/refs", "fileName": name}
    try:
        d = _request(key, "POST", "/api/file-base64-upload", body)
    except KieError:
        d = _request(key, "POST", "/api/v1/file-base64-upload", body)
    url = (d.get("data") or {}).get("downloadUrl")
    if not url:
        raise KieError(f"upload failed: code={d.get('code')} msg={d.get('msg')}")
    return url
