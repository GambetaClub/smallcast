import pathlib, re, sys

root = pathlib.Path(sys.argv[1])

def record(path, name, what):
    file = root / path
    text = file.read_text()
    at = text.index("priv fn " + name + "(")
    brace = text.index("\n", at)
    file.write_text(text[:brace + 1] + f'    if true {{ st.overlay.toast = "RUN:{what}"; return () }}\n' + text[brace + 1:])

for path, name, what in [
    ("src/input/input_actions.blood", "app_dispatch_picked_action", "${act_kind}"),
    ("src/app/app_root_actions.blood", "app_exec_root_action", "${action}"),
    ("src/app/app_modes.blood", "app_exec_clip_action", "${action}"),
    ("src/app/app_modes.blood", "app_toggle_clip_pin", "RowActionKind.PinClip"),
    ("src/snippets/app_snippets.blood", "app_exec_snippet_action", "${action}"),
    ("src/quicklinks/app_quicklinks.blood", "app_exec_quicklink_action", "${action}"),
    ("src/quicklinks/app_quicklinks.blood", "app_quicklinks_delete_selected", "RowActionKind.DeleteQuicklink"),
    ("src/quicklinks/app_quicklinks.blood", "app_edit_quicklink_from_root", "RowActionKind.EditQuicklink"),
    ("src/quicklinks/app_quicklinks.blood", "app_quicklinks_start_edit", "RowActionKind.EditQuicklink"),
    ("src/quicklinks/app_quicklinks.blood", "app_quicklinks_start_new", "RowActionKind.NewQuicklink"),
    ("src/quicklinks/app_quicklinks.blood", "app_save_current_page_as_quicklink", "RowActionKind.SaveCurrentPageQuicklink"),
    ("src/clipboard/app_paste_deck.blood", "app_open_paste_deck", "RowActionKind.DeckOpen"),
    ("src/input/pin_drag.blood", "app_step_pin", "${if up { RowActionKind.MoveFavoriteUp } else { RowActionKind.MoveFavoriteDown }}"),
]:
    record(path, name, what)
for name, path in [("app_set_screenshots_grid", "ToggleScreenshotsView"), ("app_clip_ask_selected", "AskAiAboutClip")]:
    file = next(f for f in root.glob("src/*/*.blood") if "priv fn " + name + "(" in f.read_text())
    record(file.relative_to(root), name, "RowActionKind." + path)

for path, name, what in [
    ("src/app/app_card_pickers.blood", "app_open_with_launch", "${(OpenWithState.selected_app(st.overlay.open_with) ?? OpenWithApp { name: \"\", app_path: \"none\", is_default: false }).app_path}"),
    ("src/search/app_aliases.blood", "app_alias_commit", "save"),
    ("src/search/app_aliases.blood", "app_alias_remove", "remove"),
]:
    record(path, name, what)

actions = root / "src/input/actions.blood"
actions.write_text(actions.read_text().replace("@derive(Eq, Copy)\npub enum RowActionKind", "@derive(Eq, Copy, std.Show)\npub enum RowActionKind"))
