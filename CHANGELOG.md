### 26.12.31
* **Feature(s):**

    * works with the new time.ir website: the data is read from the JSON embedded in the page instead of HTML class names  
    * runs on Windows and macOS too (colors, desktop notifications, cache folder)  
    * shows the Hijri (Qamari) date (`-l` hides it), the months above the calendar and today's events (`-e`)  
    * shows a locally computed Jalali calendar when time.ir cannot be reached; `-o` asks for it  
    * the holiday notification names the occasion of the holiday  
    * `-V`/`--version`  

* **Fix(es):**

    * crash when `~/.cache` did not exist  
    * spring was shown in red instead of green  
    * normal days were invisible on terminals with a light background  
    * no colors when the output is not a terminal, and `NO_COLOR` is respected  

* **Refactor(s):**

    * no third-party dependencies (`requests` and `lxml` are no longer needed)  
    * packaged with `pyproject.toml`: pip and pipx install a `tir` command; `python -m tir` also works  
    * `setup.py`, `Makefile` and `bin/crawler.py` are replaced by the `tir` package  
    * unit tests and GitHub Actions on Linux, macOS and Windows  

### 20.07.26
* **Fix(es):**

    * detect new 'Mordad' month name in response  

### 19.10.07
* **Feature(s):**

    * keep today's page of time.ir in a cache; `-u` updates it  

### 19.5.12
* **Fix(es):**

    * get rid of 'topWrapper' tag  

* **Refactor(s):**

    * month name format  

Generated at 2019-05-13 00:01
