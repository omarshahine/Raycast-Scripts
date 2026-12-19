#!/bin/bash

# Required parameters:
# @raycast.schemaVersion 1
# @raycast.title Finder Selection
# @raycast.mode fullOutput

# Optional parameters:
# @raycast.icon 📂
# @raycast.description Prints the POSIX paths of the selected Finder items

# Documentation:
# @raycast.author Omar Shahine
# @raycast.authorURL https://omar.shahine.com

osascript <<'APPLESCRIPT'
try
    with timeout of 5 seconds
        tell application "Finder" to set selectedItems to selection as alias list
    end timeout
on error errorMessage number errorNumber
    if errorNumber is -1712 or errorNumber is -1743 then
        error "Could not read the Finder selection. Allow Raycast to control Finder in System Settings > Privacy & Security > Automation."
    end if
    error errorMessage number errorNumber
end try

if selectedItems is {} then return "No items selected in Finder."

set selectedPaths to {}
repeat with selectedItem in selectedItems
    set end of selectedPaths to POSIX path of (contents of selectedItem)
end repeat
set AppleScript's text item delimiters to linefeed
return selectedPaths as text
APPLESCRIPT
