"""Command line: python3 -m gainbo <command> ...

  demo                                  try it on made-up sample files, no export needed
  summary  FILES...                     what your numbers say, in plain words
  build    FILES... --niche --channel-url --followers [--skip ITEMS] [--sponsored IDS] [--merge CURRENT] --out FILE
  check    disclosure.json              the same checks Gainbo runs, before you send
  preview  disclosure.json              what will appear on your Gainbo page
  consent  disclosure.json --out FILE   write down what you chose to share, with the time

FILES can be the .zip from YouTube Studio's "Export current view", the folder it
unpacks to, or the .csv files inside it. Nothing is sent anywhere by this program:
your AI sends the result through the Gainbo connector, after you say yes.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .disclosure import ITEMS, build, check, merge
from .report import preview, summary
from .youtube_export import read


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="gainbo", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"gainbo {__version__}")
    p.add_argument("--lang", choices=["zh", "en"], default="zh")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo")

    s = sub.add_parser("summary")
    s.add_argument("files", nargs="+")

    b = sub.add_parser("build")
    b.add_argument("files", nargs="+")
    b.add_argument("--niche", required=True, help="what your channel is about, a few words")
    b.add_argument("--channel-url", required=True, help="https://www.youtube.com/@yourname")
    b.add_argument("--followers", type=int, required=True, help="subscriber count today")
    b.add_argument("--skip", default="", help=f"items not to share, comma separated: {','.join(ITEMS)}")
    b.add_argument("--sponsored", default="", help="video ids that were sponsored, comma separated")
    b.add_argument("--template", choices=["three_tier", "two_tier"], default="three_tier")
    b.add_argument("--merge", help="the creator's current Gainbo disclosure (from get_disclosure), so nothing else on the page is lost")
    b.add_argument("--out", required=True)

    c = sub.add_parser("check")
    c.add_argument("file")

    v = sub.add_parser("preview")
    v.add_argument("file")

    k = sub.add_parser("consent")
    k.add_argument("file")
    k.add_argument("--out", required=True)

    a = p.parse_args(argv)

    if a.cmd == "demo":
        examples = Path(__file__).resolve().parent.parent / "examples"
        files = [examples / n for n in ("youtube-studio-export.zip", "geography.csv", "age.csv")]
        if not all(f.exists() for f in files):
            print("the examples folder is missing; download the whole repository", file=sys.stderr)
            return 2
        if a.lang == "zh":
            print("（下面是一个虚构频道的样例数据，不是你的。换成你自己从 YouTube 工作室导出的文件就是你的。）\n")
        else:
            print("(Made-up numbers for a channel that does not exist. Give it your own YouTube Studio export to see yours.)\n")
        print(summary(read([str(f) for f in files]), a.lang))
        return 0

    if a.cmd == "summary":
        print(summary(read(a.files), a.lang))
        return 0

    if a.cmd == "build":
        export = read(a.files)
        skip = {x.strip() for x in a.skip.split(",") if x.strip()}
        unknown = skip - set(ITEMS)
        if unknown:
            print(f"unknown item(s): {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        d = build(
            export,
            niche=a.niche,
            channel_url=a.channel_url,
            followers=a.followers,
            sponsored_ids={x.strip() for x in a.sponsored.split(",") if x.strip()},
            share=set(ITEMS) - skip,
            template=a.template,
        )
        if a.merge:
            with open(a.merge, encoding="utf-8") as f:
                current = json.load(f)
            d = merge(current.get("disclosure", current), d)
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        issues = check(d)
        print(preview(d, a.lang, issues))
        return 1 if issues else 0

    with open(a.file, encoding="utf-8") as f:
        d = json.load(f)

    if a.cmd == "check":
        issues = check(d)
        print(json.dumps({"ok": not issues, "rejected": issues}, ensure_ascii=False, indent=2))
        return 1 if issues else 0

    if a.cmd == "preview":
        print(preview(d, a.lang, check(d)))
        return 0

    if a.cmd == "consent":
        record = {
            "agreedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tool": f"gainbo {__version__}",
            "shared": [i for i in ITEMS if (d.get("sections") if i == "dailyViews" else d.get(i))],
            "statement": "I checked these items and agree to publish them on my Gainbo page.",
        }
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)
        print(json.dumps(record, ensure_ascii=False, indent=2))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
