"""Bring the long silver locks from the Nari artwork into the webcam model."""
import copy
import json
from zipfile import ZipFile

import cv2
import numpy as np

from export_motion5_visual_repair import mask, rebuild
from export_motion5_webcam import DIST, OUTPUT, write_zip
from retexture_nari import ORIGINAL, SOURCE, alignment

# The edges pass through neighboring cloth so each thin strand is covered
# from the parent lock to its point. Keep clear of the watch and moving tassels.
LOCKS = (
    [(304, 854), (362, 804), (412, 785), (438, 824), (443, 913),
     (474, 1008), (506, 1059), (512, 1110), (490, 1147), (478, 1207),
     (492, 1258), (509, 1309), (505, 1373), (179, 1373), (182, 1285),
     (190, 1219), (158, 1198), (152, 1162), (186, 1133), (206, 1100),
     (183, 1075), (190, 1041), (246, 1015), (264, 946)],
    [(719, 790), (768, 799), (786, 844), (791, 901), (796, 948),
     (814, 992), (844, 1036), (859, 1094), (875, 1135), (912, 1173),
     (909, 1236), (905, 1280), (924, 1373), (635, 1373), (625, 1311),
     (621, 1271), (646, 1230), (652, 1181), (621, 1163), (620, 1135),
     (657, 1106), (666, 1072), (667, 1031), (687, 1003), (711, 956),
     (710, 900), (688, 876), (686, 843)],
)


def add_front_hair(rig):
    original = cv2.imread(str(ORIGINAL), cv2.IMREAD_UNCHANGED)
    nari = cv2.imread(str(SOURCE), cv2.IMREAD_UNCHANGED)
    affine = np.array([[.814, .007, 196.13], [-.007, .814, -26.687]])
    # Smooth the registration so a delicate curl stays a smooth curve.
    mapping = alignment(original, nari, affine, flow_smoothing=12)
    aligned = cv2.remap(nari, *mapping, cv2.INTER_LINEAR)
    matte = np.maximum.reduce([mask(points) for points in LOCKS])
    matte = cv2.GaussianBlur(matte, (0, 0), 5)
    rows = np.arange(matte.shape[0], dtype=np.float32)
    fade = np.clip((1370-rows)/28, 0, 1)
    fade *= fade*(3-2*fade)
    matte *= fade[:, None]
    aligned[..., 3] = np.rint(aligned[..., 3]*matte).astype(np.uint8)

    hair = next(part for part in rig["parts"] if part["id"] == "hair_head")
    tip = next(part for part in rig["parts"] if part["id"] == "hair_tip_L")
    patch = copy.deepcopy(tip)
    patch.update(id="nari_front_silver_locks", z=hair["z"]+0.2)
    # At this height the long hair and the cloth move with the same body
    # effects. Preserve the original motions on all existing parts.
    rebuild(patch, aligned, "hair_head")
    rig["parts"].append(patch)


def main():
    with ZipFile(DIST / "lunaris_motion5_nari_hair_webcam.zip") as base:
        page = base.read(OUTPUT).decode("utf-8")
    prefix, _, tail = page.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(tail)
    add_front_hair(rig)
    page = prefix + "window.__RIG__=" + json.dumps(rig, separators=(",", ":")) + tail[end:]
    page = page.replace("MOTION-5 NARI HAIR", "MOTION-5 NARI SILVER")
    write_zip(page.encode("utf-8"), "lunaris_motion5_nari_silver_webcam.zip")


if __name__ == "__main__":
    main()
