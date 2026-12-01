"""Slice the generated poses into runtime sprites and build the tray icon.

  python tools/slice_sprites.py

assets/raw/*.png  ->  axo/res/<pose>.png  (cropped, alpha cleaned, max 512 px) + axo/res/manifest.json
                  ->  axo/res/axo.ico   (head badge, 16..256 px)

SCALE_FIX lets a single pose be resized if the model drew it at a slightly different scale
(checked by eye on the contact sheet; 1.0 = leave as generated).
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "assets", "raw")
RES = os.path.join(ROOT, "axo", "res")

POSES = ["idle", "blink", "walk1", "walk2", "eat", "sleep", "eat2", "happy", "grab", "dizzy",
         "link", "number", "code", "long", "hungry"]
SIDE = {"idle", "blink", "walk1", "walk2", "eat", "sleep"}
SCALE_FIX = {}          # pose -> multiplier, only if needed
MAX_DIM = 512
ALPHA_FLOOR = 10        # below this alpha a pixel is noise from the generator


def clean(im):
    """Crop to the alpha bounding box and remove faint alpha noise, keeping soft edges."""
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    a = arr[..., 3]
    a = np.clip((a - ALPHA_FLOOR) * 255.0 / (255.0 - ALPHA_FLOOR), 0, 255)
    arr[..., 3] = a
    im = Image.fromarray(arr.astype(np.uint8), "RGBA")
    bbox = im.getbbox()
    if not bbox:
        raise SystemExit("empty sprite")
    pad = 2
    l, t, r, b = bbox
    im = im.crop((max(0, l - pad), max(0, t - pad), min(im.width, r + pad), min(im.height, b + pad)))
    return im


def components(alpha):
    """Count disconnected blobs on a 1/8 mask (information only, nothing is removed)."""
    small = alpha[::8, ::8] > 32
    h, w = small.shape
    seen = np.zeros_like(small)
    sizes = []
    for y in range(h):
        for x in range(w):
            if small[y, x] and not seen[y, x]:
                stack, n = [(y, x)], 0
                seen[y, x] = True
                while stack:
                    cy, cx = stack.pop()
                    n += 1
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < h and 0 <= nx < w and small[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            stack.append((ny, nx))
                sizes.append(n)
    return sorted(sizes, reverse=True)


def _bmp_frame(im):
    """One ICO directory entry in classic 32-bit BMP format (XOR image + AND mask)."""
    import struct
    w, h = im.size
    arr = np.asarray(im.convert("RGBA"))
    bgra = np.dstack([arr[..., 2], arr[..., 1], arr[..., 0], arr[..., 3]])[::-1].tobytes()
    row_bytes = (w + 31) // 32 * 4
    packed = np.packbits((arr[..., 3] == 0)[::-1].astype(np.uint8), axis=1, bitorder="big")
    pad = np.zeros((h, row_bytes - packed.shape[1]), np.uint8)
    mask = np.hstack([packed, pad]).tobytes()
    header = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, 40 + len(bgra) + len(mask), 0, 0, 0, 0)
    return header + bgra + mask


def write_ico(path, frames, png_from=999):
    """frames: [(size, RGBA image)]. Classic BMP frames; PNG only for sizes >= png_from."""
    import io
    import struct
    blobs = []
    for size, im in frames:
        if size >= png_from:
            buf = io.BytesIO()
            im.convert("RGBA").save(buf, "PNG")
            blobs.append(buf.getvalue())
        else:
            blobs.append(_bmp_frame(im))
    offset = 6 + 16 * len(frames)
    out = [struct.pack("<HHH", 0, 1, len(frames))]
    for (size, _), blob in zip(frames, blobs):
        out.append(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(blob), offset))
        offset += len(blob)
    with open(path, "wb") as f:
        f.write(b"".join(out))
        f.write(b"".join(blobs))


def _fit(im, size):
    k = size / max(im.size)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return canvas


def build_icon():
    """Tray / exe icon: the front-facing face of the 'grab' pose on a badge; the badge is dropped
    for the tiniest sizes (16-24 px) where it would only eat space."""
    grab = Image.open(os.path.join(RES, "grab.png")).convert("RGBA")
    head = clean(grab.crop((60, 0, 455, 300)))
    badge = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    d = ImageDraw.Draw(badge)
    d.rounded_rectangle((40, 40, 984, 984), radius=230, fill=(255, 240, 244, 255),
                        outline=(140, 40, 70, 255), width=34)
    k = min(900 / head.width, 900 / head.height)
    big_head = head.resize((int(head.width * k), int(head.height * k)), Image.LANCZOS)
    badge.alpha_composite(big_head, ((1024 - big_head.width) // 2, (1024 - big_head.height) // 2))
    small = [16, 20, 24, 32]
    large = [40, 48, 64, 128, 256]
    # the tray icon: classic bitmap frames (the notification area does not draw PNG-in-ICO icons)
    write_ico(os.path.join(RES, "axo.ico"),
              [(s, _fit(head, s)) for s in (16, 20, 24)] + [(s, badge.resize((s, s), Image.LANCZOS)) for s in (32, 48, 64)])
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    write_ico(os.path.join(ROOT, "build", "axo_large.ico"),
              [(s, _fit(head, s)) for s in (16, 20, 24)] +
              [(s, badge.resize((s, s), Image.LANCZOS)) for s in (32, 40, 48, 64, 128, 256)],
              png_from=256)
    # preview strip to eyeball the sizes (read back from the written file)
    strip = Image.new("RGB", (420, 300), (32, 32, 36))
    strip.paste(badge.convert("RGB").resize((256, 256), Image.LANCZOS), (8, 8))
    strip.paste((239, 243, 253), (276, 8, 412, 292))
    y = 14
    for s in (16, 20, 24, 32, 48):
        frame = Image.open(os.path.join(ROOT, "build", "axo_large.ico"))
        frame.size, frame.load = (s, s), frame.load
        frame = frame.copy().convert("RGBA")
        strip.paste(frame.convert("RGB"), (282, y), frame)
        y += s + 10
    strip.save(os.path.join(ROOT, "assets", "_icon_preview.png"))


def main():
    os.makedirs(RES, exist_ok=True)
    manifest = {"poses": {}, "side": sorted(SIDE)}
    for name in POSES:
        src = os.path.join(RAW, "ref.png" if name == "idle" else f"{name}.png")
        im = clean(Image.open(src))
        comps = components(np.asarray(im)[..., 3])
        k = min(1.0, MAX_DIM / max(im.size)) * SCALE_FIX.get(name, 1.0)
        if k != 1.0:
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        im.save(os.path.join(RES, f"{name}.png"), optimize=True)
        manifest["poses"][name] = {"w": im.width, "h": im.height, "blobs": comps[:6]}
        print(f"{name:8s} {im.width}x{im.height}  blobs(cells)={comps[:6]}")
    with open(os.path.join(RES, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    build_icon()
    print("icon ok")


if __name__ == "__main__":
    main()
