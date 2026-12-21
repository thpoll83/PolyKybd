"""Records promo2 clip legend_size (about 9 s): PolyKybdHost's real Settings dialog on
the :5 desktop. The mouse opens Keyboard, picks Large under Keycap Size and clicks OK,
as the docs' Legend Size page describes (tray menu > Settings > Keyboard > Keycap Size).

    DISPLAY=:5 python rec_settings.py <out.mp4>     # writes <out>.json: the click times
"""
import json
import os
import subprocess
import sys
import time

HOST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "PolyKybdHost")
sys.path.insert(0, HOST)
os.environ["QT_QPA_PLATFORM"] = "xcb"


def main():
    out = sys.argv[1]
    from PyQt5.QtCore import QPoint
    from PyQt5.QtGui import QCursor
    from PyQt5.QtWidgets import QApplication, QDialogButtonBox, QListWidget, QScrollArea, QToolButton
    from polyhost.gui import theme
    from polyhost.gui.settings_dialog import SettingsDialog

    app = QApplication.instance() or QApplication([])
    theme.apply_theme(app, "dark")
    from polyhost.settings import DEFAULT_SETTINGS
    dlg = SettingsDialog()
    dlg.setup(dict(DEFAULT_SETTINGS), keyboard=True)
    # what a connected keyboard answers (keyboard_settings.read_all), the size at Small
    dlg.set_keyboard_reads({
        "idle_style": (True, 3), "idle_timeout": (True, (1, 120)), "glyph_script": (True, 0),
        "glyph_placement": (True, 0), "glyph_size": (True, 0),
        "tap_terms": (True, {"tapping_term": 200, "flow_tap_term": 150}),
        "rgb_matrix": (True, {"enabled": True, "effect": 5, "brightness": 20, "speed": 128,
                              "hue": 20, "sat": 255})})
    dlg.setWindowTitle("PolyKybd Host - Settings")
    dlg.resize(1180, 820)
    dlg.move(370, 110)
    dlg.show()

    def settle(s):
        t = time.time() + s
        while time.time() < t:
            app.processEvents()
            time.sleep(0.01)

    cur = [1500, 950]

    import random
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import human_mouse
    rng = random.Random(5)

    def glide(x, y):
        """A hand's reach to (x, y): curved, slow at both ends, a small correction at the end
        (human_mouse.py)."""
        t_end = time.time()
        for dt, px, py in human_mouse.samples(cur, (x, y), rng, speed=1.3):
            QCursor.setPos(int(round(px)), int(round(py)))
            t_end += dt
            settle(max(0.0, t_end - time.time()))
        cur[:] = [x, y]

    def click():
        subprocess.run(["xdotool", "click", "1"], check=True)

    settle(1.0)
    # the pointer starts ON the Keyboard section: the scene opens with the click
    nav = dlg.findChild(QListWidget, "settingsNav")
    row = next(i for i in range(nav.count()) if nav.item(i).text().strip().lower().startswith("keyboard"))
    p = nav.viewport().mapToGlobal(nav.visualItemRect(nav.item(row)).center())
    cur[:] = [p.x() + 6, p.y() + 3]
    QCursor.setPos(*cur)
    rec = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-framerate", "30",
                            "-video_size", os.environ.get("REC_SIZE", "1920x1080"), "-draw_mouse", "1", "-i", os.environ.get("DISPLAY", ":5"),
                            "-t", "6.0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                            "-pix_fmt", "yuv420p", out])
    t0 = time.time()
    log = {}
    settle(0.35)
    click()
    log["keyboard"] = round(time.time() - t0, 2)
    settle(0.5)
    large = next(b for b in dlg.findChildren(QToolButton)
                 if b.isVisible() and b.text().replace("\n", " ").strip() == "Large")
    area = next(a for a in dlg.findChildren(QScrollArea) if a.widget() and a.widget().isAncestorOf(large))
    # the Keycaps group, scrolled up into view the way a hand does it: the pointer moves
    # into the page, the wheel turns a few notches, each notch an eased step
    bar = area.verticalScrollBar()
    v0 = bar.value()
    area.ensureWidgetVisible(large, 0, 160)
    v1 = bar.value()
    target = large.mapToGlobal(QPoint(large.width() // 2, large.height() // 2))   # where Large ends up
    bar.setValue(v0)
    settle(0.05)
    # the hand goes straight to where Large will be and turns the wheel there, so the
    # button scrolls up under the pointer (not via a stop on another script's button)
    glide(target.x(), target.y() + 40)
    notches = max(1, round((v1 - v0) / 120))
    for k in range(notches):
        a, b = v0 + (v1 - v0) * k / notches, v0 + (v1 - v0) * (k + 1) / notches
        for j in range(1, 7):
            f = j / 6
            bar.setValue(int(a + (b - a) * (1 - (1 - f) ** 3)))
            settle(1 / 60)
        settle(rng.uniform(0.04, 0.09))
    log["scrolled"] = round(time.time() - t0, 2)
    settle(0.2)
    g = large.mapToGlobal(QPoint(large.width() // 2, large.height() // 2))
    glide(g.x(), g.y())
    click()
    log["large"] = round(time.time() - t0, 2)
    settle(0.5)
    ok = next(bb.button(QDialogButtonBox.Ok) for bb in dlg.findChildren(QDialogButtonBox)
              if bb.button(QDialogButtonBox.Ok) is not None)
    g = ok.mapToGlobal(QPoint(ok.width() // 2, ok.height() // 2))
    glide(g.x(), g.y())
    log["ok"] = round(time.time() - t0, 2)
    # not clicked: OK would close the dialog and write the setting to a keyboard that
    # is not there; the clip ends on the pointer over OK, the board takes it from there
    settle(max(0.3, 5.7 - (time.time() - t0)))
    rec.wait()
    json.dump(log, open(os.path.splitext(out)[0] + ".json", "w"))
    print(out, log)


if __name__ == "__main__":
    main()
