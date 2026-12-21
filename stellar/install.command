#!/bin/zsh
set -eu
cd "$0:h"
export PATH="/usr/bin:/bin:/usr/sbin:/sbin"
exec /usr/bin/python3 -B install.py install
