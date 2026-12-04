"""Build the claude.ai Artifact version of Klaudijus from index.html: the viewer wraps the page in its own
doctype/html/head/body, so those tags (and the charset/viewport metas it supplies) are removed."""
import os, re, io
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html"), encoding="utf-8").read()
s = src
s = re.sub(r"^\s*<!doctype html>\s*", "", s, flags=re.I)
s = re.sub(r"<html[^>]*>\s*", "", s, count=1, flags=re.I)
s = re.sub(r"<head>\s*", "", s, count=1, flags=re.I)
s = re.sub(r'<meta charset="utf-8">\s*', "", s, count=1, flags=re.I)
s = re.sub(r'<meta name="viewport"[^>]*>\s*', "", s, count=1, flags=re.I)
s = re.sub(r"</head>\s*", "", s, count=1, flags=re.I)
s, n = re.subn(r'<body data-state="idle">', '<script>document.body.setAttribute("data-state", "idle"); document.documentElement.lang = "lt";</script>', s, count=1)
assert n == 1
s = re.sub(r"\s*</body>\s*</html>\s*$", "\n", s, flags=re.I)
assert s.lstrip().startswith("<title>"), s[:80]
open("klaudijus.html", "w", encoding="utf-8", newline="\n").write(s)
print("built", len(s), "chars")
