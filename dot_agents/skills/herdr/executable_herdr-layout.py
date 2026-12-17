#!/usr/bin/env python3
"""herdr-layout: manage what Enric sees in hc-tui (spaces, tabs, splits) safely.

The helper of the herdr skill: replaces layout-split.py and focus.py.

hc-tui builds its view per machine from:
  1. that machine's hc document "herdr-app": spaces[] > tabs[] > root tree
     (row/column nodes, block leaves {"content": {"terminal": "t7"}}),
  2. then the labels herdr.space / herdr.tab of terminals the document doesn't list
     (herdr.space = an app space id "sp..." joins that space; herdr.tab = a tab id
     joins that tab, any other text opens a tab with that name),
  3. then the cwd. A child started with `hc run --bg` and no herdr.space label is a
     hidden "worker": it has no tab, only a nested agent row.
hc-tui keeps its own overrides (renames, tab order, split sizes) in the "hc-tui"
document; this tool never writes that one.

Two ways to place, picked per target:
  - labels (new spaces, and spaces that are already label spaces): set readable
    herdr.space=<name> herdr.tab=<name>; no document write, nothing can go stale,
    and a successor started with the same labels lands in the same place.
  - document (spaces that live in "herdr-app", e.g. made by herdr-app): a versioned
    doc.set (re-read and re-apply on conflict), mirrored in id labels.
It refuses to drop live terminals, refuses a new space whose name a document space
already has (hc-tui would show two), and with --dry-run prints the change instead.

Commands (T = t7, a name, or machine/t7; S = a space name or id; default T = you):
  ls [--all]                         the layout with each terminal's state; stale leaves and
                                     live terminals with no tab are flagged
  where T                            space / tab of T
  run  [PLACE] [--name N] [--cwd D] [--die-with-parent] -- CMD...
                                     start CMD (hc run --bg --outlive-parent) and place it
  place T [PLACE]                    move an existing terminal
       PLACE: --tab NAME [--space S | --new-space NAME]   (default: a new tab in your
              space; a tab that has that name gets a split)
              or --split T2 [--dir right|down]   (--dir only in document spaces)
  rename-tab T NAME | rename-space T NAME   (T: any terminal in that tab/space)
  rm-tab T | rm-space S              remove from the layout; refuses while a live terminal is in it
                                     (--drop-live: remove it anyway; never kills anything)
  repair [--swap OLD=NEW] [--finished]
                                     replace dead leaves with their live successor (same labels,
                                     or --swap), prune removed ones (and finished ones with
                                     --finished), then empty tabs/spaces
  focus T | --space S [--tab NAME]   ask connected hc-tui viewers to show it (needs hc-tui with
                                     followcat/hc-tui#159; a no-op before). From a machine Enric's
                                     hc-tui does not connect to, add --via <that machine>.
Global: --on MACHINE (another machine's layout), --via MACHINE, --dry-run, --json (ls/where).
"""
import argparse, difflib, json, os, subprocess, sys, time, uuid

DOC = "herdr-app"
FOCUS_DOC = "hc-tui-focus"


class Hc:
    """A JSON-RPC session over `hc connect`."""

    def __init__(self):
        self.p = subprocess.Popen(["hc", "connect", "--json"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.n = 0

    def call(self, method, **params):
        self.n += 1
        params = {k: v for k, v in params.items() if v is not None}
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}) + "\n")
        self.p.stdin.flush()
        while True:
            line = self.p.stdout.readline()
            if not line:
                sys.exit(f"hc connect closed during {method}")
            msg = json.loads(line)
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg["result"]


def hexid(prefix):
    return prefix + uuid.uuid4().hex


# ---------- the document tree ----------

def leaves(node):
    """Every block leaf under node, in order."""
    if node.get("type") == "block":
        return [node]
    out = []
    for c in node.get("children", []):
        out += leaves(c)
    for f in node.get("floating", []) or []:
        out += leaves(f)
    return out


