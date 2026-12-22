"""Refresh the profile's all-time WakaTime language breakdown."""

import json
import os
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

URL = "https://wakatime.com/api/v1/users/current/stats/all_time"
START = "<!--START_SECTION:waka-->"
END = "<!--END_SECTION:waka-->"


def fetch_stats():
    token = os.environ.get("WAKATIME_OAUTH_TOKEN", "").strip()
    if not token:
        raise SystemExit("::error::Set WAKATIME_OAUTH_TOKEN in repository Actions secrets.")
    request = Request(url=URL, headers={"Authorization": f"Bearer {token}"})
    try:
        with urlopen(url=request, timeout=45) as response:
            if response.status != 200:
                raise SystemExit(f"::error::WakaTime HTTP {response.status}: statistics not ready.")
            return json.load(fp=response)["data"]
    except HTTPError as error:
        hint = " Check the OAuth token and read_stats.languages scope." if error.code in (401, 403) else ""
        raise SystemExit(f"::error::WakaTime HTTP {error.code}.{hint}") from None


def render(stats):
    if not stats or not stats.get("languages") or stats.get("is_up_to_date") is False:
        raise SystemExit("::error::WakaTime statistics incomplete. Keeping the existing README.")
    start, end = [datetime.fromisoformat(stats[key][:10]).strftime("%d %B %Y")
                  for key in ("start", "end")]
    rows = []
    width = max(len(item["name"]) for item in stats["languages"])
    for item in stats["languages"]:
        name = item["name"]
        if name in {"YAML", "JSON", "TOML"}:
            continue
        percent = float(item["percent"])
        bar = (">" * round(percent / 4)).ljust(25, "-")
        rows.append(f"{name:<{width}}   {item['text']:<22}{bar}   {percent:05.2f} %")
        if name == "Other" or len(rows) == 10:
            break
    if not rows:
        raise SystemExit("::error::No language statistics to publish.")
    return "\n".join(["```rust", f"From: {start} - To: {end}", "",
                      f"Total Time: {stats['human_readable_total']}", "", *rows, "```"])


def update(path):
    original = path.read_text(encoding="utf-8")
    if original.count(START) != 1 or original.count(END) != 1 or original.index(END) < original.index(START):
        raise SystemExit("::error::Expected one ordered pair of waka markers.")
    before, after = original.split(START)[0], original.split(END)[1]
    block = render(stats=fetch_stats())
    path.write_text(data=f"{before}{START}\n\n{block}\n\n{END}{after}", encoding="utf-8")


if __name__ == "__main__":
    update(path=Path("README.md"))
