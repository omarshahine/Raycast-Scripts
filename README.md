# Raycast Scripts

## Finder Selection

Select files or folders in Finder, then run **Finder Selection** in Raycast.
It prints the selected POSIX paths, one per line. With an empty selection, it
shows “No items selected in Finder.”

Paths containing a linefeed are enclosed in double quotes. Inside those quotes,
each linefeed is written as `\n`, each backslash as `\\`, and each double
quote as `\"`. Paths without a linefeed are printed as-is.

## Paste as Plain Text

When the clipboard contains text, **Paste as Plain Text** replaces the clipboard
contents with the plain-text version before pasting. The plain text stays on
the clipboard afterward.
