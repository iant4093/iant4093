"""Keeps each app's release line in README.md in step with its latest release.

For every app block it rewrites two things and leaves the rest as written:
- the status line: the hand-written label, then the version link and the
  release date ("Updated Dec 19, 2026");
- a "Download for" line under the description, with a link per platform the
  release ships an installer for.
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
# Installer kinds, in the order the links are shown.
PLATFORMS = [
    ("macOS", re.compile(r"\.dmg$", re.I)),
    ("Windows", re.compile(r"(Setup\.exe|\.msi)$", re.I)),
    ("iPhone (IPA)", re.compile(r"\.ipa$", re.I)),
]

REPO_LINK = re.compile(rf'^\s*<a href="https://github\.com/{re.escape(OWNER)}/([^"/]+)">\s*$')
STATUS = re.compile(
    r'^(\s*· <strong>[^<]*</strong>)'
    r'(?: · <a href="[^"]*/releases/[^"]*">[^<]*</a>)?'
    r'(?: · Updated [A-Z][a-z]{2} \d{1,2}, \d{4})?\s*$')
DESCRIPTION = re.compile(r'^(\s*)<br>')
DOWNLOADS = re.compile(r'^\s*<br>Download for ')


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


def download_links(repo, rel):
    links = []
    for label, pattern in PLATFORMS:
        for asset in rel.get("assets", []):
            if pattern.search(asset["name"]):
                url = (f"https://github.com/{OWNER}/{repo}/releases/download/"
                       f"{rel['tag_name']}/{asset['name']}")
                links.append(f'<a href="{url}">{label}</a>')
                break
    return links


def main():
    with open("README.md", encoding="utf-8") as f:
        lines = f.read().split("\n")

    out = []
    repo = None
    pending = None  # download line waiting for the description to pass
    i = 0
    while i < len(lines):
        line = lines[i]
        m = REPO_LINK.match(line)
        if m:
            repo = m.group(1)
            out.append(line)
            i += 1
            continue
        m = STATUS.match(line)
        if m and repo:
            rel = None if repo in SKIP else latest(repo)
            if rel:
                tag = rel["tag_name"]
                line = (f'{m.group(1)} · <a href="https://github.com/{OWNER}/{repo}'
                        f'/releases/tag/{tag}">{tag}</a>'
                        f' · Updated {date_label(rel["published_at"])}')
                links = download_links(repo, rel)
                pending = f"<br>Download for {' · '.join(links)}" if links else ""
                print(f"{repo}: {tag}, {len(links)} download link(s)")
            else:
                pending = None
            repo = None
            out.append(line)
            i += 1
            continue
        if pending is not None and DESCRIPTION.match(line) and not DOWNLOADS.match(line):
            indent = DESCRIPTION.match(line).group(1)
            out.append(line)
            i += 1
            # Drop the old download line, if any, and write the current one.
            if i < len(lines) and DOWNLOADS.match(lines[i]):
                i += 1
            if pending:
                out.append(indent + pending)
            pending = None
            continue
        out.append(line)
        i += 1

    with open("README.md", "w", encoding="utf-8") as f:
        f.write("\n".join(out))


if __name__ == "__main__":
    main()
