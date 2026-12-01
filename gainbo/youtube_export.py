"""Read a YouTube Studio analytics export ("Export current view" -> CSV).

The export is a .zip with up to three files: "Table data.csv" (one row per
video, country or age group, with a Total row), "Chart data.csv" (one row per
day, sometimes per day and video) and "Totals.csv" (one row per day).

YouTube does not publish a formal spec for these files and the column names
follow the Studio language, so this reader matches columns by a list of known
names in several languages and is forgiving about the order. Everything stays on
the creator's computer: this module only reads files.
"""

from __future__ import annotations

import csv
import io
import os
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime

# Known column names, lowercased with spaces and punctuation squeezed out.
# English names come from Studio exports; other languages are best effort and
# easy to extend (see CONTRIBUTING.md).
COLUMNS: dict[str, list[str]] = {
    "content": ["content", "内容", "內容", "video", "视频", "影片", "conteúdo", "inhalt", "contenido"],
    "title": ["video title", "视频标题", "影片標題", "影片标题", "标题", "título do vídeo", "videotitel", "título del vídeo"],
    "published": ["video publish time", "视频发布时间", "影片發布時間", "发布时间", "publish time", "published", "horário de publicação do vídeo", "data de publicação do vídeo", "veröffentlichungszeit des videos", "veröffentlichungsdatum des videos", "hora de publicación del vídeo", "fecha de publicación del vídeo"],
    "duration": ["duration", "时长", "長度", "持续时间"],
    "views": ["views", "观看次数", "觀看次數", "播放次数", "visualizações", "aufrufe", "visualizaciones"],
    "views_pct": ["views (%)", "观看次数 (%)", "觀看次數 (%)", "观看次数（%）"],
    "watch_hours": ["watch time (hours)", "watch time", "观看时长（小时）", "观看时长 (小时)", "觀看時間 (小時)", "观看时长", "tempo de exibição (horas)", "wiedergabezeit (stunden)", "tiempo de visualización (horas)"],
    "subscribers": ["subscribers", "订阅人数", "訂閱人數", "订阅者", "inscritos", "abonnenten", "suscriptores"],
    "impressions": ["impressions", "展示次数", "曝光次數", "impressões", "impressionen", "impresiones"],
    "ctr": ["impressions click-through rate (%)", "impressions click through rate (%)", "展示点击率 (%)", "曝光點閱率 (%)"],
    "avg_view_duration": ["average view duration", "平均观看时长", "平均觀看時間長度"],
    "geography": ["geography", "地理位置", "国家/地区", "國家/地區", "country", "地区", "geografia", "geografie", "geografía"],
    "age": ["viewer age", "观众年龄", "觀眾年齡", "age", "idade do espectador", "alter der zuschauer", "edad del espectador"],
    "gender": ["viewer gender", "观众性别", "觀眾性別", "gender"],
    "date": ["date", "日期", "data", "datum", "fecha"],
}

OTHER = "Other"
TOTAL_WORDS = {"total", "总计", "總計", "合计", "合計", "总数", "gesamt", "insgesamt", "totales"}

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def _key(name: str) -> str:
    # Studio has shipped headers with invisible characters, e.g. a soft hyphen in "Video pub\u00adlish time".
    name = re.sub("[\ufeff\u00ad\u200b\u200c\u200d\u2060]", "", name).strip().lower()
    name = name.replace("（", "(").replace("）", ")")
    return re.sub(r"\s+", " ", name)


def _match(header: list[str]) -> dict[str, int]:
    """Map our field names to column positions. Exact names win over loose ones."""
    keys = [_key(h) for h in header]
    found: dict[str, int] = {}
    for fieldname, names in COLUMNS.items():
        wanted = [_key(n) for n in names]
        for i, k in enumerate(keys):
            if k in wanted and i not in found.values():
                found[fieldname] = i
                break
    # "views" must not grab the "views (%)" column and vice versa: handled by exact match above.
    return found


