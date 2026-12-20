#!/usr/bin/env python3
"""Check relative links and anchors in all Markdown files of the repository.

Usage: python3 tools/docs/check_links.py [repo_root]

Rules:
- External links (http, https, mailto) are ignored.
- Relative links must point to an existing file or directory.
- Anchors (#...) must match a heading slug (GitHub style) or an explicit
  <a id="..."> / <a name="..."> in the target Markdown file.
- Links inside fenced code blocks and inline code are ignored.
Exits with status 1 if any problem is found.
"""
import os
import re
import sys
import unicodedata

LINK_RE = re.compile(r"(?<!!)\[(?:[^\[\]]|\[[^\]]*\])*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
ANCHOR_RE = re.compile(r"<a\s+(?:id|name)=\"([^\"]+)\"", re.IGNORECASE)
FENCE_RE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")


def slugify(text: str) -> str:
    """Approximate GitHub's heading anchor generation."""
    text = re.sub(r"<[^>]+>", "", text)                 # strip HTML tags
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links -> text
    text = text.replace("`", "")
    text = text.strip().lower()
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch in (" ", "-", "_") or cat[0] in ("L", "N") or cat == "Mn":
            out.append(ch)
    return "".join(out).replace(" ", "-")


def collect_anchors(path: str, cache: dict) -> set:
    if path in cache:
        return cache[path]
    anchors, counts, in_fence = set(), {}, False
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if FENCE_RE.match(line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for a in ANCHOR_RE.findall(line):
                anchors.add(a)
            m = HEADING_RE.match(line)
            if m:
                base = slugify(m.group(2))
                n = counts.get(base, 0)
                anchors.add(base if n == 0 else f"{base}-{n}")
                counts[base] = n + 1
    cache[path] = anchors
    return anchors


def iter_markdown(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "vendor")]
        for name in filenames:
            if name.endswith(".md"):
                yield os.path.join(dirpath, name)


def main() -> int:
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
    cache, problems, checked = {}, [], 0
    for md in sorted(iter_markdown(root)):
        in_fence = False
        with open(md, encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                if FENCE_RE.match(line):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                clean = INLINE_CODE_RE.sub("", line)
                targets = LINK_RE.findall(clean) + IMG_RE.findall(clean)
                for target in targets:
                    if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.IGNORECASE):
                        continue  # external (http, https, mailto, ...)
                    checked += 1
                    path_part, _, anchor = target.partition("#")
                    dest = md if not path_part else os.path.normpath(
                        os.path.join(os.path.dirname(md), path_part))
                    rel = os.path.relpath(md, root)
                    if not os.path.exists(dest):
                        problems.append(f"{rel}:{lineno}: missing target '{target}'")
                        continue
                    if anchor and dest.endswith(".md") and os.path.isfile(dest):
                        if anchor not in collect_anchors(dest, cache):
                            problems.append(f"{rel}:{lineno}: missing anchor '#{anchor}' in '{target}'")
    for p in problems:
        print(p)
    print(f"checked {checked} relative links, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
