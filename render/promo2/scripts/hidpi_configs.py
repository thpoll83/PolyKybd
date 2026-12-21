"""Writes the 2x desktop configs desktop.sh uses with REC_SCALE=2 (the 4K clips): a tint2rc
in ~/.hidpi with every size doubled, an openbox rc.xml with 20 pt title fonts and the theme
ArcLight-OB2x (borders and paddings doubled, 12 px title-bar buttons in place of openbox's
built-in 6 px ones). Reads the 1x configs in ~/.config.
"""
import os
import re

HOME = os.path.expanduser("~")


def xbm(path, rows):
    name = os.path.splitext(os.path.basename(path))[0]
    h, w, bs = len(rows), len(rows[0]), []
    for r in rows:
        r = r.ljust((w + 7) // 8 * 8, ".")
        for i in range(0, len(r), 8):
            bs.append("0x%02x" % sum(1 << j for j, c in enumerate(r[i:i + 8]) if c == "#"))
    open(path, "w").write("#define %s_width %d\n#define %s_height %d\nstatic unsigned char %s_bits[] = {\n %s };\n"
                          % (name, w, name, h, name, ", ".join(bs)))


def main():
    os.makedirs(os.path.join(HOME, ".hidpi"), exist_ok=True)
    keys = ("rounded", "border_width", "panel_padding", "taskbar_padding", "task_maximum_size", "task_padding",
            "clock_padding", "systray_padding", "systray_icon_size", "launcher_icon_size", "launcher_padding")
    out = []
    for line in open(os.path.join(HOME, ".config/tint2/tint2rc")).read().splitlines():
        k = line.split("=")[0].strip()
        if k in keys:
            a, b = line.split("=", 1)
            line = a + "= " + " ".join(str(int(v) * 2) if v.lstrip("-").isdigit() else v for v in b.split())
        elif k == "panel_size":
            line = "panel_size = 100% 80"
        elif k.endswith("_font"):
            line = re.sub(r"(\d+)\s*$", lambda m: str(int(m.group(1)) * 2), line)
        out.append(line)
    open(os.path.join(HOME, ".hidpi/tint2rc"), "w").write("\n".join(out) + "\n")

    th = os.path.join(HOME, ".themes/ArcLight-OB2x/openbox-3")
    os.makedirs(th, exist_ok=True)
    t = open("/usr/share/themes/ArcLight-OB/openbox-3/themerc").read()
    for k, v in (("border.width", "2"), ("padding.width", "20"), ("padding.height", "14"),
                 ("menu.border.width", "2"), ("osd.border.width", "2")):
        t = re.sub(r"^%s:.*$" % re.escape(k), "%s: %s" % (k, v), t, flags=re.M)
    open(os.path.join(th, "themerc"), "w").write(t)
    n = 12
    box = ["#" * n] * 2 + ["##" + "." * (n - 4) + "##"] * (n - 4) + ["#" * n] * 2
    cross = ["".join("#" if abs(x - y) <= 1 or abs(x - (n - 1 - y)) <= 1 else "." for x in range(n)) for y in range(n)]
    xbm(os.path.join(th, "iconify.xbm"), ["." * n] * 9 + ["." + "#" * (n - 2) + "."] * 2 + ["." * n])
    xbm(os.path.join(th, "max.xbm"), box)
    xbm(os.path.join(th, "max_toggled.xbm"), box)
    xbm(os.path.join(th, "close.xbm"), cross)

    rc = open(os.path.join(HOME, ".config/openbox/rc.xml")).read()
    rc = rc.replace("<name>ArcLight-OB</name>", "<name>ArcLight-OB2x</name>").replace("<size>10</size>", "<size>20</size>")
    open(os.path.join(HOME, ".hidpi/rc.xml"), "w").write(rc)


if __name__ == "__main__":
    main()
