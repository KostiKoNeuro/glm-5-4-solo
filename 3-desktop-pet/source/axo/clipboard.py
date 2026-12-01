"""Clipboard: Win32 reading + classification of what was copied.

read_clipboard(hwnd) -> (category, sub, info) or None.  Categories:
  link | number | code | long | short | image | files
Nothing from the clipboard is echoed back by the pet except short, safe bits (domain, number).
"""
import ctypes
import math
import re
import time

from . import win

MAX_CHARS = 20000

URL_RE = re.compile(r"^(?:https?://|www\.)[^\s<>\"']+$", re.I)
NUMBER_RE = re.compile(
    r"^[+\-−–]?\s?(?:[€$₽£¥]\s?)?\d+(?:[ \u00a0\u202f.,]\d+)*\s?"
    r"(?:[%‰₽$€£¥]|руб\.?|коп\.?|usd|eur|rub)?$", re.I)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
IP_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
DATE_RE = re.compile(
    r"^\d{1,4}[.\-/]\d{1,2}[.\-/]\d{1,4}(?:[ ,T]\d{1,2}:\d{2})?$|"
    r"^\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}$", re.I)
MONEY_RE = re.compile(
    r"^(?:[€$₽£¥]\s?\d|\d[\d\s.,]*\s?(?:₽|руб\.?|коп\.?|USD|EUR|RUB)$)", re.I)
PHONE_RE = re.compile(r"^[+]?[(\d][\d\s()\-\u2013]{7,}\d$")
EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\u2190-\u21FF\u2B00-\u2BFF]")
SHELL_RE = re.compile(
    r"^(?:sudo\s+|npm |npx |pnpm |yarn |pip\d? |git |cd |ls\b|curl |wget |python\d? |node |"
    r"docker |cargo |brew |apt|winget |choco |echo |mkdir |rm |cat |dir |cls\b|ipconfig|ping |"
    r"chmod |bash |sh |powershell )")
PATH_RE = re.compile(r"^(?:[A-Za-z]:[\\/]|\\\\|~/|/home/|/Users/|/var/|/etc/|/tmp/)")
CODE_TOKENS = ("=>", "!=", ">=", "<=", "&&", "||", "++", "--", "::", "();", ");", "{}", " = ",
               "== ", "$(", "#!/", "/>", "function ", "return ", "#define", "class ", "let ",
               "const ", " != ", " && ", " || ", "-> ", "};")
YAML_LINE = re.compile(r"^\s*[\w\-\.]+:\s*(\S.*)?$", re.M)
STRONG = ("print(", "printf(", "console.log", "console.error", "System.out", "println!", "def ",
          "function ", "import ", "return ", "#include", "#define", "SELECT ", "select ",
          "INSERT INTO", "insert into", "public static", "private void", "pub fn", "fn main",
          "package main", "<!DOCTYPE", "pub struct", "export default", "elif ", "else if (",
          "elseif (", "for (", "while (", "catch (", "except ", "async ", "await ")
AI_KEYS = ("gpt", "llm", "нейросет", "промпт", "prompt ", "you are an ai", "chatgpt", "claude",
           "assistant.")
CODE_EXT = ("py", "js", "ts", "tsx", "jsx", "java", "c", "cpp", "h", "hpp", "cs", "go", "rs", "rb",
            "php", "swift", "kt", "sh", "bat", "ps1", "json", "xml", "html", "css", "sql", "yaml",
            "yml", "toml", "ipynb", "lua", "r", "m", "scala", "pl")
COMPILED_EXT = ("c", "cpp", "h", "hpp", "rs", "go", "java", "cs", "kt", "swift", "zig")
IMAGE_EXT = ("png", "jpg", "jpeg", "gif", "bmp", "webp", "svg", "ico", "heic", "avif", "tiff")
SPECIAL_NUMBERS = {42, 69, 420, 1337, 666, 404, 0, 1, 7, 13, 100, 1000000, 360, 911, 112, 12,
                   777, 50, 23}

