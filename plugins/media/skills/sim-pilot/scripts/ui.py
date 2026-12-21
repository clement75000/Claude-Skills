"""Presses the simulator's own menu buttons through the Coherent GT debugger (Dev Mode on: it
listens on 127.0.0.1:19999). SimConnect cannot start a flight from the main menu, nor press "Ready
to fly" after a load; these pages are HTML, so their buttons can be clicked by id.

    python -I ui.py pages                 the pages that are open
    python -I ui.py ready                 presses "Ready to fly" if it is showing
"""
import base64
import json
import os
import socket
import struct
import sys
import urllib.request

HOST, PORT = "127.0.0.1", 19999


def pages():
    """The open pages, or None when the debugger does not answer (Dev Mode off)."""
    try:
        with urllib.request.urlopen(f"http://{HOST}:{PORT}/pagelist.json", timeout=5) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except (OSError, ValueError):
        return None


def evaluate(page_id, expression, timeout=8):
    """Runs JavaScript in a page and returns its value (None when the page does not answer)."""
    try:
        with socket.create_connection((HOST, PORT), timeout=timeout) as s:
            key = base64.b64encode(os.urandom(16)).decode()
            s.sendall((f"GET /devtools/page/{page_id} HTTP/1.1\r\nHost: {HOST}:{PORT}\r\nUpgrade: websocket\r\n"
                       f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            f = s.makefile("rb")
            if b"101" not in f.readline():
                return None
            while f.readline() not in (b"\r\n", b""):
                pass
            msg = json.dumps({"id": 1, "method": "Runtime.evaluate",
                              "params": {"expression": expression, "returnByValue": True}}).encode()
            mask = os.urandom(4)
            n = len(msg)
            head = b"\x81" + (bytes([0x80 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n))
            s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(msg)))
            while True:
                h = f.read(2)
                if len(h) < 2:
                    return None
                n = h[1] & 0x7F
                if n >= 126:
                    size = 2 if n == 126 else 8
                    n = int.from_bytes(f.read(size), "big")
                body = f.read(n)
                if h[0] & 0x0F == 1:
                    d = json.loads(body.decode("utf-8", "replace"))
                    if d.get("id") == 1:
                        return d.get("result", {}).get("result", {}).get("value")
    except (OSError, ValueError):
        return None


def click(url_part, find):
    """Clicks the element that the JavaScript expression `find` returns. True when it was there."""
    for p in pages() or []:
        if url_part in p["url"]:
            if evaluate(p["id"], f"(()=>{{const e={find};if(!e)return false;e.click();return true}})()"):
                return True
    return False


def ready_to_fly():
    return click("MissionStartup.html", "document.getElementById('FlyButton')")


def world_map():
    return click("FlowBarPage.html", "[...document.querySelectorAll('widget-menu-button')]"
                                     ".filter(e=>/world map/i.test(e.innerText||''))[0]")


def departure():
    """Picks any departure from the World Map's own suggestions, when none is set: Fly needs one."""
    return click("FlightPlanningPage.html",
                 "(/disabled/.test((document.getElementById('Fly')||{}).className||'')"
                 "?document.querySelector('drop-down-search-airport search-result-airport'):null)")


def fly():
    return click("FlightPlanningPage.html", "document.getElementById('Fly')")


if __name__ == "__main__":
    if sys.argv[1:] == ["pages"]:
        got = pages()
        if got is None:
            sys.exit("no answer on port 19999: turn Dev Mode on in the simulator's options")
        for p in got:
            print(p["id"], p["title"], p["url"])
    elif sys.argv[1:] == ["ready"]:
        print("pressed" if ready_to_fly() else "not showing")
    else:
        sys.exit(__doc__)