def term_of(block):
    return (block.get("content") or {}).get("terminal")


def find(node, term):
    """(parent, index) of the block showing `term`, or None."""
    for i, c in enumerate(node.get("children", [])):
        if c.get("type") == "block" and term_of(c) == term:
            return node, i
        if c.get("type") != "block":
            r = find(c, term)
            if r:
                return r
    return None


def prune(node):
    """Collapse nodes left with no children; returns False when node is empty."""
    kept = []
    for c in node.get("children", []):
        if c.get("type") == "block" or prune(c):
            kept.append(c)
    node["children"] = kept
    return bool(kept)


def drop_term(layout, term):
    """Remove term's leaf wherever it is; drop tabs left empty (spaces are kept)."""
    for sp in layout["spaces"]:
        for tab in sp["tabs"]:
            hit = find(tab["root"], term)
            if hit:
                hit[0]["children"].pop(hit[1])
                prune(tab["root"])
        sp["tabs"] = [t for t in sp["tabs"] if leaves(t["root"])]


def locate(layout, term):
    """(space, tab) holding term, or (None, None)."""
    for sp in layout["spaces"]:
        for tab in sp["tabs"]:
            if find(tab["root"], term):
                return sp, tab
    return None, None


def block(term, weight=None):
    b = {"type": "block", "id": hexid("p"), "content": {"terminal": term}}
    if weight is not None:
        b["size"] = {"weight": weight}
    return b


def new_tab(name, term):
    tid = hexid("tb")
    return {"id": tid, "name": name, "root": {"type": "row", "id": tid, "children": [block(term, 1.0)]}}


def space_by(layout, key):
    for sp in layout["spaces"]:
        if key in (sp["id"], sp.get("name")) or (not sp.get("name") and os.path.basename(sp.get("folder", "").rstrip("/")) == key):
            return sp
    return None


def space_label(sp):
    return sp.get("name") or os.path.basename(sp.get("folder", "").rstrip("/")) or sp["id"][:10]


def is_app_id(v, prefix):
    v = v or ""
    return v.startswith(prefix) and len(v) == len(prefix) + 32


def label_place(t):
    """(space, tab) a terminal's readable labels give it, or None (no label, or app ids)."""
    lb = (t or {}).get("labels") or {}
    sp = lb.get("herdr.space")
    if not sp or is_app_id(sp, "sp") or (len(sp) == 32 and all(c in "0123456789abcdef" for c in sp)):
        return None
    return sp, lb.get("herdr.tab") or ""


# ---------- terminals ----------

class Terms:
    """Live and finished terminals of one machine, keyed by bare address."""

    def __init__(self, hc, machine):
        self.machine = machine
        self.by = {}
        self.every = {}  # full address -> facts, every machine this core lists
        for t in hc.call("terminal.list", all=True)["terminals"]:
            self.every[t["address"]] = t
            m, _, bare = t["address"].rpartition("/")
            if (m or None) == machine:
                self.by[bare] = t
                if t.get("name"):
                    self.by.setdefault(t["name"], t)

    def state(self, term):
        if term and "/" in term:
            # A pane of another machine's terminal: judge it by its full address as this
            # layout's own core names it; if that core can't see it, don't guess.
            full = term if self.machine is None else None
            t = self.every.get(full) if full else None
            if not t:
                return "unknown"
            return "live" if t.get("state") == "live" else "finished"
        t = self.by.get(term)
        if not t:
            return "missing"
        return "live" if t.get("state") == "live" else "finished"

    def bare(self, ref):
        """t7 / name / machine/t7 -> bare address on this machine."""
        ref = ref.rpartition("/")[2] if "/" in ref else ref
        t = self.by.get(ref)
        return t["address"].rpartition("/")[2] if t else ref

    def full(self, bare):
        return f"{self.machine}/{bare}" if self.machine else bare

    def live(self):
        """Live terminals, once each, as (bare address, facts)."""
        return [(k, t) for k, t in self.by.items() if k == t["address"].rpartition("/")[2] and t.get("state") == "live"]

    def label_spaces(self, placed=()):
        """{space: {tab: [bare, ...]}} for live terminals placed by readable labels, not by the doc."""
        out = {}
        for k, t in self.live():
            lp = label_place(t)
            if lp and k not in placed:
                out.setdefault(lp[0], {}).setdefault(lp[1], []).append(k)
        return out


