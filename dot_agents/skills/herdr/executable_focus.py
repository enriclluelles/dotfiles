#!/usr/bin/env python3
"""Ask hc-tui to show a terminal, a space/tab or a sidebar agent.

Writes {"schema": 1, "id": <unique>, "target": {...}} to the hc document
"hc-tui-focus" on this core; every hc-tui viewer connected to it follows.
Needs an hc-tui with external focus requests (followcat/hc-tui#157); older
builds ignore the document, so this is a silent no-op there. A viewer with a
popup, the navigator or the keyboard lock open ignores the request, and a
request already stored when hc-tui starts is never replayed.

Usage:
  focus.py t7                       # a terminal (host-a/t7, or --machine host-a t7)
  focus.py --space NAME [--tab NAME]
  focus.py --index N                # Nth agent in the sidebar, 1-based

Prints the request id.
"""
import argparse, json, subprocess, sys, uuid

DOC = "hc-tui-focus"


class Hc:
    """A JSON-RPC session over `hc connect`."""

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


def request_focus(hc, target):
    """Write one focus request (versioned, retried on conflict); return its id."""
    rid = uuid.uuid4().hex
    for _ in range(5):
        version = hc.call("doc.get", name=DOC)["version"]
        try:
            hc.call("doc.set", name=DOC, version=version, value={"schema": 1, "id": rid, "target": target})
            return rid
        except RuntimeError as e:
            if "conflict" not in str(e):
                raise
    sys.exit("hc-tui-focus kept changing; gave up")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("terminal", nargs="?")
    ap.add_argument("--machine", help="the terminal's or space's machine, as this core names it")
    ap.add_argument("--space")
    ap.add_argument("--tab")
    ap.add_argument("--index", type=int)
    a = ap.parse_args()
    if a.terminal:
        target = {"terminal": a.terminal}
    elif a.index is not None:
        target = {"index": a.index}
    elif a.space or a.tab:
        target = {k: v for k, v in (("space", a.space), ("tab", a.tab)) if v}
    else:
        ap.error("give a terminal, --space/--tab or --index")
    if a.machine:
        target["machine"] = a.machine
    print(request_focus(Hc(), target))


if __name__ == "__main__":
    main()
