"""A window switcher overlay for the screen recordings: a dark panel in the middle of the
screen with a thumbnail of each window, the selected one framed, as Alt+Tab shows it.

usage: switcher.py <seconds> <selected index> <png>=<title>[=<icon>] [...]
The icon (an svg or png) sits in the bottom right corner of its thumbnail.
The thumbnails are captured beforehand (import -window <id>). The panel shows for
<seconds> with the frame on <selected index>, then exits; the caller raises that window.
"""
import sys
from PyQt5 import QtCore, QtGui, QtWidgets

secs, sel = float(sys.argv[1]), int(sys.argv[2])
items = [(a.split("=") + [""])[:3] for a in sys.argv[3:]]
ICON = 56
TW, TH, PAD, GAP = 340, 200, 28, 22

app = QtWidgets.QApplication(sys.argv)


class Panel(QtWidgets.QWidget):
    def __init__(self):
        super().__init__(None, QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint
                         | QtCore.Qt.X11BypassWindowManagerHint)
        self.pix = [QtGui.QPixmap(p).scaled(TW, TH, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
                    for p, _, _ in items]
        self.icons = [QtGui.QIcon(ic).pixmap(ICON, ICON) if ic else None for _, _, ic in items]
        w = PAD * 2 + len(items) * TW + (len(items) - 1) * GAP
        h = PAD * 2 + TH + 44
        scr = app.primaryScreen().geometry()
        self.setGeometry((scr.width() - w) // 2, (scr.height() - h) // 2 - 40, w, h)

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setPen(QtCore.Qt.NoPen)
        p.fillRect(self.rect(), QtGui.QColor(24, 27, 34))   # no compositor: no see-through corners
        f = QtGui.QFont("DejaVu Sans", 12)
        p.setFont(f)
        for i, (pm, (_, title, _)) in enumerate(zip(self.pix, items)):
            x = PAD + i * (TW + GAP)
            if i == sel:
                p.setBrush(QtGui.QColor(74, 163, 255, 70))
                p.setPen(QtGui.QPen(QtGui.QColor(74, 163, 255), 3))
                p.drawRoundedRect(QtCore.QRectF(x - 10, PAD - 10, TW + 20, TH + 54), 10, 10)
                p.setPen(QtCore.Qt.NoPen)
            p.drawPixmap(x + (TW - pm.width()) // 2, PAD + (TH - pm.height()) // 2, pm)
            if self.icons[i] is not None:      # the app icon over the thumbnail's bottom right corner
                tx, ty = x + (TW + pm.width()) // 2, PAD + (TH + pm.height()) // 2
                p.drawPixmap(tx - ICON + 12, ty - ICON + 12, self.icons[i])
            p.setPen(QtGui.QColor(225, 229, 236))
            p.drawText(QtCore.QRect(x, PAD + TH + 8, TW, 30), QtCore.Qt.AlignCenter,
                       p.fontMetrics().elidedText(title, QtCore.Qt.ElideRight, TW))
            p.setPen(QtCore.Qt.NoPen)


import os
w = Panel()
w.setMask(QtGui.QRegion(w.rect(), QtGui.QRegion.Rectangle))
GO = os.environ.get("SW_GO")          # a file: start up hidden, show once it exists (start-up time
print("ready", flush=True)            # then does not count, however busy the machine is)


def show():
    w.show()
    print("shown", flush=True)
    QtCore.QTimer.singleShot(int(secs * 1000), app.quit)


if GO:
    poll = QtCore.QTimer()
    poll.timeout.connect(lambda: (poll.stop(), show()) if os.path.exists(GO) else None)
    poll.start(5)
else:
    show()
app.exec_()
