# Axo — a desktop pet for Windows 11

Axo is a small axolotl that lives on your taskbar, on top of every window.
It never asks for attention: it does not appear in the taskbar or Alt+Tab, never takes
the focus, and clicks on the empty space around it go straight to the window behind.

## Run

```
dist\Axo.exe
```

That is the whole install: one file, no dependencies, works offline.

From source instead: `pythonw Axo.pyw` (Python 3.10+, `pip install pillow numpy`).

## What it does

- **Walks along the taskbar**, stops, looks around, blinks, and occasionally has a thought.
- **Grab it and throw it.** It tumbles, bounces off the screen edges and the taskbar,
  gets dizzy after a hard landing — and if you throw it at a window, it lands on that
  window's top edge and walks along it. Move the window and it rides along; close the
  window and it falls back to the taskbar.
- **Falls asleep after a minute** without keyboard or mouse input (Zzz included). It is a
  deep sleeper: moving the mouse does not wake it, but picking it up or the tray menu does.
- **Reacts to what you copy**: a link, a number, code, long text, a password, an image,
  files — each with its own pose and a line of commentary (never the text itself).
- **Click it** (a short click, not a drag) to pet it.
- **Tray menu**: *Feed* (a cookie drops from the sky), *Put to sleep / Wake up*, *Exit*.
  On Windows 11 new tray icons start in the hidden overflow menu (the `^` chevron);
  drag the icon onto the taskbar to keep it visible.
- Speaks English or Russian, following the Windows display language (`--lang en|ru` to force).

## Command line

| Option | Meaning |
|---|---|
| `--log FILE` | Append a troubleshooting log (state changes, reactions, errors). |
| `--lang en` / `--lang ru` | Force the language. |
| `--idle-secs N` | Change the "fall asleep after N seconds" delay (default 60). |
| `--no-perch` | Do not land on other windows when thrown. |

If the pet ever crashes, the traceback is written to `%LOCALAPPDATA%\Axo\crash.log`.

## How it works

Pure Python with `ctypes` (Win32), Pillow and numpy — no GUI toolkit.

- **Pet window**: a top-most `WS_EX_LAYERED` popup drawn with `UpdateLayeredWindow`
  (per-pixel alpha), styled `WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE` so it gets no taskbar
  button and can never be activated. `WS_EX_TRANSPARENT` is switched on whenever the
  cursor is not over one of the pet's own pixels, which is what makes the rest of its
  rectangle click-through.
- **Physics**: velocity from the last 0.2 s of the drag, gravity, bounces with damping,
  and "perches" found by walking the z-order for a window whose top edge the pet crossed.
- **Clipboard**: `AddClipboardFormatListener`, read through `WM_CLIPBOARDUPDATE`.
  `axo/clipboard.py` classifies the text; `axo/lines.py` holds what Axo says about it.
- **Privacy**: copied text is classified locally and never stored. The bubble only ever
  shows a link's domain, a number, or a word count. A password-like string is recognised
  and gets a line that does not repeat it.
- **Rendering**: sprites are pre-scaled per monitor DPI; speech bubbles use Segoe UI;
  hearts, the cookie, the Zzz and the shadow are drawn in code.

## Project layout

```
Axo.pyw              launcher
axo/                 the app (app, pet, world, tray, sprites, bubble, clipboard, lines, win)
axo/res/             sprites (15 poses) + axo.ico
tools/gen_sprites.py draw the poses through kie.ai (GPT Image 2.5 Flare)
tools/slice_sprites.py crop, clean alpha, build the icon
tools/test_classifier.py   unit tests for the clipboard classifier
tools/verify.py      behavioural test harness (drives the real app, saves screenshots to verify/)
tools/build.py       PyInstaller -> dist/Axo.exe
tools/check_key_leak.py     proves the API key is only in .env
assets/              generated sheets and the generation log (assets/gen_log.json)
```

## Rebuilding the art

```
python tools\gen_sprites.py ref        # character reference (text-to-image)
python tools\gen_sprites.py poses      # every other pose (image-to-image from the reference)
python tools\slice_sprites.py          # runtime sprites + icon
```

The key is read from `.env` (`KIE_API_KEY=...`) by the generator only. The app itself
never talks to the network.

## Testing

```
python tools\test_classifier.py        # unit tests
python tools\verify.py                 # 60+ behaviour checks against the running app
python tools\verify.py --real-idle     # also waits the real 60 s for the sleep timer
```

`verify.py` moves the mouse and opens a test window, so run it on a free desktop.
