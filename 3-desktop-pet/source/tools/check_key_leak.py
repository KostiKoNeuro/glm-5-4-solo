r"""Safety checks for shipping: the API key must exist only in .env, nowhere else.

  python tools\check_key_leak.py

Prints pass/fail per location. Never prints the key itself.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTRA = [os.path.join(ROOT, "dist", "Axo.exe"), os.path.join(ROOT, "build", "work")]
SKIP_DIRS = {".git", "__pycache__"}


def key_value():
    with open(os.path.join(ROOT, ".env"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("KIE_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'").encode()
    return b""


def scan(path, key):
    """Return list of files containing the key (text form or UTF-16 form)."""
    hits = []
    forms = [key, key.decode().encode("utf-16-le")]
    for dp, dns, fns in os.walk(path):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            p = os.path.join(dp, fn)
            if os.path.normpath(p) == os.path.normpath(os.path.join(ROOT, ".env")):
                continue
            try:
                with open(p, "rb") as f:
                    data = f.read()
            except OSError:
                continue
            if any(form and form in data for form in forms):
                hits.append(os.path.relpath(p, ROOT))
    return hits


def main():
    key = key_value()
    if not key:
        print("no key in .env")
        return 1
    bad = 0
    for name, path in [("project folder", ROOT)] + [(os.path.basename(p), p) for p in EXTRA]:
        if not os.path.exists(path):
            print(f"[ skip] {name}: not present")
            continue
        hits = scan(path, key)
        bad += len(hits)
        print(f"[{'FAIL' if hits else 'PASS'}] {name}" + ((" -> " + ", ".join(hits)) if hits else ""))
    # .gitignore must list .env
    gi = os.path.join(ROOT, ".gitignore")
    ok = False
    if os.path.isfile(gi):
        with open(gi, encoding="utf-8") as f:
            ok = any(line.strip() == ".env" for line in f)
    print(["[FAIL]", "[PASS]"][ok], ".gitignore lists .env")
    return 1 if (bad or not ok) else 0


if __name__ == "__main__":
    sys.exit(main())
