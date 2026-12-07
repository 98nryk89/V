"""Use the lower part of the original Nari PNG as one moving body surface."""
import copy
import json
from zipfile import ZipFile

import cv2
import numpy as np

from export_motion5_visual_repair import decode, encode, make_mesh
from export_motion5_webcam import DIST, OUTPUT, write_zip
from retexture_nari import SOURCE

# Similarity registration of the neutral artwork to model coordinates.
# Apply it to the mesh, not the image, to keep the supplied RGB pixels.
SCALE = 0.814
TX, TY = 199, -24
BLEND_START, BLEND_END = 550, 606


def replace_lower_body(rig):
    source = cv2.imread(str(SOURCE), cv2.IMREAD_UNCHANGED)
    if source is None or source.shape != (1202, 1309, 4):
        raise ValueError("Expected the original Nari transparent PNG")

    # The overlap is above the long front tips. Below it the image uses the
    # original source alpha, including the silhouette and the bottom edge.
    crop = source[BLEND_START:].copy()
    t = np.clip(np.arange(len(crop)) / (BLEND_END-BLEND_START), 0, 1)
    coverage = t*t*(3-2*t)
    crop[..., 3] = np.rint(crop[..., 3] * coverage[:, None]).astype(np.uint8)

    body = next(part for part in rig["parts"] if part["id"] == "body")
    patch = copy.deepcopy(body)
    mesh = make_mesh(crop[..., 3] / 255.0, 0, BLEND_START, 16)
    vertices = np.array(mesh["verts"]).reshape(-1, 2)
    mesh["verts"] = ((vertices - [TX, TY]) / SCALE).ravel().round(3).tolist()
    patch.update(id="nari_original_lower_body", z=8.9,
                 bbox=[-TX/SCALE, (BLEND_START-TY)/SCALE,
                       source.shape[1]/SCALE, len(crop)/SCALE], mesh=mesh)
    encode(patch, crop)

    # Keep the original moving layers above the transition. Retire the old
    # lower copies, including their silhouettes, so no cut ends can show
    # through the supplied image or survive outside its bottom crop.
    cutoff = int(np.ceil((BLEND_END-TY)/SCALE)) + 1
    for part in rig["parts"]:
        _, y, _, h = part["bbox"]
        if y + h <= cutoff:
            continue
        texture = decode(part)
        texture[max(0, cutoff-y):, :, 3] = 0
        encode(part, texture)
    rig["parts"].append(patch)


def main():
    with ZipFile(DIST / "lunaris_motion5_nari_webcam.zip") as base:
        page = base.read(OUTPUT).decode("utf-8")
    prefix, _, tail = page.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(tail)
    replace_lower_body(rig)
    page = prefix + "window.__RIG__=" + json.dumps(rig, separators=(",", ":")) + tail[end:]
    page = page.replace("MOTION-5 NARI", "MOTION-5 NARI ORIGINAL")
    write_zip(page.encode("utf-8"), "lunaris_motion5_nari_original_webcam.zip")


if __name__ == "__main__":
    main()
