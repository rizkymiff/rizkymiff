#!/usr/bin/env python3
"""Syncs latest public repositories into README.md."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

USERNAME = os.environ.get("GITHUB_USERNAME", "rizkymiff")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = os.environ.get("README_PATH", "README.md")
MAX_REPOS = 6
MAX_PRS = 6

WIB = timezone(timedelta(hours=7))


def github_get(path: str) -> list | dict:
    url = f"https://api.github.com{path}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-readme-sync",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def clean_md(text: str | None, max_len: int = 85) -> str:
    if not text:
        return ""
    cleaned = " ".join(text.split())
    if len(cleaned) > max_len:
        return cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def build_repos_list() -> str:
    repos = github_get(f"/users/{USERNAME}/repos?sort=pushed&direction=desc&per_page=30")
    filtered = [
        r for r in repos
        if not r.get("fork") and not r.get("private") and r.get("name", "").lower() != USERNAME.lower()
    ][:MAX_REPOS]

    if not filtered:
        return "- _Nothing surfaced from the fog yet._"

    lines: list[str] = []
    for r in filtered:
        name = r["name"]
        full_name = r["full_name"]
        url = r["html_url"]
        lang = r.get("language")
        desc = clean_md(r.get("description"))

        badge = f"[![stars](https://img.shields.io/github/stars/{full_name}?style=flat&color=0D1117)]({url})"
        detail_parts: list[str] = []
        if lang:
            detail_parts.append(f"`{lang}`")
        if desc:
            detail_parts.append(desc)

        suffix = f" — {' · '.join(detail_parts)}" if detail_parts else ""
        lines.append(f"- **[{name}]({url})** {badge}{suffix}")

    return "\n".join(lines)


def build_upstream_prs_list() -> str:
    query = urllib.parse.quote(
        f"is:public is:pr is:merged author:{USERNAME} -user:{USERNAME} merged:>=2026-01-01"
    )
    data = github_get(f"/search/issues?q={query}&sort=updated&order=desc&per_page={MAX_PRS}")
    items = data.get("items", []) if isinstance(data, dict) else []

    if not items:
        return "- _No merged upstream pull requests yet._"

    lines: list[str] = []
    for item in items:
        repo = item["repository_url"].removeprefix("https://api.github.com/repos/")
        repo_url = f"https://github.com/{repo}"
        number = item["number"]
        pr_url = item["html_url"]
        title = clean_md(item.get("title"), max_len=95)
        lines.append(f"- **[{repo}]({repo_url})** — {title} ([#{number}]({pr_url}))")

    return "\n".join(lines)


def replace_section(content: str, marker: str, replacement: str) -> str:
    pattern = re.compile(
        rf"(<!-- {marker}:START -->)(.*?)(<!-- {marker}:END -->)",
        re.DOTALL,
    )
    return pattern.sub(rf"\1\n{replacement}\n\3", content)


def main() -> None:
    with open(README_PATH, "r", encoding="utf-8") as f:
        original = f.read()

    repos_md = build_repos_list()
    prs_md = build_upstream_prs_list()
    updated = replace_section(original, "AUTO-REPOS", repos_md)
    updated = replace_section(updated, "AUTO-PRS", prs_md)

    if updated == original:
        print("No repository changes detected; skipping update.")
        return

    today_wib = datetime.now(WIB).strftime("%Y-%m-%d")
    updated = replace_section(
        updated,
        "AUTO-UPDATED",
        f"Praise The Fool · Last synced {today_wib}",
    )

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(updated)
    print("README.md updated successfully.")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as exc:
        raise SystemExit(f"GitHub API request failed: {exc}") from exc
