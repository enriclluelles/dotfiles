#!/usr/bin/env python3
"""Open a terminal as a split next to another one in hc-tui (the Herdr terminal UI on hc).

hc-tui keeps its layout in the hc document "herdr-app": spaces > tabs > a tree of
"row" (side by side) and "column" (stacked) nodes whose leaves are blocks
{"type": "block", "content": {"terminal": "t5p"}, "size": {"weight": 0.5}}.
hc-tui redraws when the document changes, so placing a pane = editing that tree.
A terminal started with `hc run --bg` is not in the layout (so not visible) until placed.

Usage:
  layout-split.py [--beside T] [--dir right|down] [--name N] [--cwd DIR] -- CMD [ARGS...]
  layout-split.py --move T2 [--beside T] [--dir right|down]   # move an existing terminal

--beside defaults to $HC_TERMINAL_ID (the caller's own pane).
Prints the new terminal's address.
"""
import argparse, json, os, subprocess, sys, time, uuid

DOC = "herdr-app"


class Hc:
    def __init__(self):
        self.p = subprocess.Popen(["hc", "connect", "--json"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.n = 0

    def call(self, method, **params):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}) + "\n")
        self.p.stdin.flush()
        while True:
            msg = json.loads(self.p.stdout.readline())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg["result"]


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


def new_block(term):
    return {"type": "block", "id": "p" + uuid.uuid4().hex, "content": {"terminal": term}}


