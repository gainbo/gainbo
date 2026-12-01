# The gainbo data format

gainbo writes one JSON object, the same shape the Gainbo connector's
`set_disclosure` takes. The authoritative description is what the connector's
`get_disclosure_format` returns; this page covers the parts gainbo fills.

| Field | What gainbo puts there |
|---|---|
| `template` | `three_tier` unless asked otherwise |
| `niche` | the creator's own words, up to 80 characters |
| `channels` | `{ platform: "youtube", url, followers }`; followers come from the creator |
| `uploads90d` | every video published in the 90 days before the export's last day: `{ title, url, publishedAt YYYY-MM-DD, views, sponsored }`; views are views inside the export's date range |
| `audienceCountries`, `audienceAges` | `{ label, pct }`, whole numbers rounded down so they never add up to more than 100, at most 12, small groups folded into Other |
| `sections` | one `content_performance` section titled "YouTube views per day" with a `timeseries` of daily views, up to 400 days |
| `preparedWith` | `{ tool: "gainbo", version, source }`; Gainbo may record it and ignores it otherwise |

Rules gainbo checks before sending (`python3 -m gainbo check`): required fields,
https links, YYYY-MM-DD dates, whole numbers, list lengths, percentages up to
100, no email addresses or phone numbers in notes, no link shorteners.

When the creator already has a Gainbo page, `build --merge` keeps everything
else on it (other platforms, sponsors, rates, their own sections) and replaces
only the YouTube parts, because each save replaces the whole page.
