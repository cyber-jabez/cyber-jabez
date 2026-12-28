import json
import os
import subprocess
import sys
from datetime import datetime


def fetch_calendar(username: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                contributionLevel
                date
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}})
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")

    if token:
        import urllib.request

        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=payload.encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": "contributions-svg-generator",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    else:
        res = subprocess.run(
            ["gh", "api", "graphql", "-F", f"login={username}", "-f", f"query={query}"],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(res.stdout)

    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


LEVEL_COLORS = {
    "NONE": "#161B22",
    "FIRST_QUARTILE": "#7F1D1D",
    "SECOND_QUARTILE": "#991B1B",
    "THIRD_QUARTILE": "#DC2626",
    "FOURTH_QUARTILE": "#FACC15",
}


def render_svg(calendar: dict) -> str:
    weeks = calendar["weeks"]
    total = calendar["totalContributions"]

    cell = 11
    gap = 3
    step = cell + gap
    pad_left = 42
    pad_top = 48
    pad_right = 20
    pad_bottom = 34

    grid_w = len(weeks) * step - gap
    grid_h = 7 * step - gap
    width = pad_left + grid_w + pad_right
    height = pad_top + grid_h + pad_bottom

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="GitHub Contribution Graph">',
        f'  <rect width="{width}" height="{height}" rx="8" fill="#0A0A0A" stroke="#262626" stroke-width="1"/>',
        f'  <text x="{pad_left}" y="26" fill="#FACC15" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="13" font-weight="600">{total} contributions in the last year</text>',
    ]

    # Day labels
    day_labels = {1: "Mon", 3: "Wed", 5: "Fri"}
    for row, label in day_labels.items():
        y = pad_top + row * step + 9
        lines.append(
            f'  <text x="12" y="{y}" fill="#9CA3AF" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="10">{label}</text>'
        )

    # Month labels and cells
    last_month = None
    for w_idx, week in enumerate(weeks):
        x = pad_left + w_idx * step
        days = week["contributionDays"]
        if days:
            dt = datetime.strptime(days[0]["date"], "%Y-%m-%d")
            m = dt.strftime("%b")
            if m != last_month and w_idx < len(weeks) - 1:
                lines.append(
                    f'  <text x="{x}" y="{pad_top - 8}" fill="#9CA3AF" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="10">{m}</text>'
                )
                last_month = m

        for day in days:
            dt = datetime.strptime(day["date"], "%Y-%m-%d")
            # GitHub weeks start on Sunday (weekday: Sun=0..Sat=6)
            row = (dt.weekday() + 1) % 7
            y = pad_top + row * step
            color = LEVEL_COLORS.get(day["contributionLevel"], "#161B22")
            count = day["contributionCount"]
            date_str = day["date"]
            lines.append(
                f'  <rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{color}"><title>{count} contributions on {date_str}</title></rect>'
            )

    # Legend
    legend_y = pad_top + grid_h + 14
    legend_levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    legend_start_x = width - pad_right - (len(legend_levels) * step + 62)
    lines.append(
        f'  <text x="{legend_start_x}" y="{legend_y + 9}" fill="#9CA3AF" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="10">Less</text>'
    )
    for i, lvl in enumerate(legend_levels):
        lx = legend_start_x + 28 + i * step
        lines.append(
            f'  <rect x="{lx}" y="{legend_y}" width="{cell}" height="{cell}" rx="2" fill="{LEVEL_COLORS[lvl]}"/>'
        )
    lines.append(
        f'  <text x="{legend_start_x + 28 + len(legend_levels) * step + 4}" y="{legend_y + 9}" fill="#9CA3AF" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="10">More</text>'
    )

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main() -> None:
    username = sys.argv[1] if len(sys.argv) > 1 else "cyber-jabez"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "assets/contributions-dark.svg"
    json_path = sys.argv[3] if len(sys.argv) > 3 else None
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if json_path:
        with open(json_path, "r", encoding="utf-8-sig") as jf:
            data = json.load(jf)
        calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    else:
        calendar = fetch_calendar(username)
    svg = render_svg(calendar)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Wrote {out_path} ({calendar['totalContributions']} contributions)")


if __name__ == "__main__":
    main()
