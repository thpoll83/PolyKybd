"""Records promo2 clip layout_editor (about 16 s): PolyKybdHost's real layout editor
(KbLayoutDialog, built as tools/render_layout_editor.py builds it, with the firmware's
own keymap) on the :5 desktop, in Preview mode. The mouse gives four keys of the right
half's number row the media keys: previous, play/pause, next, mute. Each key's picture in
the editor changes on the click, as the keyboard's does.

Run with the host's venv on the :5 desktop (rec_snow_chat.sh starts it):
    DISPLAY=:5 python rec_editor.py <out.mp4>
Writes <out>.json beside the clip: each edit's time in the clip, its key and keycode,
for the board side of the scene.
"""
import json
import os
import subprocess
import sys
import time

HOST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "PolyKybdHost")
sys.path.insert(0, os.path.join(HOST, "tools"))
sys.path.insert(0, HOST)
os.environ["QT_QPA_PLATFORM"] = "xcb"   # render_layout_editor defaults to offscreen
import render_layout_editor as rle  # noqa: E402

# (matrix label of the key, keycode name as the picker's tooltip shows it)
EDITS = [("5,1", "KC_MEDIA_PREV_TRACK"), ("5,2", "KC_MEDIA_PLAY_PAUSE"),
         ("5,3", "KC_MEDIA_NEXT_TRACK"), ("5,4", "KC_AUDIO_MUTE")]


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
    from polyhost.gui.layout_dialog.keycode_browser_button import KeycodeBrowserButton

    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app, "dark")
    names = qk.parse_qmk_keycodes(qk.HEADER_FILE)
    fw = rle._firmware_dir(None)
    buf, _tags = rle.build_buffer(fw, names)
    dlg = kb.KbLayoutDialog(rle._Core(buf, rle.layer_wire_names(fw)), rle._Settings())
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

    def key_item(label):
        r, c = (int(v) for v in label.split(","))
        return dlg.keys[r * rle.MATRIX_COLS + c]

    def item_pos(item):
        rect = item.sceneBoundingRect()
        vp = dlg.view.mapFromScene(rect.center())
        g = dlg.view.viewport().mapToGlobal(vp)
        return g.x(), g.y()

    buttons = {b.toolTip().replace("<b>", "").replace("</b>", ""): b
               for b in dlg.keycode_browser.findChildren(KeycodeBrowserButton)}

    def button_pos(name):
        b = buttons[name]
        # bring its tab to the front first: the tab page holding it
        tabs = dlg.keycode_browser.tabs
        for i in range(tabs.count()):
            if tabs.widget(i).isAncestorOf(b):
                if tabs.currentIndex() != i:
                    tb = tabs.tabBar()
                    p = tb.mapToGlobal(tb.tabRect(i).center())
                    glide(p.x(), p.y())
                    xdo("click", 1)
                    settle(0.35)
                break
        g = b.mapToGlobal(QPoint(b.width() // 2, b.height() // 2))
        return g.x(), g.y()

    def settle(s):
        t = time.time() + s
        while time.time() < t:
            app.processEvents()
            time.sleep(0.01)

    cur = [960, 900]

    import random
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import human_mouse
    rng = random.Random(5)

    def glide(x, y):
        """A hand's reach to (x, y): curved, slow at both ends, a small correction at the end
        (human_mouse.py)."""
        t_end = time.time()
        for dt, px, py in human_mouse.samples(cur, (x, y), rng):
            QCursor.setPos(int(round(px)), int(round(py)))
            t_end += dt
            settle(max(0.0, t_end - time.time()))
        cur[:] = [x, y]

    QCursor.setPos(*cur)
    rec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-framerate", "30",
                            "-video_size", "1920x1080", "-draw_mouse", "1", "-i", os.environ.get("DISPLAY", ":5"),
                            "-t", "16", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                            "-pix_fmt", "yuv420p", out])
    t0 = time.time()
    settle(1.0)
    log = []
    for label, name in EDITS:
        glide(*item_pos(key_item(label)))
        xdo("click", 1)
        settle(0.3)
        glide(*button_pos(name))
        xdo("click", 1)
        log.append({"t": round(time.time() - t0, 2), "key": label, "keycode": name,
                    "value": dlg.keycode_browser.get_name_to_keycode_mapping()[name]})
        settle(0.55)
    settle(max(0.5, 15.5 - (time.time() - t0)))
    rec.wait()
    json.dump(log, open(os.path.splitext(out)[0] + ".json", "w"), indent=1)
    print(out, log)


if __name__ == "__main__":
    main()
