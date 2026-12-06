#!/bin/bash

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title Track Package using Parcel
# @raycast.mode silent

# Optional parameters:
# @raycast.icon assets/track-parcel.png
# @raycast.argument1 { "type": "text", "placeholder": "package id"}
# @raycast.argument2 { "type": "text", "placeholder": "package description"}

# Documentation:
# @raycast.author Omar Shahine
# @raycast.authorURL https://omar.shahine.com

# Parcel Protocols
# parcel://automaticwithlabel/{var:label}/?{var:code}
# parcel://automatic/?{var:code}

code=$1
# remove leading whitespace characters
code="${code#"${code%%[![:space:]]*}"}"
# remove trailing whitespace characters
code="${code%"${code##*[![:space:]]}"}"   

# Encode UTF-8 bytes with Bash builtins, without requiring developer tools.
encode_component() {
    local LC_ALL=C value="$1" encoded="" char byte i
    for ((i = 0; i < ${#value}; i++)); do
        char=${value:i:1}
        case "$char" in
            [a-zA-Z0-9.~_-]) encoded+="$char" ;;
            *)
                printf -v byte '%d' "'$char"
                printf -v encoded '%s%%%02X' "$encoded" "$((byte & 255))"
                ;;
        esac
    done
    printf '%s' "$encoded"
}

open "parcel://automaticwithlabel/$(encode_component "$2")/?$(encode_component "$code")"