# ---------- applying changes ----------

def render(layout, terms):
    lines = []
    for sp in layout["spaces"]:
        lines.append(f"space {space_label(sp)!r}  [{sp['id'][:10]}]")
        for tab in sp["tabs"]:
            lines.append(f"  tab {tab.get('name') or '(unnamed)'!r}")
            for b in leaves(tab["root"]):
                t = term_of(b)
                info = (terms.by.get(t) or terms.every.get(t) or {}) if terms else {}
                st = terms.state(t) if terms else "?"
                flag = "" if st in ("live", "unknown") else "   <- stale"
                lines.append(f"    {t:<6} {info.get('name') or '':<20} {st}{flag}")
    return lines


def update(hc, on, edit, dry, terms=None):
    """Apply edit(layout) with a versioned doc.set; re-read and re-apply on conflict."""
    for _ in range(8):
        got = hc.call("doc.get", name=DOC, on=on)
        layout = got["value"] or {"spaces": []}
        before = render(json.loads(json.dumps(layout)), terms)
        err = edit(layout)
        if err:
            sys.exit(err)
        after = render(layout, terms)
        if dry:
            print("\n".join(difflib.unified_diff(before, after, "layout now", "layout after", lineterm="", n=99)) or "no change")
            return layout
        try:
            hc.call("doc.set", name=DOC, on=on, value=layout, version=got["version"])
            return layout
        except RuntimeError as e:
            if "conflict" not in str(e):
                raise
            time.sleep(0.1)
    sys.exit("layout kept changing; gave up")


def label(hc, terms, term, sp, tab, dry):
    """Mirror the placement in labels, so hc-tui still groups the terminal if the doc loses it."""
    if dry:
        return
    hc.call("terminal.label", terminal=terms.full(term), labels={"herdr.space": sp["id"], "herdr.tab": tab["id"]})


def placement_edit(a, term, me, made):
    """Build the edit for --tab/--space/--new-space/--split."""

    def edit(layout):
        if a.split:
            other = a.split
            drop_term(layout, term)
            sp, tab = locate(layout, other)
            if not tab:
                return f"{other} is not in this layout"
            kind = "row" if a.dir == "right" else "column"
            parent, i = find(tab["root"], other)
            target = parent["children"][i]
            if parent["type"] == kind:
                w = (target.get("size") or {}).get("weight", 1.0) / 2
                target["size"] = {"weight": w}
                parent["children"].insert(i + 1, block(term, w))
            else:
                size = target.pop("size", None)
                target["size"] = {"weight": 0.5}
                wrap = {"type": kind, "id": hexid("n"), "children": [target, block(term, 0.5)]}
                if size:
                    wrap["size"] = size
                parent["children"][i] = wrap
            made.update(sp=sp, tab=tab)
            return None
        name = a.tab or a.name or term
        if a.new_space:
            if space_by(layout, a.new_space):
                return f"a space named {a.new_space!r} exists; use --space"
            drop_term(layout, term)
            sp = {"id": hexid("sp"), "name": a.new_space, "folder": os.path.expanduser(a.folder or a.cwd or "~"), "tabs": []}
            layout["spaces"].append(sp)
        else:
            if a.space:
                sp = space_by(layout, a.space)
                if not sp:
                    return f"no space {a.space!r} (ls to list, or --new-space)"
            else:
                sp, _ = locate(layout, me)
                if not sp:
                    return f"{me} is not in this layout; give --space or --new-space"
            drop_term(layout, term)
        existing = [t for t in sp["tabs"] if t.get("name") == name]
        if existing:
            tab = existing[0]  # same name: join that tab as a split
            tab["root"].setdefault("children", []).append(block(term, 1.0))
        else:
            tab = new_tab(name, term)
            sp["tabs"].append(tab)
        made.update(sp=sp, tab=tab)
        return None

    return edit


