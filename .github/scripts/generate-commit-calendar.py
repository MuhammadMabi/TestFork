from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional
import json
import os
import subprocess
import urllib.error
import urllib.request


PROJECT_START = date(2026, 11, 7)

OUTPUT_FILE = Path(
    "commit-activity/commit-calendar.md"
)

EXCLUDED_MESSAGES = {
    "chore: update commit calendar",
}

MONTHS_ID = {
    1: "Januari",
    2: "Februari",
    3: "Maret",
    4: "April",
    5: "Mei",
    6: "Juni",
    7: "Juli",
    8: "Agustus",
    9: "September",
    10: "Oktober",
    11: "November",
    12: "Desember",
}


def run_git_log() -> str:
    """Read complete Git history from the repository."""

    command = [
        "git",
        "log",
        "--all",
        "--date=short",
        "--pretty=format:%ad|%H|%h|%an|%s",
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
    )

    return result.stdout


def get_github_repository() -> Optional[str]:
    """
    Return owner/repository.

    In GitHub Actions this value comes from GITHUB_REPOSITORY.
    When running locally, try to derive it from origin URL.
    """

    repository = os.getenv(
        "GITHUB_REPOSITORY"
    )

    if repository:
        return repository

    try:
        result = subprocess.run(
            [
                "git",
                "remote",
                "get-url",
                "origin",
            ],
            capture_output=True,
            text=True,
            check=True,
        )

        remote_url = result.stdout.strip()

    except subprocess.CalledProcessError:
        return None

    if remote_url.endswith(".git"):
        remote_url = remote_url[:-4]

    if remote_url.startswith(
        "git@github.com:"
    ):
        return remote_url.split(
            "git@github.com:",
            1,
        )[1]

    if "github.com/" in remote_url:
        return remote_url.split(
            "github.com/",
            1,
        )[1]

    return None


def get_github_username(
    full_hash: str,
    fallback_author: str,
    repository: Optional[str],
    token: Optional[str],
) -> dict:
    """
    Resolve commit author to a GitHub account.

    If the commit is not associated with a GitHub account,
    return the local Git author as fallback.
    """

    fallback = {
        "display": fallback_author,
        "username": None,
        "profile_url": None,
    }

    if not repository:
        return fallback

    api_url = (
        "https://api.github.com/repos/"
        f"{repository}/commits/{full_hash}"
    )

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "TestingQA-Commit-Calendar",
    }

    if token:
        headers["Authorization"] = (
            f"Bearer {token}"
        )

    request = urllib.request.Request(
        api_url,
        headers=headers,
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=15,
        ) as response:
            payload = json.loads(
                response.read().decode(
                    "utf-8"
                )
            )

    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        TimeoutError,
        json.JSONDecodeError,
    ) as error:
        print(
            "Warning: unable to resolve "
            f"{full_hash[:7]} through GitHub API: "
            f"{error}"
        )

        return fallback

    github_author = payload.get(
        "author"
    )

    if not github_author:
        return fallback

    username = github_author.get(
        "login"
    )

    profile_url = github_author.get(
        "html_url"
    )

    if not username:
        return fallback

    return {
        "display": username,
        "username": username,
        "profile_url": profile_url,
    }


def get_commits() -> dict:
    """Group commits by commit date."""

    commits = defaultdict(list)

    git_log = run_git_log()

    repository = (
        get_github_repository()
    )

    token = os.getenv(
        "GITHUB_TOKEN"
    )

    print(
        f"Repository: {repository or 'unknown'}"
    )

    for line in git_log.splitlines():
        if not line.strip():
            continue

        parts = line.split(
            "|",
            4,
        )

        if len(parts) != 5:
            continue

        (
            commit_date,
            full_hash,
            short_hash,
            local_author,
            message,
        ) = parts

        commit_date = commit_date.strip()
        full_hash = full_hash.strip()
        short_hash = short_hash.strip()
        local_author = local_author.strip()
        message = message.strip()

        if message in EXCLUDED_MESSAGES:
            continue

        author = get_github_username(
            full_hash=full_hash,
            fallback_author=local_author,
            repository=repository,
            token=token,
        )

        commits[commit_date].append(
            {
                "full_hash": full_hash,
                "short_hash": short_hash,
                "author": author["display"],
                "github_username": author["username"],
                "profile_url": author["profile_url"],
                "message": message,
            }
        )

    return commits


def format_date(value: date) -> str:
    """Format date using Indonesian month names."""

    month = MONTHS_ID[value.month]

    return (
        f"{value.day} "
        f"{month} "
        f"{value.year}"
    )


def get_end_date(commits: dict) -> date:
    """
    Use today's date, unless Git history contains
    a later valid date.
    """

    today = date.today()

    commit_dates = []

    for commit_date in commits.keys():
        try:
            parsed = datetime.strptime(
                commit_date,
                "%Y-%m-%d",
            ).date()

            commit_dates.append(
                parsed
            )

        except ValueError:
            continue

    if not commit_dates:
        return today

    latest_commit = max(
        commit_dates
    )

    return max(
        today,
        latest_commit,
    )


