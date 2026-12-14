#!/bin/sh
# quant-stack installer for macOS and Linux (and WSL on Windows).
# One line:  curl -LsSf https://raw.githubusercontent.com/ZycaZel/quant-stack/main/install.sh | sh
# Or from a downloaded copy:  sh install.sh            (menu)
#                             sh install.sh install all
set -e
BIN="$HOME/.local/bin"
HERE=""
case "$0" in */install.sh|install.sh) HERE=$(cd "$(dirname "$0")" && pwd) ;; esac

printf '\n  quant-stack  ·  setting up git and uv\n\n'
if ! command -v git >/dev/null 2>&1; then
  echo "  git is required. macOS: xcode-select --install   Debian/Ubuntu: sudo apt install git"; exit 1
fi
if [ -z "$HERE" ] || [ ! -f "$HERE/stack.py" ]; then
  HERE="$HOME/.quant-stack-app"
  if [ -d "$HERE/.git" ]; then git -C "$HERE" pull --ff-only -q
  else echo "  Downloading quant-stack to $HERE ..."; git clone -q --depth 1 https://github.com/ZycaZel/quant-stack.git "$HERE"; fi
fi
if ! command -v uv >/dev/null 2>&1 && [ ! -x "$BIN/uv" ]; then
  echo "  Installing uv (Python and package manager)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$BIN:$HOME/.cargo/bin:$PATH"

mkdir -p "$BIN"
cat > "$BIN/quant-stack" <<SHIM
#!/bin/sh
exec uv run --quiet --python 3.12 --no-project "$HERE/stack.py" "\$@"
SHIM
chmod +x "$BIN/quant-stack"
uv tool update-shell >/dev/null 2>&1 || true

# When piped from curl, stdin is the script itself: give the menu the terminal instead.
if [ ! -t 0 ] && [ -r /dev/tty ] && [ $# -eq 0 ]; then
  exec uv run --quiet --python 3.12 --no-project "$HERE/stack.py" < /dev/tty
fi
exec uv run --quiet --python 3.12 --no-project "$HERE/stack.py" "$@"
