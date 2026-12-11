import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { run, theme, props, closeOverlay, checking } from "herdr";

export default class CopyMode extends View {
  init(_props, cx) {
    this.handle = cx.focus_handle();
    if (!checking()) {
      run("terminal.select", { at: "cursor", mode: "cell" });
    }
    this.handle.focus();
    cx.timer.after(30, () => this.handle.focus());
  }

  close(clear) {
    if (clear && !checking()) run("terminal.clear_selection");
    closeOverlay(props().overlay);
  }

  onKey(e) {
    const key = e.keystroke?.key ?? e.key ?? "";
    const mods = e.keystroke?.modifiers ?? e.modifiers ?? {};
    const adjust = (direction) => run("terminal.adjust_selection", { direction });

    if (key === "escape" || key === "q") {
      this.close(true);
    } else if (key === "y" || key === "enter") {
      run("terminal.copy");
      this.close(false);
    } else if (key === "h" || key === "left") {
      adjust("left");
    } else if (key === "j" || key === "down") {
      adjust("down");
    } else if (key === "k" || key === "up") {
      adjust("up");
    } else if (key === "l" || key === "right") {
      adjust("right");
    } else if (key === "0" || key === "^") {
      adjust("line_start");
    } else if (key === "$") {
      adjust("line_end");
    } else if (key === "pageup" || (mods.control && key === "u")) {
      adjust("page_up");
    } else if (key === "pagedown" || (mods.control && key === "d")) {
      adjust("page_down");
    } else if (key === "g" && !mods.shift) {
      adjust("home");
    } else if (key === "g" && mods.shift) {
      adjust("end");
    } else if (key === "v" && mods.shift) {
      run("terminal.select", { at: "cursor", mode: "line" });
    }
  }

  render() {
    const t = theme();
    return h_flex()
      .id("copy-mode-root")
      .size_full()
      .px(12)
      .gap(8)
      .items_center()
      .justify_between()
      .bg(t.popover)
      .text_color(t.foreground)
      .track_focus(this.handle)
      .on_key_down((e) => this.onKey(e))
      .child(div().px(6).py(2).rounded(5).bg(t.accent).text_color(t.accent_foreground).text_size(11).font_semibold().child("COPY"))
      .child(div().text_size(11.5).text_color(t.dim).child("hjkl · 0/$ · ^u/^d · g/G · V line · y/Enter copy · Esc"));
  }
}
