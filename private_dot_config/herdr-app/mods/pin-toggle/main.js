import { View, div } from "gpui-kit";
import { agents, focused, notify, props, run, closeOverlay, checking } from "herdr";

export default class PinToggle extends View {
  init(_props, cx) {
    if (!checking()) {
      const f = focused();
      const addr = f?.agent ?? f?.terminal;
      if (addr) {
        const current = agents().find((a) => a.address === addr)?.pinned ?? false;
        run("terminal.pin", { terminal: addr, pinned: !current });
        notify({ title: !current ? "Pinned agent" : "Unpinned agent", body: addr, level: "info", timeout: 1500 });
      } else {
        notify({ title: "No focused terminal to pin", level: "warning", timeout: 1500 });
      }
      cx.timer.after(10, () => closeOverlay(props().overlay));
    }
  }

  render() {
    return div().size(1);
  }
}