def number(text: str, whole: bool = False) -> float | None:
    """Parse '12,345', '1 234', '4.8', '4,8%', '1.234,5', '' -> None.

    With whole=True (counts such as views), '1.234' and '1.234.567' are read as
    thousands, the way Portuguese, German or Spanish Studio writes them.
    """
    if text is None:
        return None
    t = str(text).strip().replace(" ", "").replace("\u00a0", "").replace("\u202f", "").rstrip("%")
    if t in ("", "-", "—"):
        return None
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", t):
        t = t.replace(",", "")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+,\d+", t):
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3}){2,}", t) or (whole and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t)):
        t = t.replace(".", "")
    elif re.fullmatch(r"-?\d+,\d+", t):
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
# Portuguese, German and Spanish short month names (first three letters).
MONTHS.update({"fev": 2, "abr": 4, "mai": 5, "ago": 8, "set": 9, "out": 10, "dez": 12, "mär": 3, "mrz": 3, "okt": 10, "ene": 1, "dic": 12})


def parse_date(text: str) -> date | None:
    """Accept the date shapes Studio exports use in different languages."""
    t = str(text or "").strip()
    if not t:
        return None
    m = re.match(r"^(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})", t)
    if m:
        y, mo, d = (int(x) for x in m.groups())
        return _safe_date(y, mo, d)
    m = re.match(r"^([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", t)  # Nov 25, 2026
    if m and m.group(1).lower() in MONTHS:
        return _safe_date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
    m = re.match(r"^(\d{1,2}) ([A-Za-z]{3})[a-z]*\.? (\d{4})", t)  # 25 Nov 2026
    if m and m.group(2).lower() in MONTHS:
        return _safe_date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    m = re.match(r"^(\d{1,2})\.?\s+(?:de\s+)?([^\W\d_]{3})[^\W\d_]*\.?\s+(?:de\s+)?(\d{4})", t)  # 3 de nov. de 2026, 3. Nov. 2026
    if m and m.group(2).lower() in MONTHS:
        return _safe_date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", t)  # 11/25/2026 (US)
    if m:
        a, b, y = (int(x) for x in m.groups())
        return _safe_date(y, a, b) if a <= 12 else _safe_date(y, b, a)
    try:
        return datetime.fromisoformat(t).date()
    except ValueError:
        return None


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


@dataclass
class Video:
    video_id: str
    title: str
    published: date | None
    views: int
    watch_hours: float | None = None
    subscribers: int | None = None
    impressions: int | None = None
    ctr: float | None = None

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


@dataclass
class Export:
    videos: list[Video] = field(default_factory=list)
    countries: list[tuple[str, float]] = field(default_factory=list)  # (label, views)
    ages: list[tuple[str, float]] = field(default_factory=list)  # (label, percent of views)
    genders: list[tuple[str, float]] = field(default_factory=list)
    daily_views: list[tuple[date, float]] = field(default_factory=list)
    daily_is_channel_total: bool = False  # True when it came from Totals.csv (whole channel)
    total_views: float | None = None
    first_day: date | None = None
    last_day: date | None = None
    files_read: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def merge(self, other: "Export") -> None:
        seen = {v.video_id for v in self.videos}
        self.videos += [v for v in other.videos if v.video_id not in seen]
        self.countries = self.countries or other.countries
        self.ages = self.ages or other.ages
        self.genders = self.genders or other.genders
        if other.daily_views and (not self.daily_views or (other.daily_is_channel_total and not self.daily_is_channel_total)):
            self.daily_views = other.daily_views
            self.daily_is_channel_total = other.daily_is_channel_total
        self.total_views = self.total_views if self.total_views is not None else other.total_views
        for d in (other.first_day,):
            if d and (not self.first_day or d < self.first_day):
                self.first_day = d
        for d in (other.last_day,):
            if d and (not self.last_day or d > self.last_day):
                self.last_day = d
        self.files_read += other.files_read
        self.notes += other.notes


def _rows(text: str) -> list[list[str]]:
    text = text.lstrip("﻿")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return [r for r in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in r)]


def _is_total(cell: str) -> bool:
    return _key(cell) in TOTAL_WORDS


