#!/bin/sh
# Installs tir, Iran's calendar in your terminal: https://github.com/Abolfazlrwm/tir
#
#   curl -fsSL https://abolfazlrwm.github.io/tir/install.sh | sh
#
# It downloads one file, tir.pyz (it needs Python 3.10 or later), into ~/.local/share/tir,
# writes a small "tir" command in ~/.local/bin and runs "tir setup", which shows the date in
# every new terminal. Nothing else is changed, and "tir setup --remove" undoes the setup.
#
#   TIR_VERSION=v27.01.01.2    install this version instead of the latest one
#   TIR_BIN_DIR=/some/folder   put the command there instead of ~/.local/bin
#   TIR_NO_SETUP=1             do not touch the startup files of the shells
set -eu

repository="Abolfazlrwm/tir"
version="${TIR_VERSION:-latest}"
bin_dir="${TIR_BIN_DIR:-$HOME/.local/bin}"
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}/tir"

say() {
    printf '%s\n' "$*"
}

fail() {
    printf 'tir: %s\n' "$*" >&2
    exit 1
}

quote() {
    printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"
}

find_python() {
    for candidate in python3 python3.14 python3.13 python3.12 python3.11 python3.10 python; do
        found="$(command -v "$candidate" 2>/dev/null)" || continue
        if "$found" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
            printf '%s' "$found"
            return 0
        fi
    done
    return 1
}

python="$(find_python)" || fail "Python 3.10 or later is needed. Install it first, for example:
  Debian, Ubuntu:  sudo apt install python3
  Fedora:          sudo dnf install python3
  Arch Linux:      sudo pacman -S python
  macOS:           brew install python"

if [ "$version" = "latest" ]; then
    url="https://github.com/$repository/releases/latest/download/tir.pyz"
else
    url="https://github.com/$repository/releases/download/$version/tir.pyz"
fi
url="${TIR_DOWNLOAD_URL:-$url}"

mkdir -p "$data_dir" "$bin_dir"
download="$data_dir/tir.pyz.download"
say "Downloading $url"
if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$url" -o "$download" || fail "could not download $url"
elif command -v wget >/dev/null 2>&1; then
    wget -q "$url" -O "$download" || fail "could not download $url"
else
    fail "curl or wget is needed to download tir"
fi
"$python" "$download" --version >/dev/null 2>&1 || fail "the downloaded file does not run with $python"
mv -f "$download" "$data_dir/tir.pyz"

launcher="$bin_dir/tir"
cat > "$launcher" <<EOF
#!/bin/sh
# The tir command, written by the install script of https://github.com/Abolfazlrwm/tir
TIR_COMMAND=$(quote "$launcher")
export TIR_COMMAND
exec $(quote "$python") $(quote "$data_dir/tir.pyz") "\$@"
EOF
chmod +x "$launcher"
say "Installed $("$launcher" --version) as $launcher"

case ":$PATH:" in
    *":$bin_dir:"*) ;;
    *) say "$bin_dir is not on your PATH yet: new terminals greet anyway, and to type tir, add it to PATH:
  export PATH=\"$bin_dir:\$PATH\"" ;;
esac

if [ -z "${TIR_NO_SETUP:-}" ]; then
    "$launcher" setup
fi
