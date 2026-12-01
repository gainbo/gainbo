# Contributing

The most useful contributions are readers for more export files.

- **A new language for YouTube exports:** add the column names to `COLUMNS` in
  `gainbo/youtube_export.py` and a small made-up sample to `tests/fixtures`.
  Never commit real numbers, real video ids or anything about viewers.
- **A new platform:** one module that reads that platform's own data download
  (the file the platform gives the creator) into the same `Export` shape, plus
  tests. Readers must use only files the creator downloaded or the platform's
  official sign-in. Scrapers and unofficial APIs are not accepted.

The files in `examples/` are made up by `examples/make_examples.py`; change
that script and rerun it rather than editing the files by hand.

Run the tests with `python3 -m unittest discover -s tests` from this folder.

By sending a change you confirm you wrote it and have the right to contribute
it under Apache-2.0 (sign off your commits with `git commit -s`). Every change
is reviewed before it is merged.
