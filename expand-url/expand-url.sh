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

# HEAD avoids downloading the destination. Keep literal brackets and braces intact.
response=$(curl --head --globoff --fail --location --max-time 15 --silent --show-error --output /dev/null --write-out '%{http_code}\n%{url_effective}' -- "$1")
status=$?
http_status=${response%%$'\n'*}
url=${response#*$'\n'}
if [ "$status" -ne 0 ]; then
    # Some servers reject HEAD. Request one byte, bounding servers that ignore Range.
    if [ "$http_status" = 405 ] || [ "$http_status" = 501 ]; then
        url=$(curl --globoff --fail --location --range 0-0 --max-time 5 --max-filesize 1048576 --silent --show-error --output /dev/null --write-out '%{url_effective}' -- "$1")
        status=$?
    fi
    if [ "$status" -ne 0 ]; then
        printf 'Failed to expand URL\n' >&2
        exit 1
    fi
fi

printf '%s\n' "$url"
printf '%s\n' "$url" | pbcopy