DOMAIN_KINDS = (
    (("youtube.", "youtu.be"), "youtube"),
    (("github.", "gitlab."), "github"),
    (("stackoverflow.", "stackexchange.", "ru.stackoverflow."), "stackoverflow"),
    (("reddit.", "pikabu.", "dtf."), "reddit"),
    (("wikipedia.", "wikiquote.", "wiktionary."), "wikipedia"),
    (("twitter.", "x.com"), "x"),
    (("chatgpt.", "openai.", "claude.", "anthropic.", "gemini.", "deepseek.", "grok.", "meta.ai",
      "huggingface.", "perplexity.", "poe.", "midjourney.", "gigachat."), "ai"),
    (("google.", "duckduckgo.", "bing.com", "search.", "yandex."), "google"),
    (("amazon.", "aliexpress.", "ozon.", "wildberries.", "ebay.", "etsy.", "mvideo.", "dns-shop."),
     "shop"),
    (("netflix.", "kinopoisk.", "filmix.", "iv."), "netflix"),
    (("tiktok.", "likee."), "tiktok"),
    (("discord.",), "discord"),
    (("spotify.", "music.", "soundcloud.", "apple.com/music"), "music"),
    (("twitch.", "kick.",), "twitch"),
    (("steampowered.", "epicgames.", "gog.", "xbox.", "playstation."), "steam"),
    (("linkedin.", "hh.", "superjob."), "linkedin"),
    (("archive.", "wayback.", "library."), "archive"),
    (("translate.",), "translate"),
    (("drive.google.", "dropbox.", "onedrive.", "sharepoint.", "disk.yandex.", "mega.nz",
      "wetransfer."), "cloud"),
    (("figma.", "notion.", "miro.", "canva.", "dribbble.", "behance."), "design"),
    (("bbc.", "cnn.", "nytimes.", "theguardian.", "ria.ru", "tass.", "lenta.ru", "vedomosti.",
      "news.", "meduza.", "tvrain."), "news"),
    (("wikihow.",), "wikihow"),
    (("bit.ly", "t.co", "tinyurl.", "goo.gl", "clck.ru", "vk.cc", "is.gd", "ow.ly", "cutt.ly"),
     "shorturl"),
)


def _ext(p):
    base = re.split(r"[\\/]", p)[-1]
    return base.rsplit(".", 1)[-1].lower() if "." in base else ""


def classify_link(t):
    m = re.match(r"^(?:[a-z][a-z0-9+.\-]*://)?(?:[^@/]+@)?([^/:?#]+)", t, re.I)
    host = (m.group(1) if m else t).lower()
    host = host[4:] if host.startswith("www.") else host
    kind = ""
    for keys, k in DOMAIN_KINDS:
        if any(key in host for key in keys):
            kind = k
            break
    return "link", kind, {"domain": host}


def _parse_number(raw):
    s = (raw.strip().replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
         .replace("−", "-").replace("–", "-"))
    s = re.sub(r"[%‰₽$€£¥]|руб\.?|коп\.?|usd|eur|rub", "", s, flags=re.I)
    neg = s.startswith("-")
    s = s.lstrip("+-")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.partition(",")
        s = head + "." + tail if 1 <= len(tail) <= 2 and len(head) <= 4 else s.replace(",", "")
    if not re.fullmatch(r"\d+(?:\.\d+)?", s):
        return None
    return (-1 if neg else 1) * float(s)


def classify_number(t):
    raw = t.strip()
    value = _parse_number(raw)
    if value is None:
        return "number", "", {"number": raw}
    n = abs(value)
    is_int = float(n).is_integer()
    sub = ""
    if is_int and int(n) in SPECIAL_NUMBERS:
        sub = str(int(n))
    elif abs(n - math.pi) < 1e-4 and n != 3:
        sub = "pi"
    elif abs(n - math.e) < 1e-4 and n not in (2, 3):
        sub = "e"
    elif PHONE_RE.match(raw) and len(re.sub(r"\D", "", raw)) >= 10:
        sub = "phone"
    elif value < 0:
        sub = "negative"
    elif is_int and 1500 <= int(n) <= 2100:
        sub = "year"
    elif n >= 1e9:
        sub = "huge"
    elif n >= 100000 and is_int:
        sub = "big"
    elif not is_int and len(re.sub(r"^.*[.,]", "", raw)) >= 5:
        sub = "decimals"
    elif raw.endswith("%") or raw.endswith("‰"):
        sub = "percent"
    elif MONEY_RE.search(raw):
        sub = "money"
    return "number", sub, {"number": raw}


def _looks_yaml(text):
    if any(c in text for c in "=;{<") or text.count(":") < 2:
        return False
    keys = YAML_LINE.findall(text)
    if len(keys) < 2:
        return False
    nested = re.search(r"(?m)^\s*[\w\-]+:\s*$|^\s{2,}-\s|^\s{2,}[\w\-]+:\s", text)
    values = re.search(r"(?m)^\s*[\w\-]+:\s*(true|false|null|~|-?\d+(\.\d+)?|[\"']).*$", text)
    return bool(nested or values)


def _code_sub_late(text, lines, low):
    if re.search(r"\btodo\b|\bfixme\b", low):
        return "todo"
    if re.search(r"console\.log|print\(|println|System\.out|console\.error", text):
        return "debug"
    if re.search(r"hello,? world|привет,? мир", low):
        return "hello"
    if re.match(r"^git\s+", low):
        return "git"
    if SHELL_RE.match(low):
        return "shell"
    if len(lines) > 60:
        return "many"
    if len(lines) == 1:
        return "oneliner"
    return ""


