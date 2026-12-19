"""Keeps each app card in README.md in step with the app's latest release.

A card's name line reads "<status> · <version> · <date>" in small print; the
status label is hand-written and kept, the version and date come from the
release. Right under it, a centered row of download buttons links to the
release's macOS, Windows and iPhone installers, so the buttons line up across a
row however long each description is. Everything else stays as written.
"""
import datetime
import json
import os
import re
import urllib.request

OWNER = os.environ["OWNER"]
TOKEN = os.environ["GH_TOKEN"]
# Left as written: not an app, or looked after elsewhere.
SKIP = {"photographywebsite", "TruongFlix", "TruongRoom"}
RELEASE_TAG = re.compile(r"^(v\d|build-\d)")
# Installer kinds, in the order the buttons are shown.
PLATFORMS = [
    ("macos", "macOS", re.compile(r"\.dmg$", re.I)),
    ("windows", "Windows", re.compile(r"(Setup\.exe|\.msi)$", re.I)),
    ("iphone", "iPhone", re.compile(r"\.ipa$", re.I)),
]

NAME_LINE = re.compile(
    rf'^(\s*)<p align="center"><a href="https://github\.com/{re.escape(OWNER)}/([^"/]+)">'
    r'<strong>([^<]+)</strong></a><br><sub>([^<·]*?)(?: · <a [^>]*>[^<]*</a> · [A-Z][a-z]{2} \d{1,2}, \d{4})?</sub></p>\s*$')
DOWNLOADS = re.compile(r'^\s*<p align="center"><!-- downloads -->')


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


def buttons(repo, rel):
    out = []
    for key, label, pattern in PLATFORMS:
        for asset in rel.get("assets", []):
            if pattern.search(asset["name"]):
                url = (f"https://github.com/{OWNER}/{repo}/releases/download/"
                       f"{rel['tag_name']}/{asset['name']}")
                out.append(
                    f'<a href="{url}"><picture>'
                    f'<source media="(prefers-color-scheme: dark)" srcset="./assets/buttons/{key}-dark.svg">'
                    f'<img src="./assets/buttons/{key}-light.svg" height="40" alt="Download for {label}">'
                    f'</picture></a>')
                break
    return " ".join(out)


def main():
    with open("README.md", encoding="utf-8") as f:
        lines = f.read().split("\n")

    out = []
    rewritten = False  # this card's button row was just rewritten under its name
    for line in lines:
        if "</td>" in line:
            rewritten = False
        if DOWNLOADS.match(line):
            if not rewritten:
                out.append(line)  # no release info this run: keep the buttons as they are
            continue
        m = NAME_LINE.match(line)
        if not m:
            out.append(line)
            continue
        rewritten = False
        indent, repo, name, status = m.groups()
        status = status.strip()
        rel = None if repo in SKIP else latest(repo)
        if not rel:
            out.append(line)
            continue
        tag = rel["tag_name"]
        out.append(f'{indent}<p align="center"><a href="https://github.com/{OWNER}/{repo}">'
                   f'<strong>{name}</strong></a><br><sub>{status} · '
                   f'<a href="https://github.com/{OWNER}/{repo}/releases/tag/{tag}">{tag}</a>'
                   f' · {date_label(rel["published_at"])}</sub></p>')
        row = buttons(repo, rel)
        if row:
            out.append(f'{indent}<p align="center"><!-- downloads -->{row}</p>')
        rewritten = True
        print(f"{repo}: {tag}")

    with open("README.md", "w", encoding="utf-8") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main()
