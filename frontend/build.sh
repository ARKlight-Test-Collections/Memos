#!/bin/sh
set -eu
cd "$(dirname "$0")"
arklight build site.py -o ../build --no-open
