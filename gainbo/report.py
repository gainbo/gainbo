"""Plain-language summaries for the creator, and the preview shown before publishing."""

from __future__ import annotations

from statistics import median

from .disclosure import ITEM_NAMES, ITEMS, as_of, uploads_in_window
from .youtube_export import OTHER, Export


def _n(x: float) -> str:
    return f"{int(round(x)):,}"


def summary(export: Export, lang: str = "zh", top: int = 5) -> str:
    zh = lang == "zh"
    lines: list[str] = []
    end = as_of(export)
    recent = uploads_in_window(export)
    lines.append(f"# {'你的 YouTube 数据' if zh else 'Your YouTube numbers'}")
    span = f"{export.first_day} – {export.last_day}" if export.first_day else str(end)
    lines.append(("数据范围：" if zh else "Period: ") + span)
    if export.total_views is not None:
        lines.append(("这段时间总播放：" if zh else "Total views in this period: ") + _n(export.total_views))

    if export.videos:
        best = sorted(export.videos, key=lambda v: v.views, reverse=True)[:top]
        lines.append("")
        lines.append(f"## {'播放最多的视频' if zh else 'Most watched videos'}")
        for i, v in enumerate(best, 1):
            when = v.published.isoformat() if v.published else "?"
            lines.append(f"{i}. {v.title} · {_n(v.views)} {'次' if zh else 'views'} · {when}")
    if recent:
        views = [v.views for v in recent]
        mid = median(views)
        lines.append("")
        lines.append(f"## {'近 90 天新发的视频' if zh else 'Videos published in the last 90 days'}")
        lines.append(
            (f"共 {len(recent)} 条，一般一条 {_n(mid)} 次播放（中位数）。" if zh else f"{len(recent)} videos; a typical one got {_n(mid)} views (median).")
        )
        above = [v for v in recent if v.views >= 2 * mid and mid > 0]
        if above:
            names = "、".join(v.title for v in above[:3]) if zh else "; ".join(v.title for v in above[:3])
            lines.append(("比平常高一倍以上：" if zh else "At least twice the usual: ") + names)

    if len(export.daily_views) >= 14:
        half = len(export.daily_views) // 2
        a = sum(v for _, v in export.daily_views[:half]) / half
        b = sum(v for _, v in export.daily_views[half:]) / (len(export.daily_views) - half)
        change = (b - a) * 100 / a if a else 0
        lines.append("")
        lines.append(f"## {'趋势' if zh else 'Trend'}")
        if zh:
            word = "涨了" if change >= 0 else "跌了"
            lines.append(f"后半段每天平均播放 {_n(b)}，比前半段（{_n(a)}）{word} {abs(change):.0f}%。")
        else:
            word = "up" if change >= 0 else "down"
            lines.append(f"Second half averaged {_n(b)} views a day, {word} {abs(change):.0f}% on the first half ({_n(a)}).")

    if export.countries:
        total = sum(v for _, v in export.countries) or 1
        tops = sorted((kv for kv in export.countries if kv[0] != OTHER), key=lambda kv: kv[1], reverse=True)[:5]
        lines.append("")
        lines.append(f"## {'观众主要在' if zh else 'Where viewers are'}")
        lines.append(("、" if zh else ", ").join(f"{k} {v * 100 / total:.0f}%" for k, v in tops))
    if export.ages:
        tops = sorted(export.ages, key=lambda kv: kv[1], reverse=True)[:3]
        lines.append("")
        lines.append(f"## {'观众年龄' if zh else 'Viewer age'}")
        lines.append(("、" if zh else ", ").join(f"{k} {v:.0f}%" for k, v in tops))

    if export.notes:
        lines.append("")
        lines.append(f"## {'读取时的提示' if zh else 'Notes while reading'}")
        lines += [f"- {n}" for n in export.notes[:10]]
    return "\n".join(lines)


def preview(d: dict, lang: str = "zh", issues: list[dict] | None = None) -> str:
    """What will be sent to Gainbo, item by item, so the creator can tick what to share."""
    zh = lang == "zh"
    names = ITEM_NAMES["zh" if zh else "en"]
    out = [f"# {'发布到 Gainbo 前请确认' if zh else 'Check before publishing to Gainbo'}", ""]
    out.append(
        "下面每一项都会出现在你的 Gainbo 页面上（国家、年龄、趋势只给订阅的品牌看）。不想公开的，告诉 AI 去掉那一项。"
        if zh
        else "Each item below will appear on your Gainbo page (country, age and trend are only shown to subscribing brands). Tell your AI to drop anything you don't want to share."
    )
    out.append("")
    present = {
        "channels": bool(d.get("channels")),
        "uploads90d": bool(d.get("uploads90d")),
        "audienceCountries": bool(d.get("audienceCountries")),
        "audienceAges": bool(d.get("audienceAges")),
        "dailyViews": bool(d.get("sections")),
    }
    for item in ITEMS:
        mark = "[x]" if present[item] else "[ ]"
        detail = ""
        if item == "channels" and d.get("channels"):
            c = d["channels"][0]
            detail = f" — {c['url']} · {c['followers']:,}"
        if item == "uploads90d" and d.get("uploads90d"):
            detail = f" — {len(d['uploads90d'])}" + (" 条" if zh else " videos")
        if item in ("audienceCountries", "audienceAges") and d.get(item):
            detail = " — " + ", ".join(f"{x['label']} {x['pct']}%" for x in d[item][:4])
        out.append(f"- {mark} {names[item]}{detail}")
    out.append("")
    out.append(
        "这些数字来自你自己导出的文件，发到 Gainbo 后先标“已申报”；Gainbo 和 YouTube 公开数字对上后，才会标成已核对。"
        if zh
        else "These numbers come from your own export. On Gainbo they start as Declared; Gainbo marks them checked only after comparing them with YouTube's public numbers."
    )
    if issues:
        out.append("")
        out.append(f"## {'需要先改的地方' if zh else 'Fix these first'}")
        out += [f"- {i['field']}: {i['reason']}" for i in issues]
    return "\n".join(out)