def escape_markdown_table(
    value: str,
) -> str:
    """Escape Markdown table characters."""

    return (
        value
        .replace("|", "\\|")
        .replace("\n", " ")
    )


def format_author(commit: dict) -> str:
    """
    Return linked GitHub username when available.
    Otherwise return local Git author.
    """

    author = escape_markdown_table(
        commit["author"]
    )

    profile_url = commit.get(
        "profile_url"
    )

    if profile_url:
        return (
            f"[@{author}]({profile_url})"
        )

    return author


def format_commit_link(
    commit: dict,
    repository: Optional[str],
) -> str:
    """Return commit SHA as a GitHub link."""

    short_hash = commit[
        "short_hash"
    ]

    full_hash = commit[
        "full_hash"
    ]

    if repository:
        commit_url = (
            "https://github.com/"
            f"{repository}/commit/{full_hash}"
        )

        return (
            f"[`{short_hash}`]"
            f"({commit_url})"
        )

    return f"`{short_hash}`"


def generate_calendar(
    commits: dict,
) -> str:
    """Generate Markdown commit calendar."""

    end_date = get_end_date(
        commits
    )

    repository = (
        get_github_repository()
    )

    lines = [
        "# Repository Commit Calendar",
        "",
        (
            "Dokumen ini dibuat otomatis berdasarkan histori commit "
            "repository **TestingQA-Kelompok7**."
        ),
        "",
        (
            "> Commit otomatis `chore: update commit calendar` "
            "tidak dihitung sebagai aktivitas project."
        ),
        "",
        "## Daily Commit Activity",
        "",
        "| Tanggal | Jumlah Commit | Status |",
        "|---|---:|:---:|",
    ]

    current = PROJECT_START

    total_commits = 0
    active_days = 0
    total_days = 0

    while current <= end_date:
        date_key = current.isoformat()

        daily_commits = commits.get(
            date_key,
            [],
        )

        commit_count = len(
            daily_commits
        )

        status = (
            "✅"
            if commit_count > 0
            else "❌"
        )

        lines.append(
            (
                f"| {format_date(current)} "
                f"| {commit_count} "
                f"| {status} |"
            )
        )

        total_commits += commit_count
        total_days += 1

        if commit_count > 0:
            active_days += 1

        current += timedelta(
            days=1
        )

    inactive_days = (
        total_days - active_days
    )

    activity_rate = (
        (active_days / total_days) * 100
        if total_days > 0
        else 0
    )

    lines.extend(
        [
            "",
            "## Summary",
            "",
            (
                f"- **Periode:** "
                f"{format_date(PROJECT_START)} - "
                f"{format_date(end_date)}"
            ),
            f"- **Total Hari:** {total_days}",
            (
                f"- **Hari dengan Commit:** "
                f"{active_days}"
            ),
            (
                f"- **Hari tanpa Commit:** "
                f"{inactive_days}"
            ),
            (
                f"- **Commit Activity Rate:** "
                f"{activity_rate:.2f}%"
            ),
            (
                f"- **Total Commit:** "
                f"{total_commits}"
            ),
            "",
            "## Commit Details",
            "",
        ]
    )

    sorted_dates = sorted(
        commits.keys()
    )

    for commit_date in sorted_dates:
        try:
            parsed_date = datetime.strptime(
                commit_date,
                "%Y-%m-%d",
            ).date()

        except ValueError:
            continue

        if parsed_date < PROJECT_START:
            continue

        if parsed_date > end_date:
            continue

        daily_commits = commits.get(
            commit_date,
            [],
        )

        if not daily_commits:
            continue

        lines.append(
            f"### {format_date(parsed_date)}"
        )
        lines.append("")

        lines.append(
            "| Commit | Updated By | Message |"
        )
        lines.append(
            "|---|---|---|"
        )

        for commit in daily_commits:
            commit_link = format_commit_link(
                commit,
                repository,
            )

            author = format_author(
                commit
            )

            message = escape_markdown_table(
                commit["message"]
            )

            lines.append(
                (
                    f"| {commit_link} "
                    f"| {author} "
                    f"| {message} |"
                )
            )

        lines.append("")

    lines.extend(
        [
            "---",
            "",
            (
                "_File ini diperbarui secara otomatis melalui "
                "GitHub Actions berdasarkan histori Git repository._"
            ),
        ]
    )

    return "\n".join(
        lines
    )


def write_calendar(
    content: str,
) -> None:
    """Write generated content to Markdown file."""

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_FILE.write_text(
        content + "\n",
        encoding="utf-8",
    )


def main() -> None:
    commits = get_commits()

    content = generate_calendar(
        commits
    )

    write_calendar(
        content
    )

    print(
        f"Generated: {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()