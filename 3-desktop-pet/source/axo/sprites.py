"""Sprite runtime: loading, DPI scaling, flip / squash / rotate, and the extras drawn in code."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

POSES = ["idle", "blink", "walk1", "walk2", "eat", "sleep", "eat2", "happy", "grab", "dizzy",
         "link", "number", "code", "long", "hungry"]
SIDE = {"idle", "blink", "walk1", "walk2", "eat", "sleep"}     # drawn facing right
BASE_BODY_H = 104          # idle sprite height in px at 100% DPI


def resource_dir():
    base = getattr(sys, "_MEIPASS", None) if getattr(sys, "frozen", False) else None
    if base:
        return os.path.join(base, "axo", "res")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "res")


def load_font(names, size):
    root = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for n in names:
        p = os.path.join(root, n)
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default(size)


class SpriteSet:
    """All poses scaled for the current monitor DPI plus the code-drawn extras."""

    def __init__(self, res_dir, dpi):
        self.sc = dpi / 96.0
        raw = {n: Image.open(os.path.join(res_dir, n + ".png")).convert("RGBA") for n in POSES}
        k = BASE_BODY_H * self.sc / raw["idle"].height
        self.img = {}
        for n, im in raw.items():
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))),
                           Image.LANCZOS)
            self.img[n] = im
            if n in SIDE:
                self.img[n + "_L"] = im.transpose(Image.FLIP_LEFT_RIGHT)
        self._masks = {}
        self._rot = {}
        self._sq = {}
        self._shadow = self._make_shadow()
        self._heart = self._make_heart()
        self._cookie = self._make_cookie()
        self.zzz = self._make_zzz()
        self._var = {}

    # ---- frames ---------------------------------------------------------
    def mask(self, name):
        """Dilated 'is this pixel part of the pet' mask, for hit testing."""
        m = self._masks.get(name)
        if m is None:
            a = np.asarray(self.img[name])[..., 3] > 24
            p = np.pad(a, 1)
            m = (p[:-2, :-2] | p[:-2, 1:-1] | p[:-2, 2:] | p[1:-1, :-2] | p[1:-1, 1:-1]
                 | p[1:-1, 2:] | p[2:, :-2] | p[2:, 1:-1] | p[2:, 2:])
            if len(self._masks) > 64:
                self._masks.clear()
            self._masks[name] = m
        return m

    def rotated(self, name, angle):
        """Rotated copy; angle quantised to 4 degrees so the cache stays small."""
        q = round(angle / 4.0) * 4 % 360
        key = (name, q)
        im = self._rot.get(key)
        if im is None:
            im = self.img[name].rotate(-q, resample=Image.BICUBIC, expand=True) if q else \
                self.img[name]
            if len(self._rot) > 80:
                self._rot.clear()
            self._rot[key] = im
        return im

    def squashed(self, name, fx, fy):
        key = (name, round(fx, 2), round(fy, 2))
        im = self._sq.get(key)
        if im is None:
            base = self.img[name]
            im = base.resize((max(1, round(base.width * fx)), max(1, round(base.height * fy))),
                             Image.BICUBIC) if (fx, fy) != (1.0, 1.0) else base
            if len(self._sq) > 48:
                self._sq.clear()
            self._sq[key] = im
        return im

    def variant(self, key, make):
        """Small generic cache for per-frame extras (shadow sizes, fading hearts...)."""
        im = self._var.get(key)
        if im is None:
            im = make()
            if len(self._var) > 200:
                self._var.clear()
            self._var[key] = im
        return im

    # ---- extras -----------------------------------------------------------
    def _make_shadow(self):
        s = self.sc
        im = Image.new("RGBA", (int(160 * s), int(40 * s)), (0, 0, 0, 0))
        ImageDraw.Draw(im).ellipse((4, 6, im.width - 5, im.height - 7), fill=(0, 0, 0, 255))
        return im.filter(ImageFilter.GaussianBlur(5 * s))

    def shadow(self, width, alpha):
        s = self.sc
        w = max(8, int(width))
        h = max(3, int(w * 40 / 160))

        def make():
            im = self._shadow.resize((w, h), Image.BILINEAR)
            a = im.getchannel("A").point(lambda v: v * alpha // 100)
            im.putalpha(a)
            return im
        return self.variant(("shadow", w, alpha), make)

    def _make_heart(self):
        im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)

        def heart(cx, cy, r, fill):
            k = r * 0.52
            d.ellipse((cx - r, cy - r * 0.95, cx - r + 2 * k, cy - r * 0.95 + 2 * k), fill=fill)
            d.ellipse((cx + r - 2 * k, cy - r * 0.95, cx + r, cy - r * 0.95 + 2 * k), fill=fill)
            d.polygon([(cx - r + 1, cy - r * 0.5 + k), (cx + r - 1, cy - r * 0.5 + k),
                       (cx, cy + r)], fill=fill)
        heart(32, 30, 26, (255, 255, 255, 255))       # white outline so it reads on anything
        heart(32, 30, 21, (255, 84, 116, 255))
        d.ellipse((19, 19, 27, 27), fill=(255, 214, 222, 255))
        return im

    def heart(self, size, alpha):
        s = max(6, int(size))

        def make():
            im = self._heart.resize((s, s), Image.BICUBIC)
            im.putalpha(im.getchannel("A").point(lambda v: v * alpha // 100))
            return im
        return self.variant(("heart", s, alpha), make)

    def _make_cookie(self):
        s = self.sc
        im = Image.new("RGBA", (int(44 * s), int(44 * s)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((3, 3, im.width - 4, im.height - 4), fill=(226, 172, 92, 255),
                  outline=(120, 72, 36, 255), width=max(1, int(2 * s)))
        r = im.width / 2
        for dx, dy, rr in ((-0.22, -0.18, 0.09), (0.2, -0.22, 0.08), (0.24, 0.16, 0.09),
                           (-0.12, 0.22, 0.08), (0.02, -0.02, 0.07)):
            cx, cy, cr = r + dx * im.width, r + dy * im.height, rr * im.width
            d.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=(96, 58, 30, 255))
        return im

    @property
    def cookie(self):
        return self._cookie

    def _make_zzz(self):
        s = self.sc
        font = load_font(["seguisb.ttf", "segoeuib.ttf", "arialbd.ttf"], max(14, round(26 * s)))
        w, h = int(112 * s), int(96 * s)
        base = Image.new("RGBA", (96 * 2, 96 * 2), (0, 0, 0, 0))
        ImageDraw.Draw(base).text((10, 6), "z", font=font, fill=(74, 58, 190, 255),
                                  stroke_width=max(2, round(3 * s)), stroke_fill=(255, 255, 255, 255))
        base = base.crop(base.getbbox())
        frames = []
        for f in range(20):
            im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            for i in range(3):
                u = (f / 20.0 + i / 3.0) % 1.0
                px = 6 + u * 58
                py = 76 - u * 60
                size = 0.55 + u * 0.75
                glyph = base.resize((max(1, int(base.width * size)), max(1, int(base.height * size))),
                                    Image.BICUBIC)
                glyph.putalpha(glyph.getchannel("A").point(
                    lambda v, u=u: int(v * min(1.0, 5 * u, 3 * (1 - u)))))
                im.alpha_composite(glyph, (int(px * s), int(py * s) - glyph.height // 2))
            frames.append(im)
        return frames

    def zzz_frame(self, now):
        return self.zzz[int(now * 4.5) % len(self.zzz)]