# ---------- commands ----------

def cmd_ls(hc, a, terms):
    got = hc.call("doc.get", name=DOC, on=a.on)
    layout = got["value"] or {"spaces": []}
    placed = {term_of(b) for sp in layout["spaces"] for t in sp["tabs"] for b in leaves(t["root"])}
    loose = [t for k, t in terms.by.items() if k == t["address"].rpartition("/")[2] and t.get("state") == "live" and k not in placed]
    if a.json:
        print(json.dumps({"version": got["version"], "layout": layout, "unplaced": loose}, indent=1))
        return
    lines = render(layout, terms)
    if not a.all:  # hide spaces whose terminals are all gone: hc-tui doesn't show them either
        out, cur = [], []
        for ln in lines + ["space END"]:
            if ln.startswith("space ") and cur:
                if any(l.rstrip().endswith("live") for l in cur):
                    out += cur
                cur = []
            cur.append(ln)
        lines = out
    ls_ = terms.label_spaces(placed)
    for sp, tabs in ls_.items():
        lines.append(f"space {sp!r}  [labels]")
        for tab, ks in tabs.items():
            lines.append(f"  tab {tab or '(unnamed)'!r}")
            lines += [f"    {k:<6} {terms.by[k].get('name') or '':<20} live" for k in ks]
    print("\n".join(lines) or "(empty layout)")
    for t in loose:
        if label_place(t):
            continue
        lb = t.get("labels") or {}
        how = "hidden worker of " + t["parent"] if t.get("parent") and "herdr.space" not in lb else f"by labels {lb.get('herdr.space', '-')[:10]}/{lb.get('herdr.tab', '-')}"
        print(f"not in layout: {t['address']} {t.get('name') or ''}  ({how})")


def cmd_where(hc, a, terms):
    term = terms.bare(a.term or os.environ.get("HC_TERMINAL_ID", ""))
    layout = hc.call("doc.get", name=DOC, on=a.on)["value"] or {"spaces": []}
    sp, tab = locate(layout, term)
    if a.json:
        print(json.dumps({"terminal": term, "space": sp and {"id": sp["id"], "name": space_label(sp)}, "tab": tab and {"id": tab["id"], "name": tab.get("name")}}))
    elif sp:
        print(f"{space_label(sp)} / {tab.get('name') or '(unnamed tab)'}")
    elif label_place(terms.by.get(term)):
        print("%s / %s  (labels)" % label_place(terms.by.get(term)))
    else:
        sys.exit(f"{term} is not in the layout")


def labels_target(hc, a, terms, term, me):
    """The (space, tab) to label term with when the target is not a doc space; None for doc mode."""
    layout = hc.call("doc.get", name=DOC, on=a.on)["value"] or {"spaces": []}
    tab = a.tab or a.name or term
    if a.split:
        if locate(layout, a.split)[1]:
            return None
        lp = label_place(terms.by.get(a.split))
        if not lp:
            sys.exit(f"{a.split} is in no space or tab")
        print("note: a labelled tab arranges its panes itself; --dir is ignored", file=sys.stderr)
        return lp
    if a.new_space:
        if space_by(layout, a.new_space):
            sys.exit(f"a space named {a.new_space!r} exists in the layout document; use --space {a.new_space!r}")
        return a.new_space, tab
    if a.space:
        return None if space_by(layout, a.space) else (a.space, tab)
    if locate(layout, me)[1]:
        return None
    lp = label_place(terms.by.get(me))
    if not lp:
        sys.exit(f"{me} has no space; give --space or --new-space")
    return lp[0], tab


