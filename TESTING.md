# Development testing notes

## Manual checks

- RATui v0.1.0 on Omarchy: PlayStation games launched successfully after
  explicitly selecting the installed **Beetle PSX HW** core. User-confirmed
  during manual testing.
- The user also confirmed successful FinalBurn Neo and Game Boy Advance
  gameplay, the background RetroArch launch behavior, and the redesigned
  tabbed Settings interface.

## Settings review

1. Run `PYTHONPATH=src python -m ratui` and press **F2**.
2. Use the arrow keys on the tab bar or click a tab. Use **Tab** to reach
   the fields and buttons.
3. In **General**, try each **Browse** button. Enter opens a directory or
   selects a file. For a directory field, **Use Folder** selects the
   directory currently shown. **Up** or Backspace moves to its parent.
4. Edit a path or preference and a default core, then switch tabs. Use
   **Cancel** to discard the drafts or **Save** to keep both tabs' changes.
5. Resize the terminal and check that the bottom actions remain visible.


## Arcade reference review

1. Open **F2 → Arcade** and inspect the two loaded entry counts. Use **Import DAT**
   to validate an FBNeo Arcade XML DAT or MAME list, then Save and check the count.
2. Open **Edit**, search by basename or title, and add or edit an entry.
   Use **Use Changes**, then switch tabs and return. **Save** updates the
   library alphabetically and keeps favorites and recent games attached to
   their original paths.
3. Browse to an external TSV and edit a name. Save the edited local copy and
   confirm the external file is unchanged.
4. Try **Clear Reference**, decline the first confirmation, and then repeat
   and confirm. Use **Cancel** to preserve the current reference, or **Save**
   to apply the empty reference. Use an isolated profile for this check.
