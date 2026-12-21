"""Joins the strips of scripts/strips.sh: for each EXR in <out>/s0, the rows each strip owns
(strip k owns rows k*H/n .. (k+1)*H/n; its render starts H/32 rows above, except the first)
stacked into <out>/<name>.

    blender-python stitch_strips.py <out> <H> <n>
"""
import os
import sys

import numpy as np
import OpenImageIO as oiio


def main():
    out, H, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    ov = H // 32
    for name in sorted(os.listdir(os.path.join(out, "s0"))):
        if not name.endswith(".exr"):
            continue
        rows = []
        for k in range(n):
            a = np.asarray(oiio.ImageBuf(os.path.join(out, f"s{k}", name)).get_pixels(oiio.FLOAT))
            top = 0 if k == 0 else ov
            assert a.shape[0] == H // n + (0 if k == 0 else ov) + (0 if k == n - 1 else ov), (name, k, a.shape)
            rows.append(a[top:top + H // n])
        img = np.concatenate(rows, 0)
        spec = oiio.ImageSpec(img.shape[1], img.shape[0], img.shape[2], oiio.FLOAT)
        spec.attribute("compression", "zip")
        o = oiio.ImageOutput.create(os.path.join(out, name))
        o.open(os.path.join(out, name), spec)
        o.write_image(img)
        o.close()
        print(name, img.shape)


if __name__ == "__main__":
    main()
