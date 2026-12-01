from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
import subprocess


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
        "--pretty=format:%ad|%h|%an|%s",
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
    )

    return result.stdout


def get_commits() -> dict:
    """Group commits by commit date."""

    commits = defaultdict(list)

    git_log = run_git_log()

    for line in git_log.splitlines():
        if not line.strip():
            continue

        parts = line.split("|", 3)

        if len(parts) != 4:
            continue

        (
            commit_date,
            commit_hash,
            author,
            message,
        ) = parts

        commit_date = commit_date.strip()
        commit_hash = commit_hash.strip()
        author = author.strip()
        message = message.strip()

        if message in EXCLUDED_MESSAGES:
            continue

        commits[commit_date].append(
            {
                "hash": commit_hash,
                "author": author,
                "message": message,
            }
        )

    return commits


def format_date(value: date) -> str:
    """Format date using Indonesian month names."""

    month = MONTHS_ID[value.month]

    return f"{value.day} {month} {value.year}"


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

            commit_dates.append(parsed)

        except ValueError:
            continue

    if not commit_dates:
        return today

    latest_commit = max(commit_dates)

    return max(
        today,
        latest_commit,
    )


def escape_markdown_table(value: str) -> str:
    """
    Escape characters that could break
    Markdown table formatting.
    """

    return value.replace(
        "|",
        "\\|",
    ).replace(
        "\n",
        " ",
    )


def generate_calendar(commits: dict) -> str:
    """Generate Markdown commit calendar."""

    end_date = get_end_date(commits)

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
            commit_hash = commit["hash"]

            author = (
                escape_markdown_table(
                    commit["author"]
                )
            )

            message = (
                escape_markdown_table(
                    commit["message"]
                )
            )

            lines.append(
                (
                    f"| `{commit_hash}` "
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