"""grid.py <lib.excalidrawlib> [cols] [items,csv]: the library's items in a grid, as Excalidraw clipboard JSON."""
import json, sys, random
d = json.load(open(sys.argv[1]))
items = d.get("libraryItems") or d.get("library")
items = [i["elements"] if isinstance(i, dict) else i for i in items]
if len(sys.argv) > 3: items = [items[int(k)] for k in sys.argv[3].split(",")]
cols = int(sys.argv[2]) if len(sys.argv) > 2 else 6
out, x0, y0, rowh, col = [], 0, 0, 0, 0
for els in items:
    xs = [e["x"] for e in els] + [e["x"] + e.get("width", 0) for e in els]
    ys = [e["y"] for e in els] + [e["y"] + e.get("height", 0) for e in els]
    bx, by, bw, bh = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    for e in els:
        e = dict(e); e["x"] = e["x"] - bx + x0; e["y"] = e["y"] - by + y0
        e["id"] = e["id"] + "_%d" % random.randint(0, 1 << 30); e["groupIds"] = []
        e.pop("boundElements", None); e.pop("containerId", None) if e.get("type") != "text" else None
        out.append(e)
    x0 += bw + 40; rowh = max(rowh, bh); col += 1
    if col == cols: col, x0, y0, rowh = 0, 0, y0 + rowh + 40, 0
print(json.dumps({"type": "excalidraw/clipboard", "elements": out, "files": {}}))