def classify_code(text, lines):
    low = text.lower()
    s = text.strip()
    info = {"n_lines": len(lines)}
    # --- shapes that only occur in code ---------------------------------------
    if "<<<<<<<" in text or ">>>>>>> " in text:
        return "code", "conflict", info
    if any(k in low for k in AI_KEYS):
        return "code", "ai", info
    if re.search(r"\btodo\b|\bfixme\b", low) and (
            re.search(r"(?m)^\s*(#|//)", text) or len(lines) >= 2):
        return "code", "todo", info
    if re.fullmatch(r"\s*/[^/\n]+/[gimsuy]*\s*", text) or (
            text.count("\\") >= 3 and re.search(r"[\\][dswWDb]", text)
            and not re.search(r"[A-Za-z]{4,}\\", text)):
        return "code", "regex", info
    if s[:1] in "{[" and s[-1:] in "}]":
        if '":' in text:
            return "code", "json", info
        if ":" in text and _looks_yaml(s[1:-1]):
            return "code", "yaml", info
    if "<!doctype html" in low or re.search(r"</[a-z][^>]*>", text, re.I):
        return "code", "html", info
    if "<" not in text and re.search(r"[^;\n{}]+\{[^{}]*:[^{}]*;?[^{}]*\}", text):
        return "code", "css", info
    if _looks_yaml(text):
        return "code", "yaml", info
    if re.search(r"\bselect\b.+\bfrom\b|\binsert\s+into\b|\bupdate\s+\w+\s+set\b|"
                 r"\bdelete\s+from\b|\bcreate\s+table\b", low, re.S):
        return "code", "sql", info
    if re.search(r"(?m)^\s*(def\s+\w+\s*\(|class\s+\w+.*:|import\s+[\w.]+|from\s+[\w.]+\s+import\b|"
                 r"elif\s+.+:|@\w+)", text):
        return "code", "python", info
    if re.search(r"\bfunction\s+\w*\s*\(|=>|\bconst\s+\w+\s*=|\blet\s+\w+\s*=|\bimport\s+\{", text):
        return "code", ("ts" if re.search(r":\s*(string|number|boolean|void)\b|interface\s+\w+", text)
                        else "js"), info
    if re.search(r"\bfn\s+\w+|\bpub\s+fn|struct\s+\w+|#include|int\s+main\s*\(|public\s+static\s+void|"
                 r"package\s+main|func\s+\w+\s*\(", text):
        return "code", "compiled", info
    if re.match(r"^git\s+", low):
        return "code", "git", info
    if len(lines) <= 3 and s.startswith(("//", "/*")):
        return "code", "oneliner", info
    shell_lines = sum(1 for l in lines if SHELL_RE.match(l.lower()))
    if shell_lines and (shell_lines >= 2 or len(lines) <= 4):
        return "code", "shell", info
    # --- scoring for everything else --------------------------------------------
    score = min(sum(text.count(tok) for tok in CODE_TOKENS), 4) * 2
    punct = sum(text.count(c) for c in ";{}()[]<>")
    score += 2 if punct >= 3 else 0
    score += 2 if punct >= 8 else 0
    if sum(1 for l in lines if l.rstrip().endswith((";", "{", "}"))) >= 2:
        score += 4
    if len(lines) >= 2 and any(l.startswith(("    ", "\t")) for l in lines):
        score += 3
    if len(lines) == 1 and text.rstrip().endswith(";"):
        score += 1
    if "=>" in text or "->" in text:
        score += 1
    if any(tok in text for tok in STRONG):
        score += 5
    if score < 5:
        return None
    if len(lines) <= 3 and lines[0].lstrip().startswith("//"):
        return "code", "oneliner", info
    return "code", _code_sub_late(text, lines, low), info


def classify_long(text, lines):
    low = text.lower()
    letters = [c for c in text if c.isalpha()]
    if len(letters) > 20 and sum(c.isupper() for c in letters) / len(letters) > 0.9:
        sub = "caps"
    elif any(k in low for k in ("terms of service", "privacy policy", "hereby",
                                "terms and conditions", "пользовательское соглашение",
                                "политика конфиденциальности", "настоящим ")):
        sub = "legal"
    elif re.search(r"^\s*(dear|hi|hello|hey|уважаем|здравствуйте|привет)\b", text, re.I) and any(
            k in low for k in ("regards", "best,", "sincerely", "respectfully", "с уважением",
                               "с наилучшими")):
        sub = "email"
    elif text.count("!") >= 8:
        sub = "excl"
    elif len(EMOJI_RE.findall(text)) >= 8:
        sub = "emoji"
    elif len(lines) > 40:
        sub = "screenplay"
    else:
        sub = ""
    return "long", sub, {"n_chars": len(text), "n_words": len(text.split()), "n_lines": len(lines)}


