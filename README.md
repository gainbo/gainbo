# gainbo

**Your numbers, your AI, your call.** [中文说明](README.zh.md)

gainbo is a small free, open-source tool. You download your own data from
YouTube Studio, hand it to your own AI, and it explains it in plain words: your
best videos, what a typical video gets, whether you are growing, where your
viewers are and how old they are.

- **Free and open source**: Apache-2.0, all the code is here to read and change.
- **Reads only the files you give it**: no scraping, no unofficial APIs, never
  asks for your password, sends nothing anywhere on its own.
- **No account, nothing to install**: Python 3.10 or later is all it needs.

> **Early days.** This is the first version. So far it has only been tested on
> sample files we made ourselves, not on many real channels. YouTube does not
> publish its export format, so if your file is not recognised, please
> [tell us](#if-your-export-is-not-recognised). That is the most useful help
> right now.

## See what it says first

Try it on a made-up channel before using your own data:

```
python3 -m gainbo --lang en demo
```

You will see something like:

```
# Your YouTube numbers
Period: 2026-08-31 – 2026-11-28
Total views in this period: 77,064

## Most watched videos
1. A day on the trail, no talking · 12,770 views · 2026-09-27
2. Beginner mistakes I still make · 11,111 views · 2026-10-18
...
## Trend
Second half averaged 1,147 views a day, up 103% on the first half (566).
```

## Three steps

**1. Download this tool.** On this page, click the green **Code** button, then
**Download ZIP**.

**2. Export your data from YouTube Studio.** Open YouTube Studio, go to
Analytics, choose **Advanced mode**, set the dates to the last 90 days, click
**Export current view** and pick CSV. You get a .zip. For viewer countries and
ages, switch the breakdown to Geography and Viewer age on the same page and
export each once.

**3. Give it to your AI.** Pick one:

- **Claude (web or desktop)**: in settings, find Skills and upload the .zip from
  step 1. Then send Claude your YouTube export and ask "How is my channel
  doing?"
- **Claude Code**: put the unzipped folder at `~/.claude/skills/gainbo`, then
  give it your export.
- **Another AI that can run Python**: upload the tool's .zip together with your
  export and ask it to follow `SKILL.md`.
- **No AI, just the command line**: in the unzipped folder, run

  ```
  python3 -m gainbo --lang en summary export.zip geography.csv age.csv
  ```

## What it reads today

YouTube Studio exports: the per-video table, daily totals, geography and viewer
age. Column names are recognised in English and Chinese, and the common
Portuguese, German and Spanish ones.

## If your export is not recognised

Open an issue here, choose "My export isn't recognised", and paste the
**first line** of the file (the column names). No numbers needed.

## Show your numbers to brands (optional)

gainbo is complete on its own. If you want brands to see your numbers, it can
also publish the parts you pick to your page on the Gainbo website, after
showing you every item and waiting for your yes. That step needs a Gainbo
account; you never have to use it.

## Contributing

Readers for more languages and platforms are the most welcome contributions;
see [CONTRIBUTING.md](CONTRIBUTING.md). Changes are listed in
[CHANGELOG.md](CHANGELOG.md).

## License and name

Code: Apache-2.0 (see LICENSE). The names gainbo and Gainbo and the lantern
logo are not covered by the license; see [TRADEMARKS.md](TRADEMARKS.md).
