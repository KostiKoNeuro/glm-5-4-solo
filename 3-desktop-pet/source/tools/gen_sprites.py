"""Generate the Axo sprite set through kie.ai (GPT Image 2.5 Flare).

Usage:
  python tools/gen_sprites.py ref              # character reference (text-to-image)
  python tools/gen_sprites.py poses            # all poses (image-to-image from the reference)
  python tools/gen_sprites.py poses --only walk1,blink
  python tools/gen_sprites.py credit           # just print the balance

Every task is appended to assets/gen_log.json (task id, credits, url). The key is never written
anywhere except .env. A hard budget (BUDGET_CREDITS) stops new tasks from being created.
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kie  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "assets", "raw")
LOG = os.path.join(ROOT, "assets", "gen_log.json")

BUDGET_CREDITS = 200.0          # $1.00 at 1 credit = $0.005
RESERVE_PER_TASK = 12.0         # assume up to this many credits per task when guarding the budget

STYLE = (
    "Art style: polished 2D cartoon mascot, bold clean dark-magenta outlines, flat colors with "
    "soft cel shading, adorable kawaii sticker look. "
    "The character is completely isolated on a fully transparent background (true alpha channel): "
    "no shadow, no floor, no scenery, no frame, no text, no watermark, no checkerboard pattern. "
    "Exactly one character, centered, filling about 85% of the image height."
)
CHARACTER = (
    "a cute chubby axolotl mascot named Axo: soft peachy-pink skin, a big round head, six feathery "
    "coral-red external gills (three on each side of the head), huge glossy black eyes with white "
    "highlights, a wide friendly smile, four short stubby legs with tiny toes, and a long tapered "
    "pink tail with a translucent fin. "
)

# name -> pose prompt. 'side' poses face RIGHT and get mirrored at runtime for walking left.
POSES = {
    "idle":    "full body, standing in a right-facing side profile view, all four legs on the ground, "
               "tail extended straight behind the body, relaxed and smiling",
    "blink":   "full body, standing in a right-facing side profile view, exactly like the reference "
               "but with its eyes closed contentedly (simple curved lines), smiling",
    "walk1":   "full body, right-facing side profile, mid-stride: the front leg lifted and reaching "
               "forward, the back leg pushing off the ground, body leaning slightly forward, cheerful",
    "walk2":   "full body, right-facing side profile, opposite stride: front leg planted under the "
               "chest, back leg swung forward, body leaning slightly forward, cheerful",
    "eat":     "full body, right-facing side profile, leaning forward eagerly with its mouth wide open "
               "in a big grin, pink tongue out, eyes sparkling, ready to catch a falling treat",
    "sleep":   "curled up fast asleep on its side on the ground, right-facing side profile, body in a "
               "loose loop, eyes closed contentedly, tail wrapped around the body, head resting on "
               "the ground, peaceful little smile",
    "eat2":    "three-quarter front view, standing, cheeks stuffed completely round, lips pressed "
               "together, blissful closed eyes, both front paws on its round belly",
    "happy":   "three-quarter front view, jumping straight up with joy, both front paws raised in "
               "the air, eyes as happy upside-down U arcs, mouth open in a cheerful laugh",
    "grab":    "three-quarter front view, dangling in mid-air as if picked up under the arms, all four "
               "limbs splayed outward, huge shocked eyes, tiny round open mouth, gills sticking out",
    "dizzy":   "three-quarter front view, sitting on its bottom on the ground, dizzy spiral eyes, "
               "wobbly mouth, a few tiny yellow stars circling above its head",
    "link":    "three-quarter front view, holding a big round magnifying glass up to one eye with a "
               "front paw (the eye looks huge behind the lens), curious suspicious look, other eye squinting",
    "number":  "three-quarter front view, head tilted, deeply confused: one eye squinted, wavy "
               "mouth, one paw scratching its head, a big question mark floating above its head",
    "code":    "three-quarter front view, wearing round black nerd glasses, intense staring eyes, "
               "a single sweat drop on the temple, one paw on its chin, thinking hard",
    "long":    "three-quarter front view, squashed flat under a tall wobbling stack of white papers, "
               "only its head and little splayed feet sticking out, overwhelmed wide eyes",
    "hungry":  "three-quarter front view, droopy pleading puppy eyes, both paws holding its belly, "
               "sad little pout",
}
SIDE_POSES = {"idle", "blink", "walk1", "walk2", "eat", "sleep"}

_lock = threading.Lock()


def _log(entry):
    with _lock:
        log = []
        if os.path.isfile(LOG):
            with open(LOG, encoding="utf-8") as f:
                try:
                    log = json.load(f)
                except ValueError:
                    log = []
        log.append(entry)
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "w", encoding="utf-8") as f:
            json.dump(log, f, indent=1, ensure_ascii=False)


def spent_so_far():
    if not os.path.isfile(LOG):
        return 0.0
    with open(LOG, encoding="utf-8") as f:
        try:
            log = json.load(f)
        except ValueError:
            return 0.0
    return float(sum((e.get("credits") or 0) for e in log))


def guard_budget():
    """Raise before creating a task if the budget would be exceeded."""
    used = spent_so_far()
    if used + RESERVE_PER_TASK > BUDGET_CREDITS:
        raise SystemExit(f"budget guard: {used:.0f} credits spent, refusing to start another task")


def run_one(key, name, model, prompt, ref_url=None):
    dest = os.path.join(RAW, f"{name}.png")
    if os.path.isfile(dest) and not args.force:
        print(f"[{name}] already exists, skip")
        return
    guard_budget()
    t0 = dt.datetime.now().timestamp()
    task_id = kie.create_task(key, model, prompt, [ref_url] if ref_url else None)
    print(f"[{name}] task {task_id}")
    res = kie.wait_task(key, task_id)
    if res["state"] != "success" or not res["urls"]:
        print(f"[{name}] FAILED: {res['fail_msg'] or res['state']}")
        _log({"name": name, "model": model, "task": task_id, "credits": res["credits_consumed"],
              "state": res["state"], "fail": res["fail_msg"],
              "time": dt.datetime.now().isoformat(timespec="seconds")})
        return
    os.makedirs(RAW, exist_ok=True)
    kie.download(res["urls"][0], dest)
    secs = dt.datetime.now().timestamp() - t0
    print(f"[{name}] ok in {secs:.0f}s, credits={res['credits_consumed']} -> {os.path.relpath(dest, ROOT)}")
    _log({"name": name, "model": model, "task": task_id, "credits": res["credits_consumed"],
          "state": "success", "url": res["urls"][0], "seconds": round(secs),
          "time": dt.datetime.now().isoformat(timespec="seconds")})


def _ref_url(key, ref_path):
    """Public URL of the reference. The generation result URL is already public, so prefer it;
    the upload endpoint is only a fallback (it answered 404 on both documented paths)."""
    if os.path.isfile(LOG):
        with open(LOG, encoding="utf-8") as f:
            try:
                log = json.load(f)
            except ValueError:
                log = []
        for e in reversed(log):
            if e.get("name") == "ref" and e.get("url"):
                import urllib.request
                try:
                    req = urllib.request.Request(e["url"], headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=30) as r:
                        if r.read() == open(ref_path, "rb").read():
                            return e["url"]
                except OSError:
                    pass
    return kie.upload(key, ref_path, "axo_reference.png")


def main():
    global args
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["ref", "poses", "credit"])
    p.add_argument("--only", default="")
    p.add_argument("--force", action="store_true", help="regenerate even if the file exists")
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()

    key = kie.load_key(ROOT)
    if args.stage == "credit":
        print(f"credits: {kie.credits(key):.2f}  (spent per log: {spent_so_far():.0f})")
        return

    if args.stage == "ref":
        prompt = ("Character reference: " + CHARACTER + POSES["idle"] + ". " + STYLE)
        run_one(key, "ref", kie.T2I, prompt)
        return

    ref_path = os.path.join(RAW, "ref.png")
    if not os.path.isfile(ref_path):
        raise SystemExit("run `gen_sprites.py ref` first")
    ref_url = _ref_url(key, ref_path)
    names = [n for n in (args.only.split(",") if args.only else POSES) if n]
    bad = [n for n in names if n not in POSES]
    if bad:
        raise SystemExit(f"unknown poses: {bad}")

    # the reference is the idle pose; keep the file for it as well
    idle_dest = os.path.join(RAW, "idle.png")
    if "idle" in names and not os.path.isfile(idle_dest):
        import shutil
        os.makedirs(RAW, exist_ok=True)
        shutil.copyfile(ref_path, idle_dest)
        names = [n for n in names if n != "idle"]

    def job(name):
        prompt = ("Use the attached image as the exact character reference. Draw the SAME axolotl: "
                  "identical colors, gills, eyes, proportions, outline weight and art style. "
                  "Draw that character in a new pose: " + POSES[name] + ". " + STYLE +
                  " The whole character and all its props are clearly separated from the image "
                  "edges with a wide empty transparent margin on every side.")
        try:
            run_one(key, name, kie.I2I, prompt, ref_url)
        except Exception as e:  # keep other jobs going
            print(f"[{name}] ERROR {type(e).__name__}: {e}")

    with cf.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        list(ex.map(job, names))
    print(f"done. credits spent per log: {spent_so_far():.0f}, balance now: {kie.credits(key):.2f}")


if __name__ == "__main__":
    main()
