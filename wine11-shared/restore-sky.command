#!/bin/zsh
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/Tools/llvm-mingw/bin:$PATH"
exec /usr/bin/python3 -B sky_profile.py --apply