def classify_short(t):
    low = t.lower()
    letters = [c for c in t if c.isalpha()]
    if IP_RE.match(t):
        return "short", "ip", {}
    if PATH_RE.match(t):
        return "short", "path", {}
    if EMAIL_RE.match(t):
        return "short", "email", {}
    if DATE_RE.match(t):
        return "short", "date", {}
    if MONEY_RE.search(t):
        return "short", "money", {"text": t}
    if not re.search(r"[A-Za-zА-Яа-я\d]", t) and 1 <= len(t) <= 12:
        return "short", "emoji", {}
    if len(letters) >= 3 and all(c.isupper() for c in letters) and len(t.split()) > 1:
        return "short", "caps", {}
    if low in ("hi", "hello", "hey", "привет", "здравствуйте", "хай", "ку") or (
            low.startswith(("hello ", "hi ", "привет,", "привет ")) and len(t.split()) <= 2):
        return "short", "hello", {}
    if len(t) <= 3:
        return "short", "tiny", {}
    if (8 <= len(t) <= 32 and not re.search(r"\s|@|[\\/]", t) and re.search(r"[A-Za-zА-Яа-я]", t)
            and re.search(r"[\d\W]", t)):
        return "short", "password", {}
    if re.fullmatch(r"\S+", t) and letters:
        return "short", "word", {}
    return "short", "", {}


def classify(text):
    """Classify clipboard text -> (category, sub, info) or None."""
    if not text or not text.strip():
        return None
    t = text.strip("\r\n").strip()
    lines = text.splitlines()
    if len(t) <= 2048 and not re.search(r"\s", t) and URL_RE.match(t):
        return classify_link(t)
    if len(t) <= 32:
        if IP_RE.match(t):
            return "short", "ip", {}
        if DATE_RE.match(t):
            return "short", "date", {}
        if NUMBER_RE.match(t) and re.search(r"\d", t):
            return classify_number(t)
    if lines[0].lstrip().startswith("#!/"):
        return "code", "shell", {"n_lines": len(lines)}
    if len(lines) == 1 and PATH_RE.match(t) and _ext(t) in CODE_EXT:
        return "code", "compiled" if _ext(t) in COMPILED_EXT else "oneliner", {}
    code = classify_code(text, lines)
    if code:
        return code
    if len(text) > 500 or len(lines) > 12:
        return classify_long(text, lines)
    return classify_short(t)


def classify_files(paths):
    n = len(paths)
    if n > 1:
        return "files", "many", {"n": n}
    ext = _ext(paths[0]) if paths else ""
    if ext in IMAGE_EXT:
        return "files", "image", {}
    if ext in CODE_EXT:
        return "files", "code", {}
    return "files", "", {}


def read_clipboard(hwnd):
    """(category, sub, info) for the current clipboard content, or None. Never raises."""
    for _ in range(6):
        if win.OpenClipboard(hwnd):
            break
        time.sleep(0.02)
    else:
        return None
    try:
        if win.IsClipboardFormatAvailable(win.CF_UNICODETEXT):
            text = _read_text()
            if text is not None:
                return classify(text)
        png = win.RegisterClipboardFormatW("PNG")
        if (win.IsClipboardFormatAvailable(png) or win.IsClipboardFormatAvailable(win.CF_DIB)
                or win.IsClipboardFormatAvailable(win.CF_DIBV5)):
            return "image", "", {}
        if win.IsClipboardFormatAvailable(win.CF_HDROP):
            return classify_files(_read_files())
        return None
    except Exception:
        return None
    finally:
        win.CloseClipboard()


def _read_text():
    h = win.GetClipboardData(win.CF_UNICODETEXT)
    if not h:
        return None
    size = win.GlobalSize(h)
    p = win.GlobalLock(h)
    if not p:
        return None
    try:
        raw = ctypes.string_at(p, min(size, MAX_CHARS * 2 + 2))
    finally:
        win.GlobalUnlock(h)
    return raw.decode("utf-16-le", "replace").split("\x00", 1)[0]


def _read_files():
    h = win.GetClipboardData(win.CF_HDROP)
    if not h:
        return []
    n = win.DragQueryFileW(h, 0xFFFFFFFF, None, 0)
    out = []
    buf = ctypes.create_unicode_buffer(1024)
    for i in range(min(n, 50)):
        if win.DragQueryFileW(h, i, buf, 1024):
            out.append(buf.value)
    return out
