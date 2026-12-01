"""Unit tests for the clipboard classifier and the lines tables (no Win32 needed).

  python tools/test_classifier.py
"""
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from axo import lines as L                                   # noqa: E402
from axo.clipboard import classify, classify_files          # noqa: E402

CASES = [
    # (text, category, sub or None = don't care)
    ("https://www.youtube.com/watch?v=abc", "link", "youtube"),
    ("https://youtu.be/abc", "link", "youtube"),
    ("https://github.com/openai/codex", "link", "github"),
    ("www.reddit.com/r/axolotl", "link", "reddit"),
    ("https://stackoverflow.com/q/1", "link", "stackoverflow"),
    ("https://chatgpt.com/c/abc", "link", "ai"),
    ("https://bit.ly/3xYz", "link", "shorturl"),
    ("https://example.com/some/path?q=1", "link", ""),
    ("42", "number", "42"),
    ("3.14159", "number", "pi"),
    ("-1500", "number", "negative"),
    ("1 000 000", "number", "1000000"),
    ("1000000", "number", "1000000"),
    ("1,234.56", "number", ""),
    ("200000", "number", "big"),
    ("3.14159265358979", "number", "pi"),
    ("12.5%", "number", "percent"),
    ("150 руб", "number", "money"),
    ("8 800 555 35 35", "number", "phone"),
    ("1999", "number", "year"),
    ("1337", "number", "1337"),
    ("420", "number", "420"),
    ("404", "number", "404"),
    ("0.123456789", "number", "decimals"),
    ("def foo(x):\n    return x + 1", "code", "python"),
    ("console.log('hi');", "code", "debug"),
    ("x = 1; y = 2; z = x + y;", "code", None),
    ("print('hello')", "code", "debug"),
    ("SELECT * FROM users;", "code", "sql"),
    ("/^(a|b)+$/", "code", "regex"),
    ("#!/bin/bash\necho hi", "code", "shell"),
    ('{"a": 1, "b": [2, 3]}', "code", "json"),
    ("npm install -g foo", "code", "shell"),
    ("# TODO: fix this later\ndef foo():\n    pass", "code", "todo"),
    ("import numpy as np\nimport pandas as pd", "code", "python"),
    ("<!DOCTYPE html><html></html>", "code", "html"),
    ("body { color: red; }", "code", "css"),
    ("name: axo\nversion: 1\nitems:\n  - a", "code", "yaml"),
    ("git status", "code", "git"),
    ("public static void main(String[] args) {", "code", "compiled"),
    ("<<<<<<< HEAD\nx = 1\n=======\nx = 2\n>>>>>>> b", "code", "conflict"),
    ("You are an AI assistant. Prompt: do it", "code", "ai"),
    ("Hello, world! print('x')", "code", None),
    ("// one line of code;", "code", "oneliner"),
    ("x = 1\ny = 2\nz = 3\na = 4\nb = 5\nc = 6\nd = 7\ne = 8\nf = 9\ng = 10", "code", None),
    ("Lorem ipsum dolor sit amet, consectetur adipiscing elit. " * 12, "long", ""),
    ("WE ARE SHOUTING ABOUT THIS TEXT FOR A LONG TIME " * 12, "long", "caps"),
    ("Dear Sir, \n\nplease find the terms and conditions attached. " * 6 + "\nBest regards", "long", "legal"),
    ("Wow!!! Amazing!!! Incredible!!! Fantastic!!! Unbelievable!!! Really! " * 8, "long", "excl"),
    ("line\n" * 50, "long", "screenplay"),
    ("Tr0ub4dor&3", "short", "password"),
    ("192.168.1.1", "short", "ip"),
    ("C:\\Users\\me\\file.txt", "short", "path"),
    ("someone@example.com", "short", "email"),
    ("12.03.2024", "short", "date"),
    ("hello", "short", "hello"),
    ("Привет", "short", "hello"),
    ("HI", "short", "hello"),
    ("HELLO THERE", "short", "caps"),
    ("$150", "number", "money"),
    ("ok", "short", "tiny"),
    ("Banana", "short", "word"),
    ("Hello there, friend", "short", ""),
    ("С днём рождения!", "short", ""),
    ("🙂👍", "short", "emoji"),
]


def run():
    bad = 0
    for text, cat, sub in CASES:
        res = classify(text)
        got = (res[0], res[1]) if res else None
        ok = res is not None and res[0] == cat and (sub is None or res[1] == sub)
        if not ok:
            bad += 1
        print(("ok   " if ok else "FAIL ") + f"{text[:44]!r:50} -> {got}   (want {cat}/{sub})")
    # lines: every (lang, category, sub) the classifier can emit must have a line
    subs = {c[1] for c in CASES if c[1]} | {""}
    for lang in ("en", "ru"):
        table = L.LINES[lang]
        for group in ("link", "number", "code", "long", "short", "files"):
            for sub in subs:
                if sub in ("youtube", "github", "reddit", "stackoverflow", "ai", "shorturl",
                           "42", "pi", "negative", "1000000", "big", "percent", "money", "phone",
                           "year", "1337", "420", "404", "decimals", "python", "debug", "sql",
                           "regex", "shell", "json", "todo", "html", "css", "yaml", "git",
                           "compiled", "conflict", "oneliner", "caps", "legal", "excl",
                           "screenplay", "password", "ip", "path", "email", "date", "hello",
                           "tiny", "word", "many"):
                    assert sub in table[group], f"{lang}: no lines for {group}/{sub}"
        for group, val in table.items():
            if isinstance(val, list):
                for line in val:
                    assert isinstance(line, str) and line, (lang, group)
        for _ in range(2000):   # formatting never raises
            for group in ("link", "number", "code", "long", "short", "files"):
                L.pick(lang, group, random.choice(list(subs)),
                       {"number": 5, "n": 3, "n_lines": 9, "n_chars": 900, "n_words": 150,
                        "text": "x", "domain": "d"})
    for paths, want in ((["C:\\a.png"], ("files", "image")), (["a.py"], ("files", "code")),
                        (["a.txt"], ("files", "")), (["a.txt", "b.txt"], ("files", "many"))):
        got = classify_files(paths)[:2]
        ok = got == want
        bad += 0 if ok else 1
        print(("ok   " if ok else "FAIL ") + f"{paths} -> {got}")
    print("FAILURES:", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(run())