def cmd_place(hc, a, terms, term, me):
    if terms.state(term) != "live" and not a.dry_run:
        sys.exit(f"{term} is {terms.state(term)}")
    lt = labels_target(hc, a, terms, term, me)
    if lt:
        # Labels alone: hc-tui shows it there, a successor with the same labels lands in
        # the same place, and nothing can go stale. Take it out of the doc if it is there.
        update(hc, a.on, lambda layout: drop_term(layout, term), a.dry_run, terms)
        if a.dry_run:
            print(f"would label {term}: herdr.space={lt[0]} herdr.tab={lt[1]}")
            return
        hc.call("terminal.label", terminal=terms.full(term), labels={"herdr.space": lt[0], "herdr.tab": lt[1]})
        print(f"{terms.full(term)} -> {lt[0]} / {lt[1]}  (labels)")
        if a.focus:
            time.sleep(0.5)
            request_focus(hc, {"terminal": terms.full(term)})
        return
    made = {}
    update(hc, a.on, placement_edit(a, term, me, made), a.dry_run, terms)
    if made:
        label(hc, terms, term, made["sp"], made["tab"], a.dry_run)
        if not a.dry_run:
            print(f"{terms.full(term)} -> {space_label(made['sp'])} / {made['tab'].get('name')}")
    if a.focus and not a.dry_run:
        time.sleep(0.5)  # let hc-tui take in the layout first
        request_focus(hc, {"terminal": terms.full(term)})


def cmd_run(hc, a, me):
    cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not cmd:
        sys.exit("run needs a command after --")
    labels_target(hc, a, Terms(hc, a.on), a.name or "new", me)  # refuse a bad placement before starting anything
    if a.dry_run:
        print("would run:", " ".join(cmd))
        return
    run = ["hc", "run", "--bg", "--json"]
    if not a.die_with_parent:
        run.append("--outlive-parent")  # a coordinator restart must not take its agents down
    for flag, val in (("--name", a.name), ("--cwd", a.cwd and os.path.expanduser(a.cwd)), ("--on", a.on)):
        if val:
            run += [flag, val]
    out = subprocess.run(run + cmd, capture_output=True, text=True)
    if out.returncode:
        sys.exit(out.stderr.strip() or out.stdout.strip())
    term = json.loads(out.stdout.strip().splitlines()[-1])["address"].rpartition("/")[2]
    terms = Terms(hc, a.on)
    cmd_place(hc, a, terms, term, me)


def cmd_rename(hc, a, terms, what):
    term = terms.bare(a.term)
    layout = hc.call("doc.get", name=DOC, on=a.on)["value"] or {"spaces": []}
    lp = label_place(terms.by.get(term))
    if not locate(layout, term)[1] and lp:
        key = "herdr.space" if what == "space" else "herdr.tab"
        mates = [k for k, t in terms.live() if label_place(t) and (label_place(t) == lp if what == "tab" else label_place(t)[0] == lp[0])]
        for k in mates:
            if a.dry_run:
                print(f"would label {k}: {key}={a.new_name}")
            else:
                hc.call("terminal.label", terminal=terms.full(k), labels={key: a.new_name})
        return

    def edit(layout):
        sp, tab = locate(layout, term)
        if not sp:
            return f"{term} is not in this layout"
        (tab if what == "tab" else sp)["name"] = a.new_name

    update(hc, a.on, edit, a.dry_run, terms)
    if what == "tab":
        shadow(hc, a.on)


def shadow(hc, on):
    """hc-tui's own rename (stored in its "hc-tui" doc) wins over ours: say so."""
    own = hc.call("doc.get", name="hc-tui", on=on)["value"] or {}
    if any((v or {}).get("name") for v in (own.get("tabs") or {}).values()):
        print("note: hc-tui has its own tab renames; a tab Enric renamed in hc-tui keeps his name", file=sys.stderr)


