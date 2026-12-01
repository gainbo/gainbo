"""Turn what we read into the gainbo data format, and check it before it leaves.

The gainbo data format is the same shape the Gainbo connector's set_disclosure
takes (see docs/FORMAT.md). The checks here copy the rules Gainbo applies, so
the creator sees problems before anything is sent. Gainbo still checks again on
its side, and only Gainbo can mark a number as checked against YouTube.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from urllib.parse import urlparse

from . import __version__
from .youtube_export import OTHER, Export

WINDOW_DAYS = 90

# Items the creator can choose to share. Order is the order of the preview.
ITEMS = ["channels", "uploads90d", "audienceCountries", "audienceAges", "dailyViews"]

ITEM_NAMES = {
    "zh": {
        "channels": "频道和粉丝数",
        "uploads90d": "近 90 天的每一条视频（标题、发布日期、播放）",
        "audienceCountries": "观众所在国家（只有比例）",
        "audienceAges": "观众年龄（只有比例）",
        "dailyViews": "每天的播放趋势（品牌订阅后可见）",
    },
    "en": {
        "channels": "Channel and follower count",
        "uploads90d": "Every video from the last 90 days (title, date, views)",
        "audienceCountries": "Audience by country (shares only)",
        "audienceAges": "Audience by age (shares only)",
        "dailyViews": "Daily views trend (visible to subscribing brands)",
    },
}


def as_of(export: Export, today: date | None = None) -> date:
    return export.last_day or today or date.today()


def uploads_in_window(export: Export, today: date | None = None) -> list:
    end = as_of(export, today)
    start = end - timedelta(days=WINDOW_DAYS)
    vids = [v for v in export.videos if v.published and start <= v.published <= end]
    return sorted(vids, key=lambda v: v.published, reverse=True)


def shares(pairs: list[tuple[str, float]], *, from_views: bool, limit: int = 12) -> list[dict]:
    """Whole-number percentages that never add up to more than 100. Small groups fold into Other."""
    if not pairs:
        return []
    if from_views:
        total = sum(v for _, v in pairs) or 1.0
        pairs = [(k, v * 100.0 / total) for k, v in pairs]
    rest = sum(v for k, v in pairs if k == OTHER)
    pairs = sorted([kv for kv in pairs if kv[0] != OTHER], key=lambda kv: kv[1], reverse=True)
    if len(pairs) + (1 if rest else 0) > limit:
        head, tail = pairs[: limit - 1], pairs[limit - 1 :]
        pairs, rest = head, rest + sum(v for _, v in tail)
    if rest:
        pairs.append((OTHER, rest))
    out = [{"label": k[:40], "pct": int(v)} for k, v in pairs if int(v) > 0]  # floor keeps the sum <= 100
    return out


def build(
    export: Export,
    *,
    niche: str,
    channel_url: str,
    followers: int,
    sponsored_ids: set[str] | None = None,
    share: set[str] | None = None,
    template: str = "three_tier",
    today: date | None = None,
) -> dict:
    """Build the disclosure. `share` lists the items the creator ticked; None means all."""
    share = set(ITEMS) if share is None else share
    sponsored_ids = sponsored_ids or set()
    d: dict = {"template": template, "niche": niche.strip(), "channels": []}
    if "channels" in share:
        d["channels"] = [{"platform": "youtube", "url": channel_url.strip(), "followers": int(followers)}]
    if "uploads90d" in share:
        d["uploads90d"] = [
            {
                "title": v.title[:200],
                "url": v.url,
                "publishedAt": v.published.isoformat(),
                "views": v.views,
                "sponsored": v.video_id in sponsored_ids,
            }
            for v in uploads_in_window(export, today)[:200]
        ]
    if "audienceCountries" in share and export.countries:
        d["audienceCountries"] = shares(export.countries, from_views=True)
    if "audienceAges" in share and export.ages:
        d["audienceAges"] = shares(export.ages, from_views=False)
    if "dailyViews" in share and export.daily_views:
        points = [{"date": k.isoformat(), "value": int(round(v))} for k, v in export.daily_views[-400:]]
        d["sections"] = [
            {
                "kind": "content_performance",
                "title": OUR_SECTION_TITLE,
                "asOf": as_of(export, today).isoformat(),
                "note": "From the creator's YouTube Studio export, prepared with the open-source gainbo tool.",
                "blocks": [{"type": "timeseries", "unit": "views", "points": points}],
            }
        ]
    # Gainbo ignores fields it does not know; this one tells it which tool prepared the data.
    d["preparedWith"] = {"tool": "gainbo", "version": __version__, "source": "youtube_studio_export"}
    return d


OUR_SECTION_TITLE = "YouTube views per day"


def _is_youtube(url: str) -> bool:
    host = (urlparse(str(url)).hostname or "").removeprefix("www.").removeprefix("m.")
    return host in ("youtube.com", "youtu.be")


def merge(existing: dict, new: dict) -> dict:
    """Gainbo replaces the whole disclosure on every save, so keep what the creator
    already has there (other platforms, sponsors, rates, their own sections) and
    swap in only the YouTube parts this tool prepared."""
    out = dict(existing or {})
    out.setdefault("template", new.get("template", "three_tier"))
    if not str(out.get("niche", "")).strip():
        out["niche"] = new.get("niche", "")
    if new.get("channels"):
        others = [c for c in out.get("channels") or [] if not _is_youtube(c.get("url", ""))]
        out["channels"] = new["channels"] + others
    if "uploads90d" in new:
        others = [u for u in out.get("uploads90d") or [] if not _is_youtube(u.get("url", ""))]
        out["uploads90d"] = (new["uploads90d"] + others)[:200]
    for f in ("audienceCountries", "audienceAges"):
        if new.get(f):
            out[f] = new[f]
    ours = [s for s in new.get("sections") or []]
    if ours:
        kept = [s for s in out.get("sections") or [] if s.get("title") != OUR_SECTION_TITLE]
        out["sections"] = ours + kept
    out["preparedWith"] = new.get("preparedWith")
    return out


# ---- checks: the same rules Gainbo applies (src/domain/disclosure.ts) ----

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?:\+\d{1,3}[\s.-]?)?\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b")
PLATFORM = re.compile(r"^[a-z0-9][a-z0-9 ._-]{0,29}$")
SHORTENERS = {"bit.ly", "t.co", "tinyurl.com", "goo.gl", "ow.ly", "is.gd", "buff.ly", "rebrand.ly", "cutt.ly", "shorturl.at", "lnkd.in", "rb.gy", "t.ly"}


def _https(u: str) -> bool:
    try:
        p = urlparse(str(u))
    except ValueError:
        return False
    return p.scheme == "https" and bool(p.netloc)


def _date(s: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(s)):
        return False
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False


def _count(v, top=2_000_000_000) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= top


def check(d: dict) -> list[dict]:
    """Return every problem as {field, reason}. An empty list means Gainbo should accept it."""
    issues: list[dict] = []
    add = lambda f, r: issues.append({"field": f, "reason": r})  # noqa: E731
    if len(json.dumps(d, ensure_ascii=False)) > 400_000:
        add("disclosure", "The disclosure is larger than 400 KB")
    niche = str(d.get("niche", "")).strip()
    if not niche:
        add("niche", "This field is required")
    elif len(niche) > 80:
        add("niche", "Keep this to 80 characters")
    chans = d.get("channels") or []
    if not chans:
        add("channels", "At least one channel is required")
    for i, c in enumerate(chans[:30]):
        if not PLATFORM.match(str(c.get("platform", "")).lower().strip()):
            add(f"channels[{i}].platform", "Use a short platform name")
        if not _https(c.get("url", "")):
            add(f"channels[{i}].url", "Use a full https link")
        if not _count(c.get("followers")):
            add(f"channels[{i}].followers", "Use a whole number from 0 up")
    ups = d.get("uploads90d") or []
    if len(ups) > 200:
        add("uploads90d", "This list is too long")
    for i, u in enumerate(ups[:200]):
        if not str(u.get("title", "")).strip():
            add(f"uploads90d[{i}].title", "This field is required")
        if not _https(u.get("url", "")):
            add(f"uploads90d[{i}].url", "Use a full https link")
        if not _date(u.get("publishedAt", "")):
            add(f"uploads90d[{i}].publishedAt", "Use a date as YYYY-MM-DD")
        if not _count(u.get("views")):
            add(f"uploads90d[{i}].views", "Use a whole number from 0 up")
    for f in ("audienceCountries", "audienceAges"):
        items = d.get(f) or []
        if len(items) > 12:
            add(f, "This list is too long")
        if sum(x.get("pct", 0) for x in items) > 100:
            add(f, "Percentages add up to more than 100")
    for si, s in enumerate(d.get("sections") or []):
        for bi, b in enumerate(s.get("blocks") or []):
            if b.get("type") == "timeseries" and len(b.get("points") or []) > 400:
                add(f"sections[{si}].blocks[{bi}].points", "This list is too long")
        note = str(s.get("note", ""))
        if len(note) > 200:
            add(f"sections[{si}].note", "Keep this to 200 characters")
        if EMAIL.search(note):
            add(f"sections[{si}].note", "Email addresses are not allowed")
        elif PHONE.search(note):
            add(f"sections[{si}].note", "Phone numbers are not allowed")
    for i, u in enumerate(ups):
        host = urlparse(str(u.get("url", ""))).hostname or ""
        if host.removeprefix("www.") in SHORTENERS:
            add(f"uploads90d[{i}].url", "Link shorteners are not allowed")
    return issues
