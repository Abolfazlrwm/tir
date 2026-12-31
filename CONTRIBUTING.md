Before making a big change, please [open an issue](https://github.com/Abolfazlrwm/tir/issues) about
it, so we can talk about it first.

#### Where things are
* `tir/timeir.py`: downloads the home page of time.ir and reads the data embedded in it
* `tir/jalali.py`: the offline Jalali calendar
* `tir/render.py`: what is printed in the terminal; `THEME` holds the colors
* `tir/notify.py`: desktop notifications
* `tir/cache.py`: the daily cache
* `tir/cli.py`: the command-line options

#### Just changing the theme
Edit the ANSI escape codes of `THEME` in `tir/render.py`.

#### When time.ir changes
Save its page and look for the keys that `tir/timeir.py` reads (`currentDateTime`,
`defaultCalendar`, `brainyQuote`):
```sh
python -c "from tir import timeir; open('page.html', 'w', encoding='utf-8').write(timeir.fetch_homepage())"
```
Then update the parser and `tests/test_timeir.py`.

#### Tests
```sh
python -m unittest discover -s tests -v
```

#### When you are ready to commit
Commit messages in the style of [pcommit](https://github.com/pouriya-jahanbakhsh/pcommit)
(`feat: ...`, `fix: ...`, `doc: ...`) keep the changelog clean. If you don't like it, it's ok.
