import { View, div, svg, image } from "gpui-kit";
import { v_flex, h_flex, InputState, Input, ScrollHandle } from "gpui-base";
import { agents, terminals, spaces, run, hc, theme, props, closeOverlay, terminalRows, checking, settings } from "herdr";

const RANK = { blocked: 4, done: 3, working: 2, idle: 1 };
const STATUS_ORDER = ["all", "blocked", "done", "working", "idle"];
const SECTIONS = [
  { key: "blocked", label: "Needs you" },
  { key: "done", label: "Done" },
  { key: "working", label: "Working" },
  { key: "idle", label: "Idle" },
];

function age(ms) {
  if (ms == null || ms < 0) return "";
  const m = Math.floor(ms / 60000);
  if (m < 1) return "<1m";
  if (m < 60) return `${m}m`;
  const h = Math.floor(m / 60);
  return h < 24 ? `${h}h` : `${Math.floor(h / 24)}d`;
}

function appIcon(program, size, t) {
  if (!program?.icon) return null;
  return program.tint
    ? svg(program.icon).size(size).flex_none().text_color(t.foreground)
    : image(program.icon).size(size).flex_none();
}

export default class Triage extends View {
  init(_props, cx) {
    this.handle = cx.focus_handle();
    this.scroll = ScrollHandle.new();
    this.filter = "";
    this.statusFilter = "all"; // all | blocked | done | working | idle
    this.selected = null;
    this.confirmKill = null;
    this.busyMsg = null;
    this.tails = new Map(); // address -> { text, at, loading }
    this.mode = "list"; // list | filter | reply

    this.filterInput = InputState.new({ placeholder: "Filter by space, tab, machine, or program…" });
    this.filterInput.on("change", (_e, cx) => {
      this.filter = this.filterInput.value();
      this.confirmKill = null;
      cx.notify();
    });
    this.filterInput.on("submit", (_e, cx) => {
      this.mode = "list";
      this.handle.focus();
      cx.notify();
    });

    this.replyInput = InputState.new({ placeholder: "Send message to selected agent (Enter to send, Esc to cancel)…" });
    this.replyInput.on("submit", (_e, cx) => {
      const text = this.replyInput.value().trim();
      const target = this.currentAgent();
      if (!text || !target) return;
      this.sendReply(target, text, cx);
    });

    this.handle.focus();
    cx.timer.after(50, () => this.handle.focus());
  }

  close() {
    closeOverlay(props().overlay);
  }

