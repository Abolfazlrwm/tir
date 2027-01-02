# Packages of tir

`scripts/packages.py` writes the files below for each release, and the release workflow
(`.github/workflows/release.yml`) commits them once the files of the release are published.

| Channel | Files | Install |
| --- | --- | --- |
| Scoop | `bucket/tir.json` | `scoop bucket add tir https://github.com/Abolfazlrwm/tir` then `scoop install tir` |
| Homebrew | `Formula/tir.rb` | `brew tap abolfazlrwm/tir https://github.com/Abolfazlrwm/tir` then `brew install abolfazlrwm/tir/tir` |
| AUR | `packaging/aur/PKGBUILD`, `packaging/aur/.SRCINFO` | `yay -S tir` (or any AUR helper) |
| winget | `packaging/winget/*.yaml` | `winget install Abolfazlrwm.tir` |
| PyPI | built from `pyproject.toml` as `tir-calendar` | `pipx install tir-calendar` |

CI builds the AUR package with `makepkg` in an Arch Linux container and installs the Homebrew
formula on macOS, so both are checked on every change.

## Publishing, once

Scoop and Homebrew need nothing: their files live in this repository. The others need an account
of their own, once:

- **AUR**: make an account on <https://aur.archlinux.org> with an SSH key, push `PKGBUILD` and
  `.SRCINFO` to `ssh://aur@aur.archlinux.org/tir.git` once, then add the private key as the
  `AUR_SSH_KEY` secret of the repository: later releases are pushed by the workflow.
- **winget**: the first version is a pull request to <https://github.com/microsoft/winget-pkgs>
  with the three files of `packaging/winget` in `manifests/a/Abolfazlrwm/tir/VERSION/`. Once it is
  merged, add a classic token with the `public_repo` scope as the `WINGET_TOKEN` secret and set the
  repository variable `WINGET` to `on`: later releases are sent by the workflow with wingetcreate.
- **PyPI**: on <https://pypi.org/manage/account/publishing/>, add a pending trusted publisher:
  project `tir-calendar`, owner `Abolfazlrwm`, repository `tir`, workflow `release.yml`,
  environment `pypi`. Then set the repository variable `PYPI` to `on`.
