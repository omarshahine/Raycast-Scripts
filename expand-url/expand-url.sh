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

# Follow redirects and suppress the response body, keeping only the final URL.
if ! url=$(curl --location --silent --show-error --output /dev/null --write-out '%{url_effective}' -- "$1"); then
    printf 'Failed to expand URL\n' >&2
    exit 1
fi

printf '%s\n' "$url"
printf '%s\n' "$url" | pbcopy
