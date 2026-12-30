# Pictures of smallcast beside Switchblade

`run.sh [out]` draws both apps and compares them. The workflow `ui-compare.yml` runs it on branches named `claude/ui-*`. It needs macOS and Blood 0.0.19 on the PATH; it downloads Blood 0.0.28 and Switchblade at a pinned commit.

Both apps draw offscreen with Metal, at two pixels a point, and save the frame themselves, so no window opens and the pictures repeat byte for byte. The window material behind the panel is not part of such a frame, and neither is motion: check those by eye.

smallcast goes first, on the made-up data of `docs/readme/home.sh`. `reference.py` then puts the rows, placeholder and footer words that it showed into a copy of Switchblade, so both draw the same text. Switchblade keeps its own layout, icons and section titles.

`out` holds `table.md`, `proofs.txt` and, for each look, the pair and a difference picture of each screen: red differs, blue is masked. `mask.json` lists what may differ on purpose.

The run fails when a picture cannot be taken or a proof fails: Switchblade against itself must give 0, and each change of `mutate.py` must be reported. Differences between the two apps do not fail it.
