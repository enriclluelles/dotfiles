#!/usr/bin/env python3
"""Place a terminal in hc-tui's layout (the Herdr terminal UI on hc), and optionally focus it.

hc-tui reads its layout from the hc document "herdr-app": spaces > tabs > a tree of
"row" (side by side) and "column" (stacked) nodes whose leaves are blocks
{"type": "block", "content": {"terminal": "t5p"}, "size": {"weight": 0.5}}.
hc-tui redraws when the document changes, so placing a pane = editing that tree.
A terminal started with `hc run --bg` is not in the layout (so not visible) until placed.

Usage:
  layout-split.py [--beside T] [--dir right|down] [--name N] [--cwd DIR] -- CMD [ARGS...]
  layout-split.py --move T2 [--beside T] [--dir right|down]   # split beside T
  layout-split.py --move T2 --new-tab NAME [--beside T]        # new tab in T's space
  layout-split.py --move T2 --new-space NAME [--folder DIR] [--name TAB]
  layout-split.py --beside T --name-tab NAME                   # rename T's tab only

Without --move, a new terminal runs CMD (default: a login shell) and is placed the same way.
--beside defaults to $HC_TERMINAL_ID (the caller's own pane).
--focus then asks hc-tui to show it (see focus.py; a no-op on hc-tui without
external focus requests, followcat/hc-tui#157).
Prints the placed terminal's address.
"""
import argparse, json, os, subprocess, sys, time, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from focus import Hc, request_focus  # noqa: E402

DOC = "herdr-app"


def find(node, term, parent=None):
    """Return (parent, index) of the block showing terminal `term`."""
    for i, c in enumerate(node.get("children", [])):
        if c["type"] == "block" and c.get("content", {}).get("terminal") == term:
            return node, i
        if c["type"] != "block":
            r = find(c, term, c)
            if r:
                return r
    return None


def new_block(term, weight=None):
    b = {"type": "block", "id": "p" + uuid.uuid4().hex, "content": {"terminal": term}}
    if weight is not None:
        b["size"] = {"weight": weight}
    return b


def new_tab(name, term):
    tab_id = "tb" + uuid.uuid4().hex
    return {"id": tab_id, "name": name, "root": {"type": "row", "id": tab_id, "children": [new_block(term, 1.0)]}}


def tabs_holding(layout, term):
    return [(sp, t) for sp in layout["spaces"] for t in sp["tabs"] if find(t["root"], term)]


def remove(layout, term):
    """Take `term` out of wherever it is shown; drop tabs left empty."""
    for sp in layout["spaces"]:
        keep = []
        for tab in sp["tabs"]:
            hit = find(tab["root"], term)
            if hit:
                hit[0]["children"].pop(hit[1])
            if tab["root"].get("children"):
                keep.append(tab)
        sp["tabs"] = keep


def split(layout, beside, term, direction):
    kind = "row" if direction == "right" else "column"
    remove(layout, term)  # in case a client already gave it a tab
    hits = tabs_holding(layout, beside)
    if not hits:
        return f"{beside} is not in any layout tab"
    parent, i = find(hits[0][1]["root"], beside)
    target = parent["children"][i]
    if parent["type"] == kind:
        w = (target.get("size") or {}).get("weight", 1.0) / 2
        target["size"] = {"weight": w}
        parent["children"].insert(i + 1, new_block(term, w))
    else:
        size = target.pop("size", None)
        target["size"] = {"weight": 0.5}
        wrap = {"type": kind, "id": "n" + uuid.uuid4().hex, "children": [target, new_block(term, 0.5)]}
        if size:
            wrap["size"] = size
        parent["children"][i] = wrap


def into_new_tab(layout, beside, term, name):
    remove(layout, term)
    hits = tabs_holding(layout, beside)
    if not hits:
        return f"{beside} is not in any layout tab"
    hits[0][0]["tabs"].append(new_tab(name, term))


def into_new_space(layout, term, name, folder, tab_name):
    remove(layout, term)
    layout["spaces"].append({"id": "sp" + uuid.uuid4().hex, "name": name, "folder": folder, "tabs": [new_tab(tab_name, term)]})


def rename_tab(layout, beside, name):
    hits = tabs_holding(layout, beside)
    if not hits:
        return f"{beside} is not in any layout tab"
    hits[0][1]["name"] = name


def update(hc, edit):
    """Apply edit(layout) with a versioned doc.set, re-reading on conflict.

    edit returns an error message to stop with, or None.
    """
    for _ in range(5):
        got = hc.call("doc.get", name=DOC)
        layout, version = got["value"], got["version"]
        err = edit(layout)
        if err:
            sys.exit(err)
        try:
            hc.call("doc.set", name=DOC, value=layout, version=version)
            return
        except RuntimeError as e:
            if "conflict" not in str(e):
                raise
    sys.exit("doc kept changing; gave up")


def start(a):
    """Run CMD in a new terminal and return its address."""
    cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not cmd:
        cmd = [os.environ.get("SHELL", "zsh"), "-l"]
    run = ["hc", "run", "--bg", "--json"]
    if a.name:
        run += ["--name", a.name]
    if a.cwd:
        run += ["--cwd", os.path.expanduser(a.cwd)]
    out = subprocess.run(run + cmd, capture_output=True, text=True, check=True).stdout
    return json.loads(out.strip().splitlines()[-1])["address"]


def focus(hc, term):
    # Let hc-tui take in the layout change first: a request for a terminal it
    # does not show yet is dropped.
    time.sleep(0.5)
    request_focus(hc, {"terminal": term})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--beside", default=os.environ.get("HC_TERMINAL_ID"))
    ap.add_argument("--dir", choices=["right", "down"], default="right")
    ap.add_argument("--name", help="the new terminal's name (with --new-space: the new tab's name)")
    ap.add_argument("--cwd")
    ap.add_argument("--move", metavar="T", help="place this existing terminal instead of starting one")
    ap.add_argument("--name-tab", help="only rename the tab that holds --beside to this name")
    ap.add_argument("--new-tab", metavar="NAME", help="put the new (or --move) terminal in a new tab of --beside's space")
    ap.add_argument("--new-space", metavar="NAME", help="put the new (or --move) terminal in a new space of its own")
    ap.add_argument("--folder", help="the new space's folder (default: --cwd or home)")
    ap.add_argument("--focus", action="store_true", help="then ask hc-tui to show it (needs followcat/hc-tui#157)")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.name_tab is not None:
        hc = Hc()
        update(hc, lambda layout: rename_tab(layout, a.beside, a.name_tab))
        if a.focus:
            request_focus(hc, {"terminal": a.beside})
        return
    if not a.beside:
        sys.exit("no --beside and no HC_TERMINAL_ID")
    term = a.move or start(a)
    hc = Hc()
    if not a.move:
        # Wait briefly in case a client adds its own tab for the new terminal, so we replace it rather than race it.
        deadline = time.time() + 3
        while not tabs_holding(hc.call("doc.get", name=DOC)["value"], term) and time.time() < deadline:
            time.sleep(0.3)
    if a.new_tab is not None:
        update(hc, lambda layout: into_new_tab(layout, a.beside, term, a.new_tab))
    elif a.new_space is not None:
        folder = os.path.expanduser(a.folder or a.cwd or "~")
        update(hc, lambda layout: into_new_space(layout, term, a.new_space, folder, a.name or ""))
    else:
        update(hc, lambda layout: split(layout, a.beside, term, a.dir))
    print(term)
    if a.focus:
        focus(hc, term)


if __name__ == "__main__":
    main()