def cmd_rm(hc, a, terms, what):
    def edit(layout):
        if what == "space":
            sp = space_by(layout, a.target)
            if not sp:
                if a.target in terms.label_spaces():
                    return f"{a.target!r} is a label space: it goes away when its terminals end (ask Enric, then hc kill/rm them)"
                return f"no space {a.target!r}"
            gone = [sp]
            terms_in = [term_of(b) for t in sp["tabs"] for b in leaves(t["root"])]
        else:
            t = terms.bare(a.target)
            sp, tab = locate(layout, t)
            if not tab:
                return f"{t} is not in this layout"
            terms_in = [term_of(b) for b in leaves(tab["root"])]
        live = [t for t in terms_in if terms.state(t) in ("live", "unknown")]
        if live and not a.drop_live:
            names = ", ".join(f"{t} ({(terms.by.get(t) or terms.every.get(t) or {}).get('name') or ''})" for t in live)
            return f"refusing: live terminals in it: {names}. Ask Enric, stop them (hc kill/rm), or --drop-live"
        if what == "space":
            layout["spaces"] = [s for s in layout["spaces"] if s is not gone[0]]
        else:
            sp["tabs"] = [x for x in sp["tabs"] if x is not tab]

    update(hc, a.on, edit, a.dry_run, terms)


def cmd_repair(hc, a, terms):
    swaps = dict(s.split("=", 1) for s in a.swap or [])
    report = []
    if a.on and not any(t.get("state") == "live" for t in terms.by.values()):
        # An unreachable machine lists no terminals: everything would look dead.
        sys.exit(f"no live terminals listed on {a.on}; is it connected (hc machine ls)? not repairing")

    def edit(layout):
        report.clear()
        placed = {term_of(b) for sp in layout["spaces"] for t in sp["tabs"] for b in leaves(t["root"])}
        loose = {k: t for k, t in terms.by.items() if k == t["address"].rpartition("/")[2] and t.get("state") == "live" and k not in placed}
        for sp in layout["spaces"]:
            for tab in sp["tabs"]:
                for b in leaves(tab["root"]):
                    old = term_of(b)
                    if terms.state(old) == "live":
                        continue
                    new = terms.bare(swaps[old]) if old in swaps else None
                    if not new:  # a live terminal labelled into this very tab, not shown anywhere yet
                        new = next((k for k, t in loose.items() if (t.get("labels") or {}).get("herdr.space") == sp["id"] and (t.get("labels") or {}).get("herdr.tab") == tab["id"]), None)
                    if new and new in loose:
                        b["content"]["terminal"] = new
                        loose.pop(new)
                        report.append(f"{space_label(sp)} / {tab.get('name')}: {old} -> {new}")
                    elif terms.state(old) == "missing" or (a.finished and terms.state(old) == "finished"):
                        b["content"]["terminal"] = None
                        report.append(f"{space_label(sp)} / {tab.get('name')}: drop {old} ({terms.state(old)})")
                    else:  # finished but not removed: its output is still readable, keep it
                        report.append(f"{space_label(sp)} / {tab.get('name')}: keep finished {old} (hc rm it, or --finished)")
                for parent in [tab["root"]] + [n for n in walk(tab["root"])]:
                    parent["children"] = [c for c in parent.get("children", []) if c.get("type") != "block" or term_of(c)]
                prune(tab["root"])
            emptied = [t.get("name") for t in sp["tabs"] if not leaves(t["root"])]
            report.extend([f"{space_label(sp)}: drop empty tab {n!r}" for n in emptied])
            sp["tabs"] = [t for t in sp["tabs"] if leaves(t["root"])]
        for sp in [s for s in layout["spaces"] if not s["tabs"]]:
            report.append(f"drop empty space {space_label(sp)!r}")
        layout["spaces"] = [s for s in layout["spaces"] if s["tabs"]]

    update(hc, a.on, edit, a.dry_run, terms)
    print("\n".join(report) or "nothing stale")


def walk(node):
    for c in node.get("children", []):
        if c.get("type") != "block":
            yield c
            yield from walk(c)


VIA = None  # the core Enric's hc-tui connects to, when it isn't this one (--via)


