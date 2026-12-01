"""Speech / thought bubbles rendered with Pillow (Segoe UI)."""
import math

from PIL import Image, ImageDraw, ImageFilter

from .sprites import load_font


class Bubbles:
    def __init__(self, sc):
        self.sc = sc
        self.font = load_font(["seguisb.ttf", "segoeui.ttf", "arial.ttf"], max(11, round(14 * sc)))
        self.cache = {}

    def _wrap(self, text, max_w):
        draw_lines = []
        for para in text.split("\n"):
            words = para.split(" ")
            line = ""
            for wd in words:
                trial = (line + " " + wd).strip() if line else wd
                if line and self.font.getlength(trial) > max_w:
                    draw_lines.append(line)
                    line = wd
                else:
                    line = trial
            draw_lines.append(line)
        return draw_lines

    def render(self, text, tail="down", frac=0.5, style="speech"):
        frac = min(0.85, max(0.15, frac))
        key = (text, tail, round(frac * 12), style)
        im = self.cache.get(key)
        if im is not None:
            return im
        s = self.sc
        pad = round(10 * s)
        max_w = round(230 * s)
        lh = round(self.font.size * 1.32)
        lines = self._wrap(text, max_w)
        tw = int(math.ceil(max(self.font.getlength(l) for l in lines)))
        bw = tw + pad * 2
        bh = lh * len(lines) + pad * 2
        tail_h = round(12 * s)
        tail_w = round(15 * s)
        margin = round(8 * s)        # room for the drop shadow
        W = bw + margin * 2
        H = bh + tail_h + margin * 2
        top = margin if tail == "down" else margin + tail_h
        tip_x = margin + bw * frac

        shape = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(shape)
        if style == "thought":
            # cloud: body + three little circles instead of a tail
            d.rounded_rectangle((margin, top, margin + bw - 1, top + bh - 1),
                                radius=min(bh // 2, round(18 * s)), fill=255)
            for i, (ox, oy, r) in enumerate(((0, 0.75, 0.32), (-0.45, 1.15, 0.2))):
                cx = tip_x + ox * tail_w
                cy = top + bh + oy * tail_h if tail == "down" else top - oy * tail_h
                d.ellipse((cx - r * tail_h, cy - r * tail_h, cx + r * tail_h, cy + r * tail_h),
                          fill=255)
        else:
            d.rounded_rectangle((margin, top, margin + bw - 1, top + bh - 1), radius=round(13 * s),
                                fill=255)
            if tail == "down":
                tip = (tip_x, top + bh + tail_h - 1)
                d.polygon([(tip_x - tail_w / 2, top + bh - 4), (tip_x + tail_w / 2, top + bh - 4),
                           tip], fill=255)
            else:
                tip = (tip_x, top - tail_h + 1)
                d.polygon([(tip_x - tail_w / 2, top + 4), (tip_x + tail_w / 2, top + 4), tip],
                          fill=255)
        # outline: dilate the shape by a couple of px, paint it dark, then the white fill on top
        outline = shape.filter(ImageFilter.MaxFilter(5))
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        shadow.paste((0, 0, 0, 70), (0, round(2 * s)), shape)
        im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(2.5 * s)))
        im.paste((70, 30, 55, 255), (0, 0), outline)
        im.paste((255, 255, 255, 246), (0, 0), shape)
        d = ImageDraw.Draw(im)
        y = top + pad
        for line in lines:
            d.text((margin + pad, y), line, font=self.font, fill=(38, 30, 46, 255))
            y += lh
        if len(self.cache) > 40:
            self.cache.clear()
        self.cache[key] = im
        return im

    @property
    def tail_height(self):
        return round(12 * self.sc)

    @property
    def margin(self):
        return round(8 * self.sc)
