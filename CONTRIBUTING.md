# Contributing

Thank you for helping! Issues and pull requests are welcome, in English or Persian. For a big
change, please [open an issue](https://github.com/Abolfazlrwm/tir/issues) first so we can talk
about it.

## Set up

```sh
git clone https://github.com/Abolfazlrwm/tir && cd tir
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
```

## Check your change

```sh
python -m unittest discover -s tests -v    # or: coverage run -m unittest discover -s tests && coverage report
ruff check . && ruff format --check .
mypy
```

The tests never use the network: `tests/helpers.py` builds pages shaped like the pages of time.ir.
GitHub Actions runs all of this on Linux, macOS and Windows for every pull request.

## Where things are

| File | What it does |
| --- | --- |
| `tir/cli.py` | the command line: options and commands |
| `tir/data.py` | where data comes from: the cache, time.ir or the offline calendar |
| `tir/timeir.py` | downloads the pages of time.ir and reads the JSON embedded in them |
| `tir/jalali.py` | the offline Jalali calendar |
| `tir/holidays.py` | official holidays, their English names and the next holiday |
| `tir/prayer.py` | prayer times and the cities |
| `tir/render.py` | everything that is printed |
| `tir/style.py` | colors (`THEME`), box-drawing characters and terminal support |
| `tir/formatting.py` | `--json`, `--format` and reading dates |
| `tir/notify.py` | desktop notifications |
| `tir/cache.py` | the cache of the day |

## When time.ir changes

tir reads the keys `currentDateTime`, `defaultCalendar` and `brainyQuote` of the home page,
`defaultYearlyCalendar` of `/event-year` and `defaultEphemeris` of `/prayer-time`. Save a page
and look for them:

```sh
python -c "from tir import timeir; open('page.html', 'w', encoding='utf-8').write(timeir.fetch_page('event-year'))"
```

Then update `tir/timeir.py` and `tests/helpers.py`.

## Screenshots, demo and website

- `python scripts/screenshots.py` runs tir and redraws the SVG images of `docs/` from its real output.
- `python scripts/demo.py` draws the animated `docs/demo.gif` (it needs `pip install pillow`).
- `docs/social-preview.png` is `scripts/social-preview.html` captured by a headless Chromium browser; the
  command is at the top of that file.
- `site/` is the website. GitHub Actions publishes it, with the images of `docs/`, to GitHub Pages on every
  change of `site/` or `docs/`.

## Releases

1. Set the version (`YY.MM.DD`) in `tir/__init__.py`.
2. Move the notes from "Unreleased" to the new version in `CHANGELOG.md`.
3. Commit, then `git tag vYY.MM.DD && git push --follow-tags`. GitHub Actions builds the package
   and the Windows executable (`scripts/pyinstaller_entry.py`), and publishes the release with the
   notes of the changelog. A second release on the same day adds a number: `YY.MM.DD.1`.

## Commit messages

Short messages in the style of [pcommit](https://github.com/pouriya-jahanbakhsh/pcommit), such as
`feat: ...`, `fix: ...`, `doc: ...`, `test: ...`, `ci: ...`, keep the history easy to read.
