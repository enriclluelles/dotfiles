// Key-bindable "New worktree…": opens the shipped worktree dialog for the
// focused space, like the + menu does, then closes this 1px popup.
import { View, div } from "gpui-kit";
import { focused, props, openOverlay, closeOverlay, checking } from "herdr";

export default class NewWorktree extends View {
  init(_props, cx) {
    if (checking()) return;
    const f = focused();
    const space = f?.space;
    const folder = f?.cwd ?? undefined;
    cx.timer.after(10, () => {
      closeOverlay(props().overlay);
      openOverlay({ mod: "worktree", kind: "dialog", width: 460, height: 280, props: { space, folder, action: "new" } });
    });
  }

  render() {
    return div().size(1);
  }
}