def request_focus(hc, target):
    """Write one focus request on the viewer's core; every hc-tui connected there follows."""
    rid = uuid.uuid4().hex
    if VIA and "/" not in target.get("terminal", "/") :
        # The viewer names this core's terminals <this machine>/tN.
        target["terminal"] = f'{hc.call("server.status")["core"]["name"]}/{target["terminal"]}'
    if VIA and "space" in target and "machine" not in target:
        target["machine"] = hc.call("server.status")["core"]["name"]
    for _ in range(5):
        version = hc.call("doc.get", name=FOCUS_DOC, on=VIA)["version"]
        try:
            hc.call("doc.set", name=FOCUS_DOC, on=VIA, version=version, value={"schema": 1, "id": rid, "target": target})
            return rid
        except RuntimeError as e:
            if "conflict" not in str(e):
                raise
    sys.exit("hc-tui-focus kept changing; gave up")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--on", help="another machine's layout (as `hc machine ls` names it)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--via", default=os.environ.get("HERDR_VIEWER"), help="focus: the machine whose core Enric's hc-tui connects to, when you run elsewhere (default $HERDR_VIEWER)")
    sub = ap.add_subparsers(dest="cmd_name", required=True)

    def placing(p):
        p.add_argument("--tab", help="tab name (a tab with that name gets a split)")
        p.add_argument("--space", help="existing space, by name or id (default: yours)")
        p.add_argument("--new-space", metavar="NAME")
        p.add_argument("--folder")
        p.add_argument("--split", metavar="T2", help="split beside T2 instead of a tab")
        p.add_argument("--dir", choices=["right", "down"], default="right")
        p.add_argument("--focus", action="store_true")

    p = sub.add_parser("ls"); p.add_argument("--all", action="store_true"); p.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    p = sub.add_parser("where"); p.add_argument("term", nargs="?"); p.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    p = sub.add_parser("run"); placing(p)
    p.add_argument("--name"); p.add_argument("--cwd"); p.add_argument("--die-with-parent", action="store_true")
    p.add_argument("cmd", nargs=argparse.REMAINDER)
    p = sub.add_parser("place"); p.add_argument("term"); placing(p)
    p.set_defaults(name=None, cwd=None)
    for w in ("tab", "space"):
        p = sub.add_parser(f"rename-{w}"); p.add_argument("term"); p.add_argument("new_name")
        p = sub.add_parser(f"rm-{w}"); p.add_argument("target"); p.add_argument("--drop-live", action="store_true")
    p = sub.add_parser("repair"); p.add_argument("--swap", action="append", metavar="OLD=NEW")
    p.add_argument("--finished", action="store_true", help="also drop finished terminals not yet removed")
    p = sub.add_parser("focus"); p.add_argument("term", nargs="?"); p.add_argument("--space"); p.add_argument("--tab")
    a = ap.parse_args()

    me = os.environ.get("HC_TERMINAL_ID")
    global VIA
    VIA = a.via
    hc = Hc()
    terms = Terms(hc, a.on)
    if getattr(a, "split", None):
        a.split = terms.bare(a.split)
    c = a.cmd_name
    if c == "ls":
        cmd_ls(hc, a, terms)
    elif c == "where":
        cmd_where(hc, a, terms)
    elif c == "run":
        cmd_run(hc, a, me)
    elif c == "place":
        cmd_place(hc, a, terms, terms.bare(a.term), me)
    elif c.startswith("rename-"):
        cmd_rename(hc, a, terms, c.split("-")[1])
    elif c.startswith("rm-"):
        cmd_rm(hc, a, terms, c.split("-")[1])
    elif c == "repair":
        cmd_repair(hc, a, terms)
    elif c == "focus":
        target = {"terminal": terms.full(terms.bare(a.term))} if a.term else {k: v for k, v in (("space", a.space), ("tab", a.tab)) if v}
        if not target:
            ap.error("focus needs a terminal or --space")
        print(request_focus(hc, target))


if __name__ == "__main__":
    main()
