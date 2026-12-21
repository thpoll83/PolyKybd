"""Records promo2 clip macro_editor (about 24 s): PolyKybdHost's real layout editor
(KbLayoutDialog, built as tools/render_layout_editor.py builds it) on the :5 desktop, layer
1, Preview mode. The keyboard it talks to is a stand-in that holds the five greeting macros
(promo2/macro_keys.py: a Christmas icon above each caption; each ends with Enter, so it
sends itself). On the Macros tab the
mouse gives the number row's keys 1..5 one greeting each: the key, the macro in the list,
"Use on selected key". Each key's picture changes to the macro's caption on the click,
as the keyboard's does.

Run with the host's venv on the :5 desktop (rec_snow_chat.sh starts it):
    DISPLAY=:5 python rec_macro_editor.py <out.mp4>
Writes <out>.json beside the clip: each assignment's time in the clip and its key.
"""
import json
import os
import random
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.path.join(HERE, "..", "..", "..", "..", "PolyKybdHost")
sys.path.insert(0, os.path.join(HOST, "tools"))
sys.path.insert(0, HOST)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
os.environ["QT_QPA_PLATFORM"] = "xcb"   # render_layout_editor defaults to offscreen
import render_layout_editor as rle  # noqa: E402
import human_mouse  # noqa: E402
from macro_keys import MACROS  # noqa: E402

N_MACROS = 16                           # the firmware's macro slots
SPEED = 1.3                             # a practised hand: the reaches 1.3x quicker than a first try
from polyhost.device.command_ids import MacroStyle  # noqa: E402
ICON_STYLE = MacroStyle.ICON.value      # "Icon above the label": a Christmas symbol over the greeting


class MacroCore(rle._Core):
    """The stand-in keyboard, with the greetings in macros 0..5."""

    def macro_list(self):
        ms = []
        for i in range(N_MACROS):
            if i < len(MACROS):
                _key, label, text, icon = MACROS[i]
                body = text + "\n"
                ms.append({"id": i, "label": label, "text": body, "steps": [], "bytes": len(body) + 1,
                           "style": ICON_STYLE, "icon": icon})
            else:
                ms.append({"id": i, "label": "", "text": "", "steps": [], "bytes": 0, "style": 0, "icon": 0})
        used = sum(m["bytes"] for m in ms)
        return True, {"macros": ms, "count": N_MACROS, "capacity": 1024, "used": used}


def xdo(*a):
    subprocess.run(["xdotool", *[str(v) for v in a]], check=True)


def main():
    out = sys.argv[1]
    from PyQt5.QtCore import QPoint, Qt
    from PyQt5.QtGui import QCursor
    from PyQt5.QtWidgets import QApplication
    from polyhost.gui import theme
    from polyhost.gui.layout_dialog import kb_layout_dialog as kb
    from polyhost.gui.layout_dialog import qmk_keycode_helper as qk

    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app, "dark")
    names = qk.parse_qmk_keycodes(qk.HEADER_FILE)
    fw = rle._firmware_dir(None)
    buf, _tags = rle.build_buffer(fw, names)
    dlg = kb.KbLayoutDialog(MacroCore(buf, rle.layer_wire_names(fw)), rle._Settings())
    dlg.setWindowTitle("PolyKybd Host - Layout Editor")
    dlg.resize(1700, 960)
    dlg.move(110, 40)
    dlg.show()
    app.processEvents()
    if dlg.keycap_buttons[kb.KEYCAP_PREVIEW].isEnabled():
        dlg.set_keycap_mode(kb.KEYCAP_PREVIEW)
    dlg.set_keycodes_for_layer(1)   # the layer the board shows in the video (1 Stag!)
    dlg.view.setSceneRect(dlg.scene.itemsBoundingRect())
    dlg.view.fitInView(dlg.scene.itemsBoundingRect(), Qt.KeepAspectRatio)
    for _ in range(20):
        app.processEvents()
        time.sleep(0.05)

    def settle(s):
        t = time.time() + s
        while time.time() < t:
            app.processEvents()
            time.sleep(0.01)

    cur = [960, 900]
    rng = random.Random(7)

    def glide(x, y):
        t_end = time.time()
        for dt, px, py in human_mouse.samples(cur, (x, y), rng, speed=SPEED):
            QCursor.setPos(int(round(px)), int(round(py)))
            t_end += dt
            settle(max(0.0, t_end - time.time()))
        cur[:] = [x, y]

    def click_at(x, y, pause):
        glide(x, y)
        xdo("click", 1)
        settle(pause)

    def key_pos(label):
        r, c = (int(v) for v in label.split(","))
        item = dlg.keys[r * rle.MATRIX_COLS + c]
        vp = dlg.view.mapFromScene(item.sceneBoundingRect().center())
        g = dlg.view.viewport().mapToGlobal(vp)
        return g.x(), g.y()

    def centre(w):
        g = w.mapToGlobal(QPoint(w.width() // 2, w.height() // 2))
        return g.x(), g.y()

    browser = dlg.keycode_browser
    mt = browser.macro_tab
    tabs = browser.tabs
    ti = tabs.indexOf(mt)

    QCursor.setPos(*cur)
    rec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-framerate", "30",
                            "-video_size", os.environ.get("REC_SIZE", "1920x1080"), "-draw_mouse", "1", "-i", os.environ.get("DISPLAY", ":5"),
                            "-t", "24", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                            "-pix_fmt", "yuv420p", out])
    t0 = time.time()
    settle(0.5)
    tb = tabs.tabBar()
    p = tb.mapToGlobal(tb.tabRect(ti).center())
    click_at(p.x(), p.y(), 0.25)
    log = []
    for i, (key, label, _text, _icon) in enumerate(MACROS):
        click_at(*key_pos(key), 0.12)
        if mt.list.currentRow() != i:              # the first macro is selected already
            r = mt.list.visualItemRect(mt.list.item(i)).center()
            g = mt.list.viewport().mapToGlobal(r)
            click_at(g.x(), g.y(), 0.12)
        glide(*centre(mt.assign_btn))
        xdo("click", 1)
        log.append({"t": round(time.time() - t0, 2), "key": key, "macro": i, "label": label})
        settle(0.2)
    settle(max(0.5, 23.5 - (time.time() - t0)))
    rec.wait()
    json.dump(log, open(os.path.splitext(out)[0] + ".json", "w"), indent=1)
    print(out, log)


if __name__ == "__main__":
    main()
