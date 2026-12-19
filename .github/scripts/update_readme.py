"""Keeps each card in README.md in step with the app's latest release.

Each card has the app name as a heading, then a row of small pills (status,
version, release date), then download buttons, then the description. The
status label is hand-written in the card's "<!-- status: ... -->" comment and
kept; the version, date, pills and buttons come from the latest release. The
pills are drawn into assets/badges as light and dark SVGs. Everything else
stays as written.
"""
import datetime
import html
import json
import os
import re
import urllib.request

OWNER = os.environ["OWNER"]
TOKEN = os.environ["GH_TOKEN"]
# Left as written apart from the status pill: not an app, or looked after elsewhere.
SKIP = {"photographywebsite", "TruongFlix", "TruongRoom"}
RELEASE_TAG = re.compile(r"^(v\d|build-\d)")
# Installer kinds, in the order the buttons are shown.
PLATFORMS = [
    ("macos", "macOS", re.compile(r"\.dmg$", re.I)),
    ("windows", "Windows", re.compile(r"(Setup\.exe|\.msi)$", re.I)),
    ("iphone", "iPhone", re.compile(r"\.ipa$", re.I)),
]
BUTTON_HEIGHT = 32
PILL_HEIGHT = 22

HEADING = re.compile(
    rf'^(\s*)<h3 align="center"><a href="https://github\.com/{re.escape(OWNER)}/([^"/]+)">([^<]+)</a></h3>\s*$')
STATUS = re.compile(r'^\s*<p align="center"><!-- status: ([^>]*?) -->')
DOWNLOADS = re.compile(r'^\s*<p align="center"><!-- downloads -->')

THEMES = {
    "light": dict(bg="#f6f8fa", border="#d0d7de", fg="#1f2328", sub="#59636e",
                  green="#1a7f37", amber="#bf8700", blue="#0969da", gray="#818b98"),
    "dark": dict(bg="#151b23", border="#3d444d", fg="#f0f6fc", sub="#9198a1",
                 green="#3fb950", amber="#d29922", blue="#4493f8", gray="#9198a1"),
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
# Rough glyph widths at 12px, used to size each pill; textLength keeps the text inside it.
NARROW, WIDE = set("ijl.,:;'|!I1 "), set("mwMW%@")


def text_width(text):
    w = 0.0
    for ch in text:
        if ch in NARROW:
            w += 3.4
        elif ch in WIDE:
            w += 10.0
        elif ch.isupper() or ch.isdigit():
            w += 7.4
        else:
            w += 6.5
    return w


def status_color(status):
    s = status.lower()
    if s in ("done", "live"):
        return "green"
    if s == "beta":
        return "blue"
    if "progress" in s or "%" in s:
        return "amber"
    return "gray"


def pills_svg(parts, color, theme):
    c = THEMES[theme]
    x, items = 0.5, []
    for i, text in enumerate(parts):
        tw = text_width(text)
        dot = 14 if i == 0 else 0
        w = 10 + dot + tw + 10
        items.append(f'<rect x="{x:.1f}" y="0.5" width="{w:.1f}" height="{PILL_HEIGHT - 1}" '
                     f'rx="{(PILL_HEIGHT - 1) / 2}" fill="{c["bg"]}" stroke="{c["border"]}"/>')
        if dot:
            items.append(f'<circle cx="{x + 13:.1f}" cy="{PILL_HEIGHT / 2}" r="3.5" fill="{c[color]}"/>')
        fill = c["fg"] if i == 0 else c["sub"]
        weight = 600 if i == 0 else 500
        items.append(f'<text x="{x + 10 + dot:.1f}" y="15" fill="{fill}" font-family="{FONT}" '
                     f'font-size="12" font-weight="{weight}" textLength="{tw:.1f}" '
                     f'lengthAdjust="spacingAndGlyphs">{html.escape(text)}</text>')
        x += w + 6
    width = x - 6 + 0.5
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{PILL_HEIGHT}" '
            f'viewBox="0 0 {width:.1f} {PILL_HEIGHT}" role="img" aria-label="{html.escape(" · ".join(parts))}">\n  '
            + "\n  ".join(items) + "\n</svg>\n")


def latest(repo):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{OWNER}/{repo}/releases?per_page=20",
        headers={"Authorization": f"Bearer {TOKEN}",
                 "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            releases = json.load(r)
    except Exception as e:  # noqa: BLE001 - one app's error must not stop the rest
        print(f"{repo}: no release info ({e})")
        return None
    for rel in releases:
        if not rel["draft"] and not rel["prerelease"] and RELEASE_TAG.match(rel["tag_name"]):
            return rel
    print(f"{repo}: no app release yet")
    return None


def date_label(iso):
    day = datetime.datetime.strptime(iso[:10], "%Y-%m-%d")
    return f"{day:%b} {day.day}, {day.year}"


def picture(src_base, height, alt):
    return (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{src_base}-dark.svg">'
            f'<img src="{src_base}-light.svg" height="{height}" alt="{html.escape(alt)}"></picture>')


def buttons(repo, rel):
    out = []
    for key, label, pattern in PLATFORMS:
        for asset in rel.get("assets", []):
            if pattern.search(asset["name"]):
                url = (f"https://github.com/{OWNER}/{repo}/releases/download/"
                       f"{rel['tag_name']}/{asset['name']}")
                out.append(f'<a href="{url}">'
                           f'{picture(f"./assets/buttons/{key}", BUTTON_HEIGHT, f"Download for {label}")}</a>')
                break
    return " ".join(out)


def write_pills(slug, parts, color):
    os.makedirs("assets/badges", exist_ok=True)
    for theme in THEMES:
        with open(f"assets/badges/{slug}-{theme}.svg", "w", encoding="utf-8") as f:
            f.write(pills_svg(parts, color, theme))


def main():
    with open("README.md", encoding="utf-8") as f:
        lines = f.read().split("\n")

    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        m = HEADING.match(line)
        if not m:
            out.append(line)
            i += 1
            continue
        indent, repo, _name = m.groups()
        out.append(line)
        i += 1
        # The card's own status and button rows follow the heading.
        old_status = old_downloads = None
        while i < len(lines) and (STATUS.match(lines[i]) or DOWNLOADS.match(lines[i])):
            if STATUS.match(lines[i]):
                old_status = lines[i]
            else:
                old_downloads = lines[i]
            i += 1
        status = STATUS.match(old_status).group(1).strip() if old_status else ""
        slug = repo.lower()
        rel = None if repo in SKIP else latest(repo)
        if rel is None and repo not in SKIP:
            # No release info this run: keep the card as it is.
            out += [x for x in (old_status, old_downloads) if x]
            continue
        parts = [status] if status else []
        link = f"https://github.com/{OWNER}/{repo}"
        if rel:
            tag = rel["tag_name"]
            parts += [tag, date_label(rel["published_at"])]
            link = f"https://github.com/{OWNER}/{repo}/releases/tag/{tag}"
            print(f"{repo}: {tag}")
        if parts:
            write_pills(slug, parts, status_color(status))
            out.append(f'{indent}<p align="center"><!-- status: {status} --><a href="{link}">'
                       f'{picture(f"./assets/badges/{slug}", PILL_HEIGHT, " · ".join(parts))}</a></p>')
        row = buttons(repo, rel) if rel else ""
        if row:
            out.append(f'{indent}<p align="center"><!-- downloads -->{row}</p>')

    with open("README.md", "w", encoding="utf-8") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main()
