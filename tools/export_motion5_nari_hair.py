"""Restore the two continuous locks crossing the owl-side lapel."""
import copy
import json
from zipfile import ZipFile

import cv2
import numpy as np

from export_motion5_visual_repair import decode, mask, rebuild
from export_motion5_webcam import DIST, OUTPUT, write_zip
from retexture_nari import ORIGINAL, SOURCE, alignment


def restore_chest_locks(rig):
    hair = next(part for part in rig["parts"] if part["id"] == "hair_head")
    original = cv2.imread(str(ORIGINAL), cv2.IMREAD_UNCHANGED)
    nari = cv2.imread(str(SOURCE), cv2.IMREAD_UNCHANGED)
    transform = np.array([[.814, .007, 196.13], [-.007, .814, -26.687]])
    aligned = cv2.remap(nari, *alignment(original, nari, transform), cv2.INTER_LINEAR)
    matte = np.maximum(
        mask([(381, 766), (375, 779), (361, 792), (344, 801),
              (329, 808), (314, 812), (302, 815), (293, 815), (304, 818),
              (322, 815), (335, 813), (351, 808), (366, 801), (382, 790),
              (393, 778), (402, 762)]),
        mask([(450, 774), (460, 789), (470, 807), (480, 824),
              (492, 840), (505, 852), (515, 859), (529, 864), (543, 867),
              (534, 871), (521, 870), (508, 865), (495, 859), (479, 846),
              (467, 831), (455, 811), (447, 795)]),
    )
    # Keep the continuation opaque along the silver core and let its
    # antialiased edge meet the existing hair. Exclude dark lapel pixels.
    blue, green, red = aligned[..., :3].astype(np.float32).transpose(2, 0, 1)
    silver = np.clip((np.minimum(np.minimum(blue, green), red) - 105)/48, 0, 1)
    matte *= silver
    x, y, w, h = hair["bbox"]
    current_alpha = decode(hair)[..., 3].astype(np.float32)/255
    matte[y:y+h, x:x+w] *= np.clip((1-current_alpha)/0.3, 0, 1)
    pixels = aligned.copy()
    pixels[..., 3] = np.rint(pixels[..., 3]*matte).astype(np.uint8)
    # Below y=760 the established hair follows the same body transforms.
    # Reuse that motion and keep the new mesh local to these two locks.
    patch = copy.deepcopy(hair)
    patch.update(id="nari_chest_hair_join", z=hair["z"]+0.01)
    rebuild(patch, pixels, "hair_head")
    rig["parts"].append(patch)


def main():
    with ZipFile(DIST / "lunaris_motion5_nari_webcam.zip") as base:
        page = base.read(OUTPUT).decode("utf-8")
    prefix, _, tail = page.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(tail)
    restore_chest_locks(rig)
    html = prefix + "window.__RIG__=" + json.dumps(rig, separators=(",", ":")) + tail[end:]
    html = html.replace("MOTION-5 NARI", "MOTION-5 NARI HAIR")
    write_zip(html.encode("utf-8"), "lunaris_motion5_nari_hair_webcam.zip")


if __name__ == "__main__":
    main()
