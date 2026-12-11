#!/usr/bin/env bash
# Intent: git with the https environment already applied, so a session never sources the env file by hand. Usage: bash scripts/gitx.sh <git args>
# Sources the file named by MAIPAI_GIT_ENV, else the Mac Studio default; a machine without the file just runs plain git. Placement: repo helper. Upstream: none.
ENVF="${MAIPAI_GIT_ENV:-/Users/jessetorres/Developer/github.com/getmaipai/home/data-scratch/bin/https-git.env}"
[ -f "$ENVF" ] && . "$ENVF" 2>/dev/null
exec git "$@"
