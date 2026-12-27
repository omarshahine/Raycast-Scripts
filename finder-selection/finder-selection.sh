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

read_selection() {
    osascript <<'APPLESCRIPT'
try
    with timeout of 5 seconds
        tell application "Finder" to set selectedItems to selection as alias list
    end timeout
on error errorMessage number errorNumber
    if errorNumber is -1712 then
        error "Timed out reading the Finder selection. Respond to any pending Automation permission prompt, or try again if Finder is busy." number errorNumber
    end if
    if errorNumber is -1743 then
        error "Could not read the Finder selection. Allow Raycast to control Finder in System Settings > Privacy & Security > Automation."
    end if
    error errorMessage number errorNumber
end try

if selectedItems is {} then return "No items selected in Finder."

set selectedPaths to {}
repeat with selectedItem in selectedItems
    set selectedPath to POSIX path of (contents of selectedItem)
    if selectedPath contains linefeed then
        set backslash to "\\"
        set selectedPath to my replaceText(selectedPath, backslash, backslash & backslash)
        set selectedPath to my replaceText(selectedPath, quote, backslash & quote)
        set selectedPath to my replaceText(selectedPath, linefeed, backslash & "n")
        set selectedPath to quote & selectedPath & quote
    end if
    set end of selectedPaths to selectedPath
end repeat
set AppleScript's text item delimiters to linefeed
return selectedPaths as text

on replaceText(sourceText, oldText, newText)
    set AppleScript's text item delimiters to oldText
    set pieces to text items of sourceText
    set AppleScript's text item delimiters to newText
    return pieces as text
end replaceText
APPLESCRIPT
}

# Keep the path output on stdout and capture only diagnostics.
{
    diagnostic=$(read_selection 2>&1 >&3)
    status=$?
} 3>&1

wrapper='^[0-9]+:[0-9]+: execution error: '
if [[ $status -ne 0 && $diagnostic =~ $wrapper ]]; then
    diagnostic=${diagnostic#"${BASH_REMATCH[0]}"}
fi
if [[ -n $diagnostic ]]; then
    printf '%s\n' "$diagnostic" >&2
fi
exit "$status"
