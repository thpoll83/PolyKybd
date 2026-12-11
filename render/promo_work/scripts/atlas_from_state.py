"""atlas_from_state.py <prep dir> <state> <out base>: a screens atlas (png + json, the
export_screens.py layout) from a promo_prep.py state, for closeup_view.py to light."""
import json, sys
import numpy as np
from PIL import Image
prep, name, out = sys.argv[1:4]
plan = json.load(open(prep + "/plan.json"))
st = np.load(prep + "/states.npz")
a = np.unpackbits(st[name], axis=-1)[..., :72]
labels = sorted(plan["labels"])            # promo_prep writes the states in sorted label order
assert a.shape[0] == len(labels), (a.shape, len(labels))
cols = 10
rows = (len(labels) + cols - 1) // cols
img = np.zeros((rows * 40, cols * 72), np.uint8)
keys = {}
for i, lab in enumerate(labels):
    x, y = (i % cols) * 72, (i // cols) * 40
    img[y:y + 40, x:x + 72] = a[i] * 255
    keys[lab] = [x, y]
Image.fromarray(img).save(out + ".png")
json.dump({"cell": [72, 40], "size": [cols * 72, rows * 40], "keys": keys}, open(out + ".json", "w"), indent=1)
print(name, len(keys), "keys", img.shape)