def read_table(name: str, text: str) -> Export:
    """Read one CSV and work out what kind of report it is from its columns."""
    out = Export(files_read=[name])
    rows = _rows(text)
    if not rows:
        out.notes.append(f"{name}: empty file")
        return out
    header, body = rows[0], rows[1:]
    col = _match(header)

    def cell(row: list[str], f: str) -> str:
        i = col.get(f)
        return row[i] if i is not None and i < len(row) else ""

    if "date" in col:  # Chart data.csv or Totals.csv: one row per day (maybe per video too)
        per_day: dict[date, float] = {}
        for r in body:
            d = parse_date(cell(r, "date"))
            v = number(cell(r, "views"), whole=True)
            if d is None or v is None:
                continue
            per_day[d] = per_day.get(d, 0.0) + v
        out.daily_views = sorted(per_day.items())
        # Totals.csv covers the whole channel; Chart data.csv may cover only the videos on screen.
        out.daily_is_channel_total = "totals" in name.lower() or not ("content" in col or "title" in col)
        if out.daily_views:
            out.first_day, out.last_day = out.daily_views[0][0], out.daily_views[-1][0]
        else:
            out.notes.append(f"{name}: has dates but no views column we know")
        return out

    if "content" in col or "title" in col:
        for r in body:
            vid = cell(r, "content").strip()
            if _is_total(vid) or _is_total(cell(r, "title")):
                out.total_views = number(cell(r, "views"), whole=True)
                continue
            if not VIDEO_ID.match(vid):
                out.notes.append(f"{name}: skipped a row without a video id ({cell(r, 'title')[:40]!r})")
                continue
            views = number(cell(r, "views"), whole=True)
            out.videos.append(
                Video(
                    video_id=vid,
                    title=cell(r, "title").strip() or vid,
                    published=parse_date(cell(r, "published")),
                    views=int(round(views or 0)),
                    watch_hours=number(cell(r, "watch_hours")),
                    subscribers=_int(number(cell(r, "subscribers"), whole=True)),
                    impressions=_int(number(cell(r, "impressions"), whole=True)),
                    ctr=number(cell(r, "ctr")),
                )
            )
        return out

    for kind in ("geography", "age", "gender"):
        if kind in col:
            pairs: list[tuple[str, float]] = []
            use_pct = "views_pct" in col
            row_total: float | None = None
            for r in body:
                label = cell(r, kind).strip()
                if not label:
                    continue
                if _is_total(label):
                    if not use_pct:
                        row_total = number(cell(r, "views"), whole=True)
                        out.total_views = row_total
                    continue
                v = number(cell(r, "views_pct" if use_pct else "views"), whole=not use_pct)
                if v is not None:
                    pairs.append((_label(kind, label), v))
            if kind == "geography":
                # Studio may list only the top countries; the rest of the Total is "Other",
                # so the shares are of all views, not just of the countries shown.
                listed = sum(v for _, v in pairs)
                if row_total and row_total - listed > row_total * 0.005:
                    pairs.append((OTHER, row_total - listed))
                out.countries = pairs
            elif kind == "age":
                out.ages = pairs if use_pct else _as_pct(pairs)
            else:
                out.genders = pairs if use_pct else _as_pct(pairs)
            return out

    out.notes.append(f"{name}: did not recognise the columns {header[:6]}")
    return out


def _int(v: float | None) -> int | None:
    return None if v is None else int(round(v))


def _as_pct(pairs: list[tuple[str, float]]) -> list[tuple[str, float]]:
    total = sum(v for _, v in pairs) or 1.0
    return [(k, v * 100.0 / total) for k, v in pairs]


def _label(kind: str, raw: str) -> str:
    if kind == "age":
        m = re.search(r"(\d{2})\D+(\d{2})", raw)
        if m:
            return f"{m.group(1)}-{m.group(2)}"
        m = re.search(r"(\d{2})", raw)
        if m and ("65" in raw or "+" in raw):
            return f"{m.group(1)}+"
    if kind == "gender":
        k = raw.strip().lower()
        return {"female": "Female", "male": "Male", "user_specified": "Other", "user specified": "Other"}.get(k, raw.strip())
    return raw.strip()


def read(paths: list[str]) -> Export:
    """Read any mix of .zip files, folders and .csv files from one or more exports."""
    result = Export()
    for p in paths:
        if os.path.isdir(p):
            for n in sorted(os.listdir(p)):
                if n.lower().endswith((".csv", ".zip")):
                    result.merge(read([os.path.join(p, n)]))
        elif p.lower().endswith(".zip"):
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    if n.lower().endswith(".csv") and not n.startswith("__MACOSX"):
                        result.merge(read_table(f"{os.path.basename(p)}/{n}", z.read(n).decode("utf-8-sig", errors="replace")))
        else:
            with open(p, encoding="utf-8-sig", errors="replace") as f:
                result.merge(read_table(os.path.basename(p), f.read()))
    return result
