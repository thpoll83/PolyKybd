"""gameview.py <image> [title]: a full-screen, frameless window showing one image, titled
like the game, as a stand-in for 0 A.D. in the Alt+Tab recordings (the game itself draws
about one frame a second in software rendering; the images are frames of its recordings)."""
import sys
from PyQt5 import QtCore, QtGui, QtWidgets
app = QtWidgets.QApplication(sys.argv)
w = QtWidgets.QLabel()
w.setWindowTitle(sys.argv[2] if len(sys.argv) > 2 else "0 A.D.")
w.setWindowIcon(QtGui.QIcon("/usr/share/icons/Papirus/64x64/apps/0ad.svg"))
w.setPixmap(QtGui.QPixmap(sys.argv[1]).scaled(1920, 1080, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation))
w.showFullScreen()
app.exec_()
