import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { run, theme, props, closeOverlay } from "herdr";

export default class ResizeMode extends View {
  init(_props, cx) {
    this.handle = cx.focus_handle();
    this.handle.focus();
    cx.timer.after(30, () => this.handle.focus());
  }

  close() {
    closeOverlay(props().overlay);
  }

  onKey(e) {
    const key = e.keystroke?.key ?? e.key ?? "";
    const mods = e.keystroke?.modifiers ?? e.modifiers ?? {};
    const px = mods.shift ? 80 : 40;
    if (key === "escape" || key === "enter" || key === "q") {
      this.close();
    } else if (key === "h" || key === "left") {
      run("pane.resize", { direction: "left", px });
    } else if (key === "j" || key === "down") {
      run("pane.resize", { direction: "down", px });
    } else if (key === "k" || key === "up") {
      run("pane.resize", { direction: "up", px });
    } else if (key === "l" || key === "right") {
      run("pane.resize", { direction: "right", px });
    } else if (key === "z") {
      run("pane.zoom");
    }
  }

  render() {
    const t = theme();
    return h_flex()
      .id("resize-mode-root")
      .size_full()
      .px(12)
      .gap(8)
      .items_center()
      .justify_between()
      .bg(t.popover)
      .text_color(t.foreground)
      .track_focus(this.handle)
      .on_key_down((e) => this.onKey(e))
      .child(div().px(6).py(2).rounded(5).bg(t.accent).text_color(t.accent_foreground).text_size(11).font_semibold().child("RESIZE"))
      .child(div().text_size(11.5).text_color(t.dim).child("h/j/k/l resize · Shift×2 · z zoom · Esc/Enter done"));
  }
}
