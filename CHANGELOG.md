# Changelog

## 0.1.0 (unreleased)

First public version. Early: tested only on made-up sample files so far.

- Reads YouTube Studio exports: per-video table, daily totals, geography and
  viewer age, from the .zip, its folder or the .csv files.
- Column names in English and Chinese, plus common Portuguese, German and
  Spanish ones. Handles invisible characters in headers, and dates and
  thousands separators written in those languages.
- Countries an export does not list are counted as Other, so shares are of all
  views.
- `summary`: plain-words summary in Chinese or English.
- `demo`: the same on a made-up channel in `examples/`.
- `build`, `check`, `preview`, `consent`: optional, for publishing chosen items
  to a Gainbo page.
- `SKILL.md` so an AI assistant can use it as a skill.