  filteredItems() {
    const q = this.filter.trim().toLowerCase();
    const spaceMap = new Map(spaces().map((s) => [s.id, s]));
    const allTerms = terminals().filter((t) => t.state === "live");
    const helperCounts = new Map();
    for (const t of allTerms) {
      if (t.parent) helperCounts.set(t.parent, (helperCounts.get(t.parent) ?? 0) + 1);
    }

    const list = agents()
      .map((a) => {
        const sp = spaceMap.get(a.space);
        const machine = a.address.includes("/") ? a.address.split("/")[0] : "local";
        return {
          agent: a,
          space: sp,
          machine,
          helpers: helperCounts.get(a.address) ?? 0,
        };
      })
      .filter((item) => {
        if (this.statusFilter !== "all" && item.agent.status !== this.statusFilter) return false;
        if (!q) return true;
        const hay = [
          item.agent.space_name,
          item.agent.tab_name,
          item.agent.program?.name,
          item.agent.title,
          item.machine,
          item.space?.branch,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        return hay.includes(q);
      });

    list.sort((a, b) => {
      if (a.agent.pinned !== b.agent.pinned) return a.agent.pinned ? -1 : 1;
      const rDiff = (RANK[b.agent.status] ?? 0) - (RANK[a.agent.status] ?? 0);
      if (rDiff !== 0) return rDiff;
      return (b.agent.seq ?? 0) - (a.agent.seq ?? 0);
    });
    return list;
  }

  rows(items) {
    const out = [];
    for (const sec of SECTIONS) {
      const group = items.filter((i) => i.agent.status === sec.key);
      if (!group.length) continue;
      out.push({ kind: "head", key: sec.key, label: sec.label, count: group.length });
      for (const item of group) out.push({ kind: "item", ...item });
    }
    return out;
  }

  currentAgent(items = this.filteredItems()) {
    if (!items.length) return null;
    const found = items.find((i) => i.agent.address === this.selected);
    return (found ?? items[0]).agent;
  }

  ensureSelection(items) {
    if (!items.length) {
      this.selected = null;
      return null;
    }
    if (!items.some((i) => i.agent.address === this.selected)) {
      this.selected = items[0].agent.address;
    }
    return this.selected;
  }

  move(delta, items, rows, cx) {
    if (!items.length) return;
    const ordered = rows.filter((r) => r.kind === "item").map((r) => r.agent.address);
    const idx = Math.max(0, ordered.indexOf(this.selected));
    const nextIdx = Math.max(0, Math.min(ordered.length - 1, idx + delta));
    this.selected = ordered[nextIdx];
    this.confirmKill = null;
    const rowIdx = rows.findIndex((r) => r.kind === "item" && r.agent.address === this.selected);
    if (rowIdx >= 0) this.scroll.scroll_to_item(rowIdx);
    this.loadTail(this.selected, true, cx);
    cx.notify();
  }

  loadTail(address, force, cx) {
    if (!address || checking()) return;
    const cached = this.tails.get(address);
    const now = Date.now();
    if (!force && cached && (cached.loading || now - cached.at < 4000)) return;

    // Fast path: attached view rows
    try {
      const view = terminalRows(address, 0, 0);
      if (view && view.total > 0) {
        const start = Math.max(0, view.total - 36);
        const slice = terminalRows(address, start, 36);
        if (slice?.rows?.length) {
          const text = slice.rows
            .map((r) => r.cells.map((c) => c.text || " ").join("").trimEnd())
            .join("\n")
            .trimEnd();
          this.tails.set(address, { text, at: now, loading: false });
          return;
        }
      }
    } catch {}

    this.tails.set(address, { text: cached?.text ?? "Loading…", at: now, loading: true });
    cx.spawn(async (cx) => {
      try {
        const res = await hc(["read", "--lines", "36", address]);
        const text = res.code === 0 ? res.stdout.trimEnd() : (res.stderr || "Unable to read terminal.");
        this.tails.set(address, { text: text || "(empty)", at: Date.now(), loading: false });
      } catch (err) {
        this.tails.set(address, { text: String(err), at: Date.now(), loading: false });
      }
      cx.notify();
    });
  }

  sendReply(agent, text, cx) {
    this.busyMsg = `Sending to ${agent.space_name}…`;
    this.replyInput.set_value?.("");
    this.mode = "list";
    this.handle.focus();
    cx.notify();
    cx.spawn(async (cx) => {
      try {
        const args = agent.status === "blocked" ? ["send", "--force", agent.address, text] : ["send", agent.address, text];
        const res = await hc(args);
        this.busyMsg = res.code === 0 ? `Sent to ${agent.space_name}` : (res.stderr || "Send failed");
        this.loadTail(agent.address, true, cx);
      } catch (err) {
        this.busyMsg = String(err);
      }
      cx.notify();
    });
  }

  sendEnter(agent, cx) {
    this.busyMsg = `Sending Enter to ${agent.space_name}…`;
    cx.notify();
    cx.spawn(async (cx) => {
      try {
        const res = await hc(["keys", agent.address, "enter"]);
        this.busyMsg = res.code === 0 ? `Approved ${agent.space_name}` : (res.stderr || "Failed");
        this.loadTail(agent.address, true, cx);
      } catch (err) {
        this.busyMsg = String(err);
      }
      cx.notify();
    });
  }

  jumpTo(agent) {
    if (!agent) return;
    this.close();
    run("agent.focus", { terminal: agent.address });
  }

  handleKey(e, items, rows, cx) {
    const key = e.keystroke?.key ?? e.key ?? "";
    const mods = e.keystroke?.modifiers ?? e.modifiers ?? {};
    if (this.mode !== "list") {
      if (key === "escape") {
        this.mode = "list";
        this.handle.focus();
        cx.notify();
      }
      return;
    }

    const current = this.currentAgent(items);
    if (key === "escape" || (key === "q" && !mods.control)) {
      this.close();
    } else if (key === "h" || key === "left") {
      const i = STATUS_ORDER.indexOf(this.statusFilter);
      this.statusFilter = STATUS_ORDER[Math.max(0, i - 1)];
      this.confirmKill = null;
      this.selected = null;
      this.scroll.scroll_to_item(0);
      cx.notify();
    } else if (key === "l" || key === "right") {
      const i = STATUS_ORDER.indexOf(this.statusFilter);
      this.statusFilter = STATUS_ORDER[Math.min(STATUS_ORDER.length - 1, i + 1)];
      this.confirmKill = null;
      this.selected = null;
      this.scroll.scroll_to_item(0);
      cx.notify();
    } else if (key === "j" || key === "down") {
      this.move(1, items, rows, cx);
    } else if (key === "k" || key === "up") {
      this.move(-1, items, rows, cx);
    } else if (key === "enter" && current) {
      this.jumpTo(current);
    } else if (key === "/") {
      this.mode = "filter";
      this.filterInput.focus();
      cx.notify();
    } else if (key === "0") {
      this.statusFilter = "all";
      cx.notify();
    } else if (key === "1") {
      this.statusFilter = "blocked";
      cx.notify();
    } else if (key === "2") {
      this.statusFilter = "done";
      cx.notify();
    } else if (key === "3") {
      this.statusFilter = "working";
      cx.notify();
    } else if (key === "4") {
      this.statusFilter = "idle";
      cx.notify();
    } else if (key === "r" && current) {
      this.mode = "reply";
      this.replyInput.focus();
      cx.notify();
    } else if (key === "y" && current) {
      this.sendEnter(current, cx);
    } else if (key === "p" && current) {
      run("terminal.pin", { terminal: current.address, pinned: !current.pinned });
      this.busyMsg = current.pinned ? `Unpinned ${current.space_name}` : `Pinned ${current.space_name}`;
      cx.notify();
    } else if (key === "s" && current) {
      run("tab.settle", { id: current.tab });
      this.busyMsg = `Settled ${current.space_name} / ${current.tab_name}`;
      cx.notify();
    } else if (key === "b" && current) {
      run("terminal.park", { terminal: current.address });
      this.busyMsg = `Parked ${current.space_name}`;
      cx.notify();
    } else if ((key === "x" || key === "d") && current) {
      if (this.confirmKill === current.address) {
        this.confirmKill = null;
        run("terminal.kill", { terminal: current.address });
        this.busyMsg = `Killed ${current.space_name}`;
      } else {
        this.confirmKill = current.address;
        this.busyMsg = `Press ${key} again to kill ${current.space_name}`;
      }
      cx.notify();
    } else if (key === "g" && current) {
      this.loadTail(current.address, true, cx);
      cx.notify();
    }
  }

  chip(t, id, label, active, onClick) {
    return h_flex()
      .id(id)
      .h(24)
      .px(8)
      .items_center()
      .rounded(6)
      .text_size(11.5)
      .cursor_pointer()
      .bg(active ? t.accent : t.surface)
      .text_color(active ? t.accent_foreground : t.muted)
      .hover((s) => s.bg(active ? t.accent : t.hover).text_color(active ? t.accent_foreground : t.foreground))
      .on_click(onClick)
      .child(label);
  }

  actionBtn(t, id, label, danger, onClick) {
    return h_flex()
      .id(id)
      .h(26)
      .px(9)
      .items_center()
      .rounded(6)
      .text_size(11.5)
      .cursor_pointer()
      .bg(danger ? t.blocked + "26" : t.surface)
      .text_color(danger ? t.blocked : t.foreground)
      .hover((s) => s.bg(danger ? t.blocked + "40" : t.hover))
      .on_click(onClick)
      .child(label);
  }

  render(cx) {
    const t = theme();
    const s = settings();
    const allAgents = agents();
    const items = this.filteredItems();
    const rows = this.rows(items);
    const selAddr = this.ensureSelection(items);
    const selItem = items.find((i) => i.agent.address === selAddr) ?? null;
    if (selAddr) this.loadTail(selAddr, false, cx);

    const counts = { all: allAgents.length, blocked: 0, done: 0, working: 0, idle: 0 };
    for (const a of allAgents) counts[a.status] = (counts[a.status] ?? 0) + 1;
    const now = Date.now();
    const tail = selAddr ? this.tails.get(selAddr)?.text ?? "Loading…" : "No matching agents.";

    return v_flex()
      .id("triage-root")
      .size_full()
      .bg(t.background)
      .text_color(t.foreground)
      .track_focus(this.handle)
      .on_key_down((e, cx) => this.handleKey(e, items, rows, cx))
      .child(
        // Top header + filter bar
        h_flex()
          .h(48)
          .px(14)
          .gap(10)
          .items_center()
          .border_b(1)
          .border_color(t.border)
          .bg(t.chrome)
          .child(div().text_size(14).font_semibold().child("Agent Triage"))
          .child(
            h_flex()
              .gap(4)
              .child(this.chip(t, "f-all", `All ${counts.all}`, this.statusFilter === "all", (_e, cx) => { this.statusFilter = "all"; cx.notify(); }))
              .child(this.chip(t, "f-blocked", `Needs you ${counts.blocked}`, this.statusFilter === "blocked", (_e, cx) => { this.statusFilter = "blocked"; cx.notify(); }))
              .child(this.chip(t, "f-done", `Done ${counts.done}`, this.statusFilter === "done", (_e, cx) => { this.statusFilter = "done"; cx.notify(); }))
              .child(this.chip(t, "f-working", `Working ${counts.working}`, this.statusFilter === "working", (_e, cx) => { this.statusFilter = "working"; cx.notify(); }))
              .child(this.chip(t, "f-idle", `Idle ${counts.idle}`, this.statusFilter === "idle", (_e, cx) => { this.statusFilter = "idle"; cx.notify(); }))
          )
          .child(
            h_flex()
              .flex_1()
              .h(30)
              .px(10)
              .items_center()
              .rounded(7)
              .bg(t.surface)
              .border(1)
              .border_color(this.mode === "filter" ? t.accent : t.border)
              .on_click((_e, cx) => { this.mode = "filter"; this.filterInput.focus(); cx.notify(); })
              .child(Input.new(this.filterInput))
          )
          .child(
            h_flex()
              .id("triage-close")
              .h(26)
              .px(8)
              .items_center()
              .rounded(6)
              .text_size(11.5)
              .text_color(t.dim)
              .hover((s) => s.bg(t.hover).text_color(t.foreground))
              .cursor_pointer()
              .on_click(() => this.close())
              .child("Esc")
          )
      )
      .child(
        // Main split: left list + right tail preview
        h_flex()
          .flex_1()
          .min_h(0)
          .child(
            v_flex()
              .w(380)
              .h_full()
              .border_r(1)
              .border_color(t.border)
              .bg(t.chrome)
              .child(
                v_flex()
                  .id("triage-list")
                  .flex_1()
                  .min_h(0)
                  .p(8)
                  .gap(2)
                  .overflow_y_scrollbar()
                  .track_scroll(this.scroll)
                  .children(
                    rows.length
                      ? rows.map((row) => {
                          if (row.kind === "head") {
                            return h_flex()
                              .id(`head-${row.key}`)
                              .h(26)
                              .px(8)
                              .mt(4)
                              .items_center()
                              .justify_between()
                              .text_size(11.5)
                              .font_semibold()
                              .text_color(t[row.key] ?? t.dim)
                              .child(row.label)
                              .child(String(row.count));
                          }
                          const { agent: a, machine, helpers } = row;
                          const isSel = a.address === selAddr;
                          const icon = appIcon(a.program, 15, t);
                          return h_flex()
                            .id(`row-${a.address}`)
                            .h(34)
                            .px(8)
                            .gap(8)
                            .items_center()
                            .rounded(7)
                            .cursor_pointer()
                            .when(isSel, (el) => el.bg(t.selected))
                            .hover((s) => s.bg(isSel ? t.selected : t.hover))
                            .on_click((_e, cx) => {
                              this.selected = a.address;
                              this.confirmKill = null;
                              this.loadTail(a.address, true, cx);
                              cx.notify();
                            })
                            .when(Boolean(icon), (el) => el.child(icon))
                            .child(
                              v_flex()
                                .flex_1()
                                .min_w(0)
                                .child(
                                  h_flex()
                                    .gap(5)
                                    .items_center()
                                    .when(a.pinned, (el) => el.child(div().text_size(10).text_color(t.accent).child("★")))
                                    .child(div().truncate().text_size(12.5).font_medium().child(a.space_name || a.tab_name))
                                    .when(helpers > 0, (el) => el.child(div().text_size(10.5).text_color(t.dim).child(`+${helpers}`)))
                                )
                                .child(
                                  div()
                                    .truncate()
                                    .text_size(11)
                                    .text_color(t.dim)
                                    .child(`${machine} · ${a.tab_name}${a.since ? " · " + age(now - a.since) : ""}`)
                                )
                            )
                            .child(div().size(8).rounded_full().bg(t[a.status] ?? t.dim));
                        })
                      : [div().p(16).text_size(12.5).text_color(t.dim).child("No agents match.")]
                  )
              )
          )
          .child(
            // Right preview + quick actions
            v_flex()
              .flex_1()
              .min_w(0)
              .h_full()
              .bg(t.background)
              .when(Boolean(selItem), (el) =>
                el
                  .child(
                    h_flex()
                      .h(46)
                      .px(14)
                      .gap(8)
                      .items_center()
                      .justify_between()
                      .border_b(1)
                      .border_color(t.border)
                      .child(
                        v_flex()
                          .min_w(0)
                          .child(
                            h_flex()
                              .gap(8)
                              .items_center()
                              .child(div().text_size(13).font_semibold().truncate().child(`${selItem.agent.space_name} / ${selItem.agent.tab_name}`))
                              .child(div().px(6).py(1).rounded(4).text_size(10.5).bg(t.surface).text_color(t.dim).child(selItem.machine))
                              .when(Boolean(selItem.space?.branch), (b) => b.child(div().text_size(11).text_color(t.dim).child(selItem.space.branch)))
                          )
                          .child(div().text_size(11).text_color(t.dim).truncate().child(selItem.agent.title || selItem.agent.program?.name || selItem.agent.address))
                      )
                      .child(
                        h_flex()
                          .gap(6)
                          .child(this.actionBtn(t, "act-jump", "Jump (Enter)", false, () => this.jumpTo(selItem.agent)))
                          .when(selItem.agent.status === "blocked", (b) =>
                            b.child(this.actionBtn(t, "act-approve", "Approve (y)", false, (_e, cx) => this.sendEnter(selItem.agent, cx)))
                          )
                          .child(this.actionBtn(t, "act-pin", selItem.agent.pinned ? "Unpin (p)" : "Pin (p)", false, (_e, cx) => {
                            run("terminal.pin", { terminal: selItem.agent.address, pinned: !selItem.agent.pinned });
                            cx.notify();
                          }))
                          .child(this.actionBtn(t, "act-settle", "Settle (s)", false, (_e, cx) => {
                            run("tab.settle", { id: selItem.agent.tab });
                            cx.notify();
                          }))
                          .child(this.actionBtn(t, "act-park", "Park (b)", false, (_e, cx) => {
                            run("terminal.park", { terminal: selItem.agent.address });
                            cx.notify();
                          }))
                          .child(this.actionBtn(t, "act-kill", this.confirmKill === selItem.agent.address ? "Confirm Kill (x)" : "Kill (x)", true, (_e, cx) => {
                            if (this.confirmKill === selItem.agent.address) {
                              this.confirmKill = null;
                              run("terminal.kill", { terminal: selItem.agent.address });
                            } else {
                              this.confirmKill = selItem.agent.address;
                            }
                            cx.notify();
                          }))
                      )
                  )
                  .child(
                    v_flex()
                      .id("triage-tail")
                      .flex_1()
                      .min_h(0)
                      .p(14)
                      .overflow_y_scrollbar()
                      .font_family(s.font_family || "JetBrainsMono Nerd Font")
                      .text_size(12)
                      .line_height("18px")
                      .text_color(t.foreground)
                      .child(tail)
                  )
                  .child(
                    h_flex()
                      .h(44)
                      .px(14)
                      .gap(8)
                      .items_center()
                      .border_t(1)
                      .border_color(t.border)
                      .bg(t.chrome)
                      .child(
                        h_flex()
                          .flex_1()
                          .h(30)
                          .px(10)
                          .items_center()
                          .rounded(7)
                          .bg(t.surface)
                          .border(1)
                          .border_color(this.mode === "reply" ? t.accent : t.border)
                          .on_click((_e, cx) => { this.mode = "reply"; this.replyInput.focus(); cx.notify(); })
                          .child(Input.new(this.replyInput))
                      )
                      .child(
                        this.actionBtn(t, "act-send", "Send (r)", false, (_e, cx) => {
                          const txt = this.replyInput.value().trim();
                          if (txt) this.sendReply(selItem.agent, txt, cx);
                          else { this.mode = "reply"; this.replyInput.focus(); cx.notify(); }
                        })
                      )
                  )
              )
          )
      )
      .child(
        // Footer hints
        h_flex()
          .h(28)
          .px(14)
          .items_center()
          .justify_between()
          .border_t(1)
          .border_color(t.border)
          .bg(t.chrome)
          .text_size(11)
          .text_color(t.dim)
          .child("h/l status · j/k move · / filter · 0-4 · Enter jump & close · r reply · y approve · p pin · s settle · b park · xx kill · g refresh")
          .child(this.busyMsg ?? "")
      );
  }
}
