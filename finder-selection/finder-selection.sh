#!/bin/bash

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title Finder Selection
# @raycast.mode fullOutput

# Optional parameters:
# @raycast.icon 🤖
# @raycast.description Prints the POSIX paths of the selected Finder items

# Documentation:
# @raycast.author Omar Shahine
# @raycast.authorURL https://omar.shahine.com

osascript <<'APPLESCRIPT'
tell application "Finder" to set selectedItems to selection as alias list

if selectedItems is {} then return "No items selected in Finder."

set selectedPaths to {}
repeat with selectedItem in selectedItems
    set end of selectedPaths to POSIX path of (contents of selectedItem)
end repeat
set AppleScript's text item delimiters to linefeed
return selectedPaths as text
APPLESCRIPT
