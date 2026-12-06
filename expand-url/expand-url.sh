#!/bin/bash

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title Expand URL
# @raycast.mode silent

# Optional parameters:
# @raycast.icon 🌐
# @raycast.argument1 { "type": "text", "placeholder": "Enter short URL" }

# Documentation:
# @raycast.description Expand URL
# @raycast.author Omar Shahine
# @raycast.authorURL https://omar.shahine.com

# Resolve every hop with GET, bounding downloads and redirect loops.
if ! url=$(curl --globoff --fail --location --max-time 5 --max-filesize 1048576 --max-redirs 10 --silent --show-error --output /dev/null --write-out '%{url_effective}' -- "$1"); then
    printf 'Failed to expand URL\n' >&2
    exit 1
fi

printf '%s\n' "$url"
printf '%s\n' "$url" | pbcopy
