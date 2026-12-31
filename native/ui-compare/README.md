# Pictures of smallcast beside Switchblade

`run.sh [out]` draws both apps and compares them. The workflow `ui-compare.yml` runs it on branches named `claude/ui-*`. It needs macOS and Blood 0.0.19 on the PATH; it downloads Blood 0.0.28 and Switchblade at a pinned commit.

Both apps draw offscreen with Metal, at two pixels a point, and save the frame themselves, so no window opens and the pictures repeat byte for byte. Motion is not part of such a frame: check it by eye.

Both windows are see-through, so a frame holds them without what stands behind. Offscreen Switchblade paints a backing of its own that a real window does not have; `reference.py` takes it out. `compare.py` then lays both frames over the same grey desktop, and turns the colours of Switchblade, which are Display P3, into the sRGB of smallcast.

smallcast goes first, on the made-up data of `docs/readme/home.sh`. `reference.py` then puts the rows, placeholder and footer words that it showed into a copy of Switchblade, so both draw the same text. Switchblade keeps its own layout, icons and section titles, and one cap for each key of a chord.

`out` holds `table.md`, `proofs.txt` and, for each look, the pair and a difference picture of each screen: red differs, blue is masked. The column "By more than 8" leaves out what no eye sees, such as the rounding of a colour. `mask.json` lists what may differ on purpose.

The run fails when a picture cannot be taken or a proof fails: Switchblade against itself must give 0, and each change of `mutate.py` must be reported. Differences between the two apps do not fail it.
