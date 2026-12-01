"""The pet: state machine, toss physics, sleep, feeding, clipboard reactions, and what to draw.

Coordinates are physical screen pixels; (x, y) is the centre of the current frame.
"""
import math
import random

from . import win
from .lines import REACTION_POSE, pick
from .sprites import SIDE

WALK, IDLE, SLEEP, HELD, AIR, LAND, DIZZY, EAT, REACT, PET, PERCH = range(11)
STATE_NAMES = ["WALK", "IDLE", "SLEEP", "HELD", "AIR", "LAND", "DIZZY", "EAT", "REACT", "PET",
               "PERCH"]
CATEGORIES = ["link", "number", "code", "long", "short", "image", "files"]


class Config:
    def __init__(self, idle_secs=60.0, perch=True):
        self.idle_secs = idle_secs      # seconds without input before the pet falls asleep
        self.perch = perch              # may land on the top edge of other windows when tossed
        self.react_secs = 5.0
        self.react_cooldown = 1.6
        self.hunger_secs = 1500.0       # minutes of uptime until the pet is hungry


def _rand(a, b):
    return random.uniform(a, b)


class Pet:
    def __init__(self, world, sprites, bubbles, lang, cfg, log=None):
        self.w, self.s, self.bubbles = world, sprites, bubbles
        self.lang, self.cfg, self.log_fn = lang, cfg, log
        sc = self.sc = sprites.sc
        m = world.primary()
        self.x = (m.l + m.r) / 2
        self.ground = m.floor
        self.dir = 1
        self.pose = "idle"
        self.frame_img = sprites.img["idle"]
        self.y = self.ground - self.frame_img.height / 2
        self.state = IDLE
        self.t = 0.0
        self.now = 0.0
        self.vx = self.vy = 0.0
        self.angle = 0.0
        self.spin = 0.0
        self.h0 = sprites.img["grab"].height
        self.w0 = sprites.img["grab"].width
        self.bubble = self.bubble_style = None
        self.bubble_until = 0.0
        self.hearts = []
        self.food = None
        self.hunger = 0.0
        self.forced = False
        self.awake_until = 0.0
        self.dragging = False
        self.idle_timer = 2.5
        self.walk_timer = 0.0
        self.walk_speed = 50.0
        self.next_blink = 3.0
        self.blink_until = 0.0
        self.next_chat = 45.0
        self.next_hungry = 0.0
        self.last_key = None
        self.last_react = -99.0
        self.last_cat = -1
        self.react_cat = "short"
        self.perch = None
        self.perch_rect = None
        self.perch_check = 0.0
        self.perch_leave = 0.0
        self.perch_cd = 0.0
        self.paused = False
        self.pause_timer = 0.0
        self.samples = []
        self.drag_off = (0.0, 0.0)
        self.hold_said = False
        self.woke_by_click = False
        self.fed_said = False
        self.feed_pending = False
        self.max_impact = 0.0
        self.idle_override = None      # test hook: pretend the user has been idle this long
        self.grace_until = None        # set on the first tick
        self.heart_side = 1
        self.hit_box = (0, 0, 0, 0)
        self.say(pick(lang, "start"), 5)

    # ---- helpers -----------------------------------------------------------
    def _log(self, msg):
        if self.log_fn:
            self.log_fn(msg)

    def _set(self, state):
        self.state = state
        self.t = 0.0
        self._log("state -> " + STATE_NAMES[state])

    def say(self, text, secs=4.0, style="speech"):
        self.bubble = text
        self.bubble_style = style
        self.bubble_until = self.now + secs
        self._log("say: " + text)

    def _p(self, name):
        return name + "_L" if (self.dir < 0 and name in SIDE) else name

    def _img(self, name, squash=None, angle=0.0):
        s = self.s
        im = s.img[name]
        if squash and tuple(squash) != (1.0, 1.0):
            im = s.squashed(name, *squash)
        if angle:
            im = s.rotated(name, angle)
        self.pose = name
        self.frame_img = im
        return im

    def _on_ground(self, floor=None):
        if floor is None:
            floor = self.w.floor(self.x, self.y)
        self.ground = floor
        self.y = floor - self.frame_img.height / 2

    @property
    def is_asleep(self):
        return self.state == SLEEP

    # ---- main tick ---------------------------------------------------------
    def tick(self, now, dt, idle_s):
        self.now = now
        self.t += dt
        self.hunger = min(1.0, self.hunger + dt / self.cfg.hunger_secs)
        self.perch_cd = max(0.0, self.perch_cd - dt)
        self.hearts = [h for h in self.hearts if now - h["born"] < h["life"]]
        if self.bubble is not None and now >= self.bubble_until:
            self.bubble = None
        if self.grace_until is None:
            self.grace_until = now + 12          # just launched: never asleep on arrival
        if self.state in (WALK, IDLE, PERCH) and not self.dragging:
            idle = self.idle_override if self.idle_override is not None else idle_s
            if self.forced or (idle >= self.cfg.idle_secs and now >= self.awake_until
                               and now >= self.grace_until):
                self._sleep()
        [self._walk, self._idle, self._sleeping, self._held, self._air, self._land, self._dizzy,
         self._eat, self._react, self._pet, self._perch][self.state](dt)

    # ---- states --------------------------------------------------------------
    def _walk_step(self, dt, left, right, floor):
        sc = self.sc
        self.x += self.dir * self.walk_speed * sc * dt
        half = self.frame_img.width / 2
        if self.x - half < left + 6:
            self.x = left + 6 + half
            self.dir = 1
        elif self.x + half > right - 6:
            self.x = right - 6 - half
            self.dir = -1
        idx = int(self.now * 7) % 2
        self._img(self._p("walk1" if idx == 0 else "walk2"))
        bob = abs(math.sin(self.now * 7 * math.pi)) * 2.0 * sc
        self._on_ground(floor)
        self.y -= bob

    def _walk(self, dt):
        m = self.w.monitor(self.x, self.y)
        self._walk_step(dt, m.l, m.r, m.floor)
        self.walk_timer -= dt
        if self.walk_timer <= 0:
            if random.random() < 0.75:
                self._set(IDLE)
                self.idle_timer = _rand(0.8, 3.5)
            else:
                self.dir *= -1
                self.walk_timer = _rand(2, 7)
                self.walk_speed = _rand(35, 70)

    def _start_walk(self):
        self._set(WALK)
        self.walk_timer = _rand(2, 7)
        self.walk_speed = _rand(35, 70)
        if random.random() < 0.35:
            self.dir *= -1

    def _idle(self, dt):
        if self.now >= self.next_blink:
            self.blink_until = self.now + 0.13
            self.next_blink = self.now + _rand(1.8, 5.5)
        name = "idle"
        if self.now < self.blink_until:
            name = "blink"
        elif self.hunger > 0.85 and int(self.now / 5) % 3 == 2:
            name = "hungry"
        self._img(self._p(name))
        self._on_ground()
        self.idle_timer -= dt
        if self.idle_timer <= 0:
            self._start_walk()
            return
        if self.bubble is None and self.hunger > 0.85 and self.now >= self.next_hungry:
            self.say(pick(self.lang, "hungry"), 4.0)
            self.next_hungry = self.now + _rand(100, 220)
        elif self.bubble is None and self.hunger <= 0.85 and self.now >= self.next_chat:
            self.say(pick(self.lang, "chat"), 3.5, "thought")
            self.next_chat = self.now + _rand(70, 170)

    def _sleep(self):
        if self.state in (HELD, AIR, EAT):
            return
        was = self.state
        self._set(SLEEP)
        if self.forced and was != SLEEP:
            self.say(pick(self.lang, "sleep_forced"), 2.5)

    def _sleeping(self, dt):
        self._img(self._p("sleep"), squash=(1.0, 1.0 + 0.035 * math.sin(self.now * 2.0)))
        if self.perch and not self._perch_rect_now():
            self._fall()                       # its window vanished under it
            return
        self._on_ground(self._floor())

    def _wake(self, reason):
        self.forced = False
        # a clipboard wake happens without any user input: stay up a while, then doze off again.
        # wakes by hand / tray come with real input, so the normal idle timer takes over.
        self.awake_until = self.now + 40 if reason == "clipboard" else 0.0
        if self.state == SLEEP:
            self._back_to_normal(_rand(1, 3))
            self.say(pick(self.lang, "wake_forced" if reason == "forced" else "wake"), 3)

    def _held(self, dt):
        still = len(self.samples) < 2 or math.hypot(
            self.samples[-1][1] - self.samples[0][1], self.samples[-1][2] - self.samples[0][2]) < 3
        wiggle = 6 * math.sin(self.now * 9) if still else 0
        self._img("grab", angle=wiggle)
        if self.t > 4 and not self.hold_said:
            self.hold_said = True
            self.say(pick(self.lang, "hold"), 3)

    def _air(self, dt):
        sc = self.sc
        prev_feet = self.y + self.h0 / 2
        self.vy += 2600 * sc * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.spin * dt
        feet = self.y + self.h0 / 2
        m = self.w.monitor(self.x, self.y)
        l, t, r, _ = self.w.virtual_bounds()
        hw = self.w0 / 2
        if self.x - hw < l:
            self.x = l + hw
            self.vx = abs(self.vx) * 0.55
        elif self.x + hw > r:
            self.x = r - hw
            self.vx = -abs(self.vx) * 0.55
        if self.y - self.h0 / 2 < t:
            self.y = t + self.h0 / 2
            self.vy = abs(self.vy) * 0.45
            self.spin *= 0.5
        if self.vy > 0:
            perch = None
            if self.cfg.perch and self.perch_cd <= 0:
                perch = self.w.find_perch(self.x, prev_feet, feet, self.now)
            if perch and perch[1][1] < m.floor - 2:
                self._land_on(perch)
                return
            if feet >= m.floor:
                impact = self.vy
                self.max_impact = max(self.max_impact, impact)
                self.y = m.floor - self.h0 / 2
                if impact > 420 * sc:
                    self.vy = -impact * 0.42
                    self.vx *= 0.5            # skids to a stop after a couple of bounces
                    self.spin *= 0.6
                else:
                    self._settle(m.floor)
                    return
        self._img("grab", angle=self.angle)

    def _settle(self, floor):
        self.vx = self.vy = self.spin = 0.0
        self.angle = 0.0
        self._img(self._p("idle"))
        self._on_ground(floor)
        hard = self.max_impact > 1150 * self.sc
        self.max_impact = 0.0
        if hard:
            self._set(DIZZY)
            self.say(pick(self.lang, "dizzy"), 2.5)
        else:
            self._set(LAND)

    def _land(self, dt):
        t = self.t
        sq = (1.24, 0.76) if t < 0.09 else (0.94, 1.06) if t < 0.18 else None
        self._img(self._p("idle"), squash=sq)
        self._on_ground(self._floor())
        if t > 0.42:
            if self.feed_pending:
                self.feed_pending = False
                self.feed()
            else:
                self._back_to_normal()

    def _dizzy(self, dt):
        self._img("dizzy")
        self._on_ground(self._floor())
        if self.t > 2.2:
            if self.feed_pending:
                self.feed_pending = False
                self.feed()
            else:
                self._back_to_normal()

    def _eat(self, dt):
        sc = self.sc
        self._on_ground(self._floor())
        t = self.t
        if t < 0.6:
            self._img(self._p("eat"))
            if self.food:
                f = self.food
                f["vy"] += 2600 * sc * dt
                f["y"] += f["vy"] * dt
                f["a"] += 4 * dt
                if f["y"] >= self.y - self.frame_img.height * 0.08:
                    self.food = None
                    self._hearts(2)
        elif t < 1.6:
            idx = int(self.now * 7) % 2
            self._img("eat2", squash=(1.05, 0.95) if idx else (0.97, 1.03))
        else:
            self._img("happy")
            self._on_ground(self._floor())
            self.y -= abs(math.sin(self.t * 9)) * 7 * sc
            if not self.fed_said:
                self.fed_said = True
                self.say(pick(self.lang, "fed"), 2.6)
                self._hearts(3)
            if t > 2.7:
                self.hunger = 0.0
                self._back_to_normal(_rand(1, 3))

    def _react(self, dt):
        self._img(self._p(REACTION_POSE[self.react_cat]))
        rect = self._perch_rect_now()
        if self.perch and rect:
            self._on_ground(rect[1])       # still standing on its window while it reacts
        else:
            self.perch = None
            self._on_ground()
        if self.t < 0.5:
            self.y -= abs(math.sin(self.t * 4 * math.pi)) * 6 * self.sc
        if (self.bubble is None and self.t > 1.2) or self.t > 8:
            self._back_to_normal()

    def _pet(self, dt):
        self._img("happy")
        self._on_ground(self._floor())
        self.y -= abs(math.sin(self.t * 7)) * 8 * self.sc
        if self.t > 1.1:
            self._back_to_normal(_rand(0.8, 2.5))

    def _back_to_normal(self, idle_time=None):
        """After a transient state: back onto its window if it still has one, else idle on the taskbar."""
        if self.perch:
            if self._perch_rect_now():
                self.paused = False
                self._set(PERCH)
                self.walk_timer = _rand(1, 3)
                return
            self.perch = None
        self._set(IDLE)
        self.idle_timer = _rand(0.6, 2.5) if idle_time is None else idle_time

    def _perch_rect_now(self):
        if not self.perch or not win.IsWindow(self.perch):
            return None
        rect = self.w.visible_rect(self.perch)
        return rect if rect and rect[3] - rect[1] >= 40 else None

    def _perch(self, dt):
        rect = self._perch_rect_now()
        if not rect or rect[3] - rect[1] < 40:
            self._fall()
            return
        dl = rect[0] - self.perch_rect[0]
        dtop = rect[1] - self.perch_rect[1]
        if abs(dl) > 90 or abs(dtop) > 90:
            self._fall()                       # the window jumped: lost its footing
            return
        self.x += dl                           # ride along with small moves
        self.perch_rect = rect
        l, t, r, _ = rect
        if self.t < 0.6 or self.paused:
            self._img(self._p("blink" if self.now < self.blink_until else "idle"))
            if self.now >= self.next_blink:
                self.blink_until = self.now + 0.13
                self.next_blink = self.now + _rand(1.8, 5.5)
            self._on_ground(t)
            if self.t >= 0.6:
                self.pause_timer -= dt
                if self.pause_timer <= 0:
                    self.paused = False
                    self.walk_timer = _rand(1.5, 4)
        else:
            self._walk_step(dt, l, r, t)
            self.walk_timer -= dt
            if self.walk_timer <= 0:
                if random.random() < 0.5:
                    self.paused = True          # stand still, but stay on the window
                    self.pause_timer = _rand(0.8, 2.5)
                else:
                    self.dir *= -1
                    self.walk_timer = _rand(1.5, 4)
        if self.now >= self.perch_check:
            self.perch_check = self.now + 0.35
            if self.w.occluded(self.perch, self.x, t - 3, self.now):
                self._fall()                   # something covered its window
                return
        if self.t > self.perch_leave:
            self._fall(jump=True)

    def _floor(self):
        """The surface under the pet: its window's top edge while perched, else the taskbar."""
        if self.perch:
            rect = self._perch_rect_now()
            if rect:
                self.perch_rect = rect
                return rect[1]
            self.perch = None
        return None

    def _fall(self, jump=False):
        sc = self.sc
        self.perch = None
        self._set(AIR)
        self.vx = self.dir * (120 * sc if jump else 40 * sc)
        self.vy = -170 * sc if jump else 0.0
        self.spin = self.angle = 0.0
        self.max_impact = 0.0
        self.perch_cd = 0.5

    def _land_on(self, perch):
        hwnd, rect = perch
        self.vx = self.vy = self.spin = 0.0
        self.angle = 0.0
        self.perch = hwnd
        self.perch_rect = rect
        self.paused = False
        self._img(self._p("idle"))
        self._on_ground(rect[1])
        self.max_impact = 0.0
        self._set(PERCH)
        self.walk_timer = _rand(1.5, 4)
        self.perch_leave = _rand(14, 32)
        self._log("perched on %x" % hwnd)
        if random.random() < 0.6:
            self.say(pick(self.lang, "perch"), 3)

    # ---- user actions --------------------------------------------------------
    def press(self, cx, cy):
        self.woke_by_click = self.state == SLEEP
        self._wake("grab")
        self.dragging = True
        self.perch = None
        self.feed_pending = False
        self._set(HELD)
        self.hold_said = False
        self.drag_off = (cx - self.x, cy - self.y)
        self.samples = [(self.now, cx, cy)]
        self._log("grab")

    def move(self, cx, cy):
        self.x = cx - self.drag_off[0]
        self.y = cy - self.drag_off[1]
        self.samples.append((self.now, cx, cy))
        self.samples = [s for s in self.samples if self.now - s[0] < 0.22]
        l, t, r, b = self.w.virtual_bounds()
        self.x = min(max(self.x, l + self.w0 / 2), r - self.w0 / 2)
        self.y = min(max(self.y, t + self.h0 / 2), b - self.h0 / 2)

    def release(self, click):
        self.dragging = False
        if click:
            self.click()
        else:
            self._throw()

    def click(self):
        self._on_ground(self._floor())
        if self.woke_by_click:
            self.woke_by_click = False
            self._back_to_normal(_rand(1.5, 3))   # it just woke up with a startle; leave it be
            return
        self._set(PET)
        self._hearts(3)
        self.say(pick(self.lang, "petted"), 2.5)
        self._log("petted")

    def _throw(self):
        # velocity from the last ~0.2 s only; if the cursor was held still, that is nothing
        s = [smp for smp in self.samples if self.now - smp[0] < 0.22]
        vx = vy = 0.0
        if len(s) >= 2 and s[-1][0] - s[0][0] > 0.01:
            dt = s[-1][0] - s[0][0]
            vx = (s[-1][1] - s[0][1]) / dt
            vy = (s[-1][2] - s[0][2]) / dt
        sc = self.sc
        vmax = 3200 * sc
        speed = math.hypot(vx, vy)
        if speed > vmax:
            vx, vy = vx * vmax / speed, vy * vmax / speed
            speed = vmax
        self.vx, self.vy = vx, vy
        if abs(vx) > 20:
            self.dir = 1 if vx > 0 else -1
        self.spin = max(-540.0, min(540.0, vx * 0.28 / sc))
        self.angle = 0.0
        self.max_impact = 0.0
        self.perch_cd = 0.0
        self._set(AIR)
        self._log("tossed vx=%.0f vy=%.0f" % (vx, vy))
        if speed > 1400 * sc:
            self.say(pick(self.lang, "fly"), 1.6)

    def feed(self):
        if self.dragging or self.state == HELD:
            self.say(pick(self.lang, "feed_held"), 2.5)
            return
        if self.state == AIR:
            self.feed_pending = True
            return
        was_asleep = self.state == SLEEP
        self.forced = False
        self._set(EAT)
        self._img(self._p("eat"))
        self._on_ground(self._floor())
        self.food = {"x": self.x + self.dir * self.frame_img.width * 0.3,
                     "y": self.y - self.frame_img.height / 2 - 240 * self.sc, "vy": 0.0, "a": 0.0}
        self.fed_said = False
        self._log("feed")
        if was_asleep:
            self.say(pick(self.lang, "fed_asleep"), 1.8)

    def toggle_sleep(self):
        """From the tray. Returns True if the pet is asleep now."""
        if self.dragging:
            return False
        if self.state == SLEEP:
            self._wake("forced")
            return False
        self.forced = True
        self._sleep()
        self._log("sleep (tray)")
        return True

    def react(self, cat, sub, info):
        now = self.now
        key = (cat, sub, tuple(sorted(info.items())))
        if key == self.last_key and now - self.last_react < 25:
            return False
        if now - self.last_react < self.cfg.react_cooldown:
            return False
        if self.dragging or self.state == HELD:
            return False
        self.last_key = key
        self.last_react = now
        self.last_cat = CATEGORIES.index(cat)
        self._log("react %s/%s" % (cat, sub))
        self._wake("clipboard")
        self._set(REACT)
        self.react_cat = cat
        self._img(self._p(REACTION_POSE[cat]))
        self._on_ground()
        self.say(pick(self.lang, cat, sub, info), self.cfg.react_secs)
        return True

    def _hearts(self, n):
        """Hearts rise beside the head (alternating sides), clear of the body and the bubble."""
        w = self.frame_img.width
        for i in range(n):
            self.heart_side *= -1
            self.hearts.append({"x": self.x + self.heart_side * _rand(0.42, 0.55) * w,
                                "y": self.y - 6 * self.sc,
                                "born": self.now + i * 0.13, "life": 1.3,
                                "size": _rand(18, 26) * self.sc})

    # ---- drawing -------------------------------------------------------------
    def hit(self, cx, cy):
        ix, iy, w, h = self.hit_box
        if not (ix <= cx < ix + w and iy <= cy < iy + h):
            return False
        try:
            return bool(self.s.mask(self.pose)[cy - iy, cx - ix])
        except IndexError:
            return False

    def scene(self):
        """([(image, x, y), ...], signature) in screen coordinates."""
        s, sc, now = self.s, self.sc, self.now
        img = self.frame_img
        w, h = img.size
        ix = int(round(self.x - w / 2))
        iy = int(round(self.y - h / 2))
        items = []
        sig = [self.state, ix, iy, id(img)]
        if self.state in (HELD, AIR, PERCH):
            ground = None
            if self.state != AIR:
                ground = self.ground
            else:
                m = self.w.monitor(self.x, self.y)
                top = self._perch_top_under(m)
                ground = top if top is not None else m.floor
        else:
            ground = self.ground
        if ground is not None:
            above = max(0, ground - (iy + h))
            a = int(46 * max(0.25, 1 - above / (650 * sc)))
            sw = int(w * 0.72 * max(0.45, 1 - above / (1100 * sc)))
            sh = s.shadow(sw, a)
            items.append((sh, ix + (w - sh.width) // 2, int(ground) - sh.height // 2 - 2))
        items.append((img, ix, iy))
        head_x = int(self.x + (self.dir * w * 0.22 if self.pose in SIDE else 0))
        head_y = iy + int(h * 0.28)
        for hv in self.hearts:
            u = (now - hv["born"]) / hv["life"]
            if u < 0:
                continue
            him = s.heart(int(hv["size"] * (0.5 + 0.5 * min(1.0, u * 4))), int(100 * (1 - u) ** 0.7))
            hx = int(hv["x"] + math.sin(u * 6) * 5 * sc - him.width / 2)
            hy = int(hv["y"] - u * 34 * sc)
            items.append((him, hx, hy))
            sig += [id(him), hx, hy]
        if self.food:
            f = self.food
            items.append((s.cookie, int(f["x"] - s.cookie.width / 2),
                          int(f["y"] - s.cookie.height / 2)))
            sig += [int(f["y"])]
        if self.state == SLEEP:
            z = s.zzz_frame(now)
            items.append((z, head_x + int(8 * sc), iy - z.height + int(16 * sc)))
            sig.append(id(z))
        if self.bubble:
            b = self.bubbles
            m = self.w.monitor(self.x, self.y)
            mg = b.margin
            im = b.render(self.bubble, "down", 0.5, self.bubble_style)
            by = min(head_y - int(6 * sc) - im.height + mg, iy + mg - im.height - 2)
            tail = "down"
            if by < m.t + 2:
                tail = "up"
                im = b.render(self.bubble, tail, 0.5, self.bubble_style)
                by = iy + h + int(6 * sc) - mg
            bx = min(max(head_x - im.width // 2, m.l + 4), m.r - im.width - 4)
            frac = (head_x - bx - mg) / max(1, im.width - 2 * mg)
            im = b.render(self.bubble, tail, frac, self.bubble_style)
            items.append((im, bx, by))
            sig += [self.bubble, bx, by, tail, round(frac, 3)]
        self.hit_box = (ix, iy, w, h)
        return items, tuple(sig)

    def _perch_top_under(self, m):
        """Floor for the shadow while flying: a window edge below the pet, else the taskbar."""
        x = int(self.x)
        best = None
        for hwnd, (l, t, r, b) in self.w.zlist(self.now):
            if l <= x < r and t >= self.y and (best is None or t < best):
                best = t
        return best
