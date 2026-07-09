#!/usr/bin/env sh
set -eu

repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if command -v pipx >/dev/null 2>&1; then
  echo "Installing gitsync with pipx..."
  pipx install --force "$repo_dir"
else
  echo "pipx not found; installing gitsync with python3 -m pip --user..."
  python3 -m pip install --user "$repo_dir"
fi

if command -v gitsync >/dev/null 2>&1; then
  echo "Installed: $(command -v gitsync)"
  gitsync --help
  exit 0
fi

user_base=$(python3 -m site --user-base)
user_bin="$user_base/bin"

if [ -x "$HOME/.local/bin/gitsync" ]; then
  user_bin="$HOME/.local/bin"
fi

echo
echo "gitsync installed, but your shell cannot find it."
echo "Add this to your shell config, then restart the shell:"
echo
echo "export PATH=\"$user_bin:\$PATH\""
echo
echo "For this shell only, run:"
echo
echo "export PATH=\"$user_bin:\$PATH\""
echo "gitsync --help"
