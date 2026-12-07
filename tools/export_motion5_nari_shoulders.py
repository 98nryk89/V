"""Give the outside of each shoulder one silhouette from the Nari PNG."""
import json
from zipfile import ZipFile

import cv2
import numpy as np

from export_motion5_nari_base_front import BLEND_START, BLEND_END, SCALE, TX, TY
from export_motion5_visual_repair import decode, encode, make_mesh
from export_motion5_webcam import DIST, OUTPUT, write_zip
from retexture_nari import SOURCE

TOP = 498


def smooth(value):
    t = np.clip(value, 0, 1)
    return t*t*(3-2*t)


def ownership(x):
    # Keep the normal chest seam and leave the owl's lower edge alone.
    # Move the seam up outside that region, including the transparent
    # area above the new fabric so the old shoulder can't show through.
    left = 1-smooth((x-309)/95)
    right = smooth((x-797)/87)
    return np.maximum(left, right)


def join_shoulders(rig):
    parts = {part["id"]: part for part in rig["parts"]}
    patch = parts["nari_original_lower_body"]
    current = decode(patch)
    source = cv2.imread(str(SOURCE), cv2.IMREAD_UNCHANGED)
    crop = np.concatenate((source[TOP:BLEND_START].copy(), current), axis=0)
    own = ownership(np.arange(crop.shape[1]))[None, :]
    rows = np.arange(TOP, BLEND_END)[:, None]
    standard = smooth((rows-BLEND_START)/(BLEND_END-BLEND_START))
    outside = smooth((rows-TOP)/22)
    support = standard*(1-own) + outside*own
    # The original matte is the only alpha at the shoulder's outer contour.
    crop[:BLEND_END-TOP, :, 3] = np.rint(source[TOP:BLEND_END, :, 3]*support).astype(np.uint8)
    mesh = make_mesh(crop[..., 3]/255.0, 0, TOP, 16)
    vertices = np.array(mesh["verts"]).reshape(-1, 2)
    mesh["verts"] = ((vertices-[TX,TY])/SCALE).ravel().round(3).tolist()
    patch.update(mesh=mesh, bbox=[-TX/SCALE, (TOP-TY)/SCALE, crop.shape[1]/SCALE, len(crop)/SCALE])
    encode(patch, crop)

    for name in ("body", "frame_extension"):
        part = parts[name]
        x, y, w, h = part["bbox"]
        texture = decode(part)
        sx = (np.arange(w)+x)*SCALE+TX
        sy = (np.arange(h)+y)*SCALE+TY
        mx, my = np.meshgrid(sx.astype(np.float32), sy.astype(np.float32))
        source_alpha = cv2.remap(source[..., 3], mx, my, cv2.INTER_LINEAR)/255.0
        # Under opaque fabric leave the old backing intact through the
        # crossfade. Retire it only around and outside the new outline.
        outside_fabric = 1-smooth((source_alpha-.1)/.75)
        retired = ownership(sx)[None,:]*smooth((sy[:,None]-TOP)/22)*outside_fabric
        texture[..., 3] = np.rint(texture[..., 3]*(1-retired)).astype(np.uint8)
        encode(part, texture)


def main():
    with ZipFile(DIST / "lunaris_motion5_nari_costume_webcam.zip") as base:
        page = base.read(OUTPUT).decode("utf-8")
    prefix, _, tail = page.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(tail)
    join_shoulders(rig)
    page = prefix + "window.__RIG__=" + json.dumps(rig, separators=(",", ":")) + tail[end:]
    page = page.replace("MOTION-5 NARI COSTUME", "MOTION-5 NARI SHOULDERS")
    write_zip(page.encode("utf-8"), "lunaris_motion5_nari_shoulders_webcam.zip")


if __name__ == "__main__":
    main()
