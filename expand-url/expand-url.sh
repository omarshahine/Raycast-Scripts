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
response=$(curl --head --globoff --fail --location --max-time 15 --silent --show-error --output /dev/null --write-out '%{http_code}\n%{num_redirects}\n%{url_effective}' -- "$1")
status=$?
http_status=${response%%$'\n'*}
details=${response#*$'\n'}
redirects=${details%%$'\n'*}
url=${details#*$'\n'}
# HEAD may be rejected or succeed without revealing GET-only redirects.
if { [ "$status" -eq 0 ] && [ "$redirects" = 0 ]; } || [ "$http_status" = 405 ] || [ "$http_status" = 501 ]; then
    # Request one byte, bounding servers that ignore Range.
    url=$(curl --globoff --fail --location --range 0-0 --max-time 5 --max-filesize 1048576 --silent --show-error --output /dev/null --write-out '%{url_effective}' -- "$1")
    status=$?
fi
if [ "$status" -ne 0 ]; then
    printf 'Failed to expand URL\n' >&2
    exit 1
fi

printf '%s\n' "$url"
printf '%s\n' "$url" | pbcopy
