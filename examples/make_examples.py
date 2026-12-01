"""Rebuild the made-up example files in this folder.

Every number, title and video id here is invented, for a channel that does not
exist. Run from the repository root: python3 examples/make_examples.py
"""

import csv
import io
import random
import zipfile
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
END = date(2026, 11, 28)
DAYS = 90
TITLES = [
    "My 4 kg base weight, item by item",
    "Rain gear that actually works",
    "Three days on the Lost Coast",
    "Cheap vs expensive tents, tested in a storm",
    "How I plan water on a desert trail",
    "Cooking without a stove for a week",
    "Beginner mistakes I still make",
    "Night hike to a frozen lake",
    "Five things I stopped carrying",
    "Sleeping warm below freezing",
    "A day on the trail, no talking",
    "Fixing a broken trekking pole in the field",
    "What I eat on a 20 km day",
    "Answering your gear questions",
]


def fmt_date(d: date) -> str:
    return f"{d:%b} {d.day}, {d.year}"


def main() -> None:
    rnd = random.Random(7)
    start = END - timedelta(days=DAYS - 1)
    videos = []
    for i, title in enumerate(TITLES):
        published = END - timedelta(days=2 + i * 6 + rnd.randint(0, 3))
        vid = f"exmpl{i:06d}"  # made-up 11-character id
        videos.append({"id": vid, "title": title, "published": published, "duration": rnd.randint(420, 1500)})

    chart = []
    totals = []
    per_video = {v["id"]: 0 for v in videos}
    for n in range(DAYS):
        day = start + timedelta(days=n)
        day_total = 60 + n  # a slow rise over the period
        for v in videos:
            age = (day - v["published"]).days
            if age < 0:
                continue
            boost = 3.2 if v["title"] in TITLES[2::4] else 1.0
            views = int(max(0, (420 / (1 + age * 0.35)) * boost * rnd.uniform(0.8, 1.2)))
            per_video[v["id"]] += views
            day_total += views
            chart.append([day.isoformat(), v["id"], v["title"], fmt_date(v["published"]), v["duration"], views])
        totals.append([day.isoformat(), day_total])

    table = io.StringIO()
    w = csv.writer(table)
    w.writerow(["Content", "Video title", "Video publish time", "Duration", "Views", "Watch time (hours)", "Subscribers", "Average view duration", "Impressions", "Impressions click-through rate (%)"])
    grand = sum(t for _, t in totals)
    w.writerow(["Total", "", "", "", f"{grand:,}", round(grand * 0.07, 1), 380, "0:05:02", grand * 14, 5.4])
    for v in sorted(videos, key=lambda v: -per_video[v["id"]]):
        views = per_video[v["id"]]
        w.writerow([v["id"], v["title"], fmt_date(v["published"]), v["duration"], f"{views:,}", round(views * 0.08, 1), views // 300, "0:05:10", views * 12, 5.2])

    chart_io = io.StringIO()
    w = csv.writer(chart_io)
    w.writerow(["Date", "Content", "Video title", "Video publish time", "Duration", "Views"])
    w.writerows(chart)

    totals_io = io.StringIO()
    w = csv.writer(totals_io)
    w.writerow(["Date", "Views"])
    w.writerows(totals)

    with zipfile.ZipFile(HERE / "youtube-studio-export.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for name, buf in (("Table data.csv", table), ("Chart data.csv", chart_io), ("Totals.csv", totals_io)):
            info = zipfile.ZipInfo(name, date_time=(2026, 11, 28, 12, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, "﻿" + buf.getvalue())

    geo = [("US", 41), ("GB", 14), ("CA", 11), ("AU", 9), ("DE", 7), ("NZ", 5), ("FR", 4), ("OTHER", 9)]
    with open(HERE / "geography.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Geography", "Views", "Watch time (hours)"])
        w.writerow(["Total", grand, round(grand * 0.07, 1)])
        for code, pct in geo:
            if code != "OTHER":
                w.writerow([code, grand * pct // 100, round(grand * pct / 100 * 0.07, 1)])

    ages = [("age13-17", 3.1), ("age18-24", 19.6), ("age25-34", 38.2), ("age35-44", 22.5), ("age45-54", 10.4), ("age55-64", 4.6), ("age65-", 1.6)]
    with open(HERE / "age.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Viewer age", "Views (%)", "Average view duration"])
        w.writerow(["Total", 100, "0:05:02"])
        w.writerows([[a, p, "0:05:00"] for a, p in ages])


if __name__ == "__main__":
    main()