def place(layout, beside, term, direction):
    kind = "row" if direction == "right" else "column"
    # Drop any tab or pane that already shows `term` (in case a client already gave it a tab).
    for sp in layout["spaces"]:
        keep = []
        for tab in sp["tabs"]:
            hit = find(tab["root"], term)
            if hit:
                parent, i = hit
                parent["children"].pop(i)
            if tab["root"].get("children"):
                keep.append(tab)
        sp["tabs"] = keep
    for sp in layout["spaces"]:
        for tab in sp["tabs"]:
            hit = find(tab["root"], beside)
            if not hit:
                continue
            parent, i = hit
            target = parent["children"][i]
            if parent["type"] == kind:
                w = (target.get("size") or {}).get("weight", 1.0) / 2
                target["size"] = {"weight": w}
                b = new_block(term)
                b["size"] = {"weight": w}
                parent["children"].insert(i + 1, b)
            else:
                size = target.pop("size", None)
                a, b = target, new_block(term)
                a["size"] = {"weight": 0.5}
                b["size"] = {"weight": 0.5}
                wrap = {"type": kind, "id": "n" + uuid.uuid4().hex, "children": [a, b]}
                if size:
                    wrap["size"] = size
                parent["children"][i] = wrap
            return True
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--beside", default=os.environ.get("HC_TERMINAL_ID"))
    ap.add_argument("--dir", choices=["right", "down"], default="right")
    ap.add_argument("--name")
    ap.add_argument("--cwd")
    ap.add_argument("--move")
    ap.add_argument("--name-tab", help="only rename the tab that holds --beside to this name")
    ap.add_argument("--new-tab", metavar="NAME", help="put the new (or --move) terminal in a new tab of --beside's space")
    ap.add_argument("--new-space", metavar="NAME", help="put the new (or --move) terminal in a new space of its own")
    ap.add_argument("--folder", help="the new space's folder (default: --cwd or home)")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    if a.name_tab is not None:
        hc = Hc()
        for _ in range(5):
            got = hc.call("doc.get", name=DOC)
            layout, version = got["value"], got["version"]
            tabs = [t for sp in layout["spaces"] for t in sp["tabs"] if find(t["root"], a.beside)]
            if not tabs:
                sys.exit(f"{a.beside} is not in any layout tab")
            tabs[0]["name"] = a.name_tab
            try:
                hc.call("doc.set", name=DOC, value=layout, version=version)
                return
            except RuntimeError as e:
                if "conflict" not in str(e):
                    raise
        sys.exit("doc kept changing; gave up")
    if not a.beside:
        sys.exit("no --beside and no HC_TERMINAL_ID")
    if a.move:
        term = a.move
    else:
        cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
        if not cmd:
            cmd = [os.environ.get("SHELL", "zsh"), "-l"]
        run = ["hc", "run", "--bg", "--json"]
        if a.name:
            run += ["--name", a.name]
        if a.cwd:
            run += ["--cwd", os.path.expanduser(a.cwd)]
        out = subprocess.run(run + cmd, capture_output=True, text=True, check=True).stdout
        term = json.loads(out.strip().splitlines()[-1])["address"]
    hc = Hc()
    # Wait briefly in case a client adds its own tab for the new terminal, so we replace it rather than race it.
    deadline = time.time() + 3
    while True:
        got = hc.call("doc.get", name=DOC)
        layout, version = got["value"], got["version"]
        seen = any(find(t["root"], term) for sp in layout["spaces"] for t in sp["tabs"])
        if seen or a.move or time.time() > deadline:
            break
        time.sleep(0.3)
    if a.new_tab is not None:
        for _ in range(5):
            for sp in layout["spaces"]:
                keep = []
                for tab in sp["tabs"]:
                    hit = find(tab["root"], term)
                    if hit:
                        hit[0]["children"].pop(hit[1])
                    if tab["root"].get("children"):
                        keep.append(tab)
                sp["tabs"] = keep
            spaces = [sp for sp in layout["spaces"] if any(find(t["root"], a.beside) for t in sp["tabs"])]
            if not spaces:
                sys.exit(f"{a.beside} is not in any layout tab")
            tab_id = "tb" + uuid.uuid4().hex
            blk = new_block(term)
            blk["size"] = {"weight": 1.0}
            spaces[0]["tabs"].append({"id": tab_id, "name": a.new_tab, "root": {"type": "row", "id": tab_id, "children": [blk]}})
            try:
                hc.call("doc.set", name=DOC, value=layout, version=version)
                print(term)
                return
            except RuntimeError as e:
                if "conflict" not in str(e):
                    raise
                got = hc.call("doc.get", name=DOC)
                layout, version = got["value"], got["version"]
        sys.exit("doc kept changing; gave up")
    if a.new_space is not None:
        for _ in range(5):
            # Take the terminal out of wherever it already is, then give it a space and tab of its own.
            for sp in layout["spaces"]:
                keep = []
                for tab in sp["tabs"]:
                    hit = find(tab["root"], term)
                    if hit:
                        hit[0]["children"].pop(hit[1])
                    if tab["root"].get("children"):
                        keep.append(tab)
                sp["tabs"] = keep
            tab_id = "tb" + uuid.uuid4().hex
            blk = new_block(term)
            blk["size"] = {"weight": 1.0}
            folder = os.path.expanduser(a.folder or a.cwd or "~")
            layout["spaces"].append({
                "id": "sp" + uuid.uuid4().hex, "name": a.new_space, "folder": folder,
                "tabs": [{"id": tab_id, "name": a.name or "", "root": {"type": "row", "id": tab_id, "children": [blk]}}],
            })
            try:
                hc.call("doc.set", name=DOC, value=layout, version=version)
                print(term)
                return
            except RuntimeError as e:
                if "conflict" not in str(e):
                    raise
                got = hc.call("doc.get", name=DOC)
                layout, version = got["value"], got["version"]
        sys.exit("doc kept changing; gave up")
    for _ in range(5):
        if not place(layout, a.beside, term, a.dir):
            sys.exit(f"{a.beside} is not in any layout tab")
        try:
            hc.call("doc.set", name=DOC, value=layout, version=version)
            print(term)
            return
        except RuntimeError as e:
            if "conflict" not in str(e):
                raise
            got = hc.call("doc.get", name=DOC)
            layout, version = got["value"], got["version"]
    sys.exit("doc kept changing; gave up")


if __name__ == "__main__":
    main()
