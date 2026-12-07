"""Apply the supplied neutral artwork to MOTION-5's existing animated textures."""
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt

from export_motion5_visual_repair import ROOT, DIST, decode, encode

SOURCE = ROOT / "samples/nari_base.png"
ORIGINAL = ROOT / "samples/ref12.png"
WIDE = ROOT / "samples/wide_frame_ref.png"
EXPRESSION_PREFIXES = ("mouth_v", "owl_lid_")
HIDDEN_PAINT = {"hair_under_face", "neck_underlap", "collar_underlap"}


def alignment(reference, new, affine, *, flow_smoothing=1.2):
    """Refine the reference-to-artwork map with local luminance registration."""
    h, w = reference.shape[:2]
    yy, xx = np.indices((h, w), dtype=np.float32)
    mx = affine[0, 0]*xx + affine[0, 1]*yy + affine[0, 2]
    my = affine[1, 0]*xx + affine[1, 1]*yy + affine[1, 2]
    pre = cv2.remap(new, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR)
    gray = lambda image: cv2.cvtColor(image[..., :3], cv2.COLOR_BGR2GRAY)
    old_gray, new_gray = gray(reference), gray(pre)
    if reference.shape[2] == 4:
        # Both neutral references have a matte. Give empty areas the same
        # neutral tone so their RGB payload can't attract the flow.
        old_gray = np.where(reference[..., 3] > 128, old_gray, 135).astype(np.uint8)
        new_gray = np.where(pre[..., 3] > 128, new_gray, 135).astype(np.uint8)
    else:
        new_gray = np.where(pre[..., 3] > 128, new_gray, 252).astype(np.uint8)
    flow_model = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    flow_model.setFinestScale(0)
    flow = flow_model.calc(old_gray, new_gray, None)
    flow = cv2.GaussianBlur(np.clip(flow, -36, 36), (0, 0), flow_smoothing)
    x = xx + flow[..., 0]
    y = yy + flow[..., 1]
    return (
        (affine[0, 0]*x + affine[0, 1]*y + affine[0, 2]).astype(np.float32),
        (affine[1, 0]*x + affine[1, 1]*y + affine[1, 2]).astype(np.float32),
    )


def color_field(reference, aligned):
    """Carry the new artwork's color into existing hidden and expression paint."""
    old = reference[..., :3].astype(np.float32)
    new = aligned[..., :3].astype(np.float32)
    residual = new - old
    valid = (aligned[..., 3] > 225) & (reference[..., 3] > 225)
    valid &= np.max(np.abs(residual), axis=2) < 75
    # Robust, smooth transfer across lines or occluded areas. Large changes
    # belong to the visible artwork, while alternate-frame linework survives.
    bounded = np.clip(residual, -42, 42)
    weights = valid.astype(np.float32)
    normalizer = cv2.GaussianBlur(weights, (0, 0), 5)
    weighted = cv2.GaussianBlur(bounded*weights[..., None], (0, 0), 5)
    field = weighted / np.maximum(normalizer[..., None], 0.015)
    support = normalizer > 0.12
    iy, ix = distance_transform_edt(~support, return_distances=False, return_indices=True)
    return field[iy, ix]


def wide_texture(part, new, wide_map):
    """Use the same sleeve/bottom registration as the original frame extension."""
    cfg = json.loads((ROOT / "projects/owl_prince/frame_extension_regions.json").read_text())
    x0, y0, w, h = part["bbox"]
    yy, xx = np.indices((h, w), dtype=np.float32)
    yy += y0
    xx += x0
    def smooth(value):
        value = np.clip(value, 0, 1)
        return value*value*(3-2*value)
    yy += 30 * (smooth((xx - 1030)/60)*smooth((yy - 760)/60)*(1-smooth((yy - 920)/90)))
    inv = np.array([cv2.invertAffineTransform(np.array(m)) for m in cfg["matrices"]])
    horizontal = smooth((xx - 150)/850)
    lower = smooth((yy - 1150)/220)*np.maximum(0, 1-np.abs(xx-570)/420)
    def coord(row, y, weight):
        values = [m[row, 0]*xx + m[row, 1]*y + m[row, 2] for m in inv]
        return ((values[0]*(1-horizontal) + values[1]*horizontal)*(1-weight) + values[2]*weight)
    vx = coord(0, yy, lower)
    vy = coord(1, yy, lower)
    lower_end = np.maximum(0, 1-np.abs(xx-570)/420)
    vy += smooth((yy-1260)/270)*(wide_map[0].shape[0]-1-coord(1, 1530, lower_end))
    wide_coords = [cv2.remap(axis, vx.astype(np.float32), vy.astype(np.float32),
                             cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for axis in wide_map]
    wanted = cv2.remap(new, *wide_coords, cv2.INTER_LINEAR)
    old = decode(part)
    color = wanted[..., :3].astype(np.float32)
    valid = (wanted[..., 3] > 200) & (old[..., 3] > 128)
    # Extend adjacent true colors to the existing feathered outer edges.
    iy, ix = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    use = old[..., 3] > 0
    old[use, :3] = color[iy, ix][use]
    encode(part, old)


def painted_expression(pid):
    return (pid.startswith(EXPRESSION_PREFIXES) or any(
        item in pid for item in ("_smile", "_surprise", "_k1", "_k2", "_k3", "_k4")
    ) or pid in HIDDEN_PAINT)


def revise_parts(rig, new):
    original = cv2.imread(str(ORIGINAL), cv2.IMREAD_UNCHANGED)
    wide = cv2.imread(str(WIDE), cv2.IMREAD_COLOR)
    near_map = alignment(original, new, np.array([[.814,.007,196.13],[-.007,.814,-26.687]]))
    wide_map = alignment(wide, new, np.array([[1.177,.006,-4.639],[-.006,1.177,-1.317]]))
    aligned = cv2.remap(new, *near_map, cv2.INTER_LINEAR)
    field = color_field(original, aligned)

    for part in rig["parts"]:
        pid = part["id"]
        if part.get("maskOnly"):
            continue
        if pid == "frame_extension":
            wide_texture(part, new, wide_map)
            continue
        old = decode(part)
        x, y, w, h = part["bbox"]
        yy, xx = np.indices((h, w))
        xx = np.clip(xx+x, 0, original.shape[1]-1)
        yy = np.clip(yy+y, 0, original.shape[0]-1)
        old_rgb = old[..., :3].astype(np.float32)
        neutral = original[yy, xx, :3].astype(np.float32)
        wanted = aligned[yy, xx]
        correction = field[yy, xx]
        corrected = old_rgb + correction
        if not painted_expression(pid):
            # Transfer the submitted pixels when this texture visibly owns
            # the reference pixel. A separate color transfer keeps repaired,
            # occluded and disoccluded pieces consistent with their neighbors.
            ownership = np.clip((32 - np.max(np.abs(old_rgb-neutral), axis=2))/25, 0, 1)
            agreement = np.max(np.abs(wanted[..., :3].astype(np.float32)-neutral-correction), axis=2)
            registration = np.clip((65-agreement)/40, 0, 1)
            weight = ownership * registration
            weight *= (wanted[..., 3] > 225) & (original[yy, xx, 3] > 225)
            corrected = corrected*(1-weight[..., None]) + wanted[..., :3]*weight[..., None]
        use = old[..., 3] != 0
        old[use, :3] = np.rint(np.clip(corrected[use], 0, 255)).astype(np.uint8)
        encode(part, old)


def retexture(html):
    prefix, _, tail = html.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(tail)
    new = cv2.imread(str(SOURCE), cv2.IMREAD_UNCHANGED)
    if new is None or new.shape != (1202, 1309, 4):
        raise ValueError("Expected the supplied 1309×1202 RGBA artwork.")
    revise_parts(rig, new)
    return prefix + "window.__RIG__=" + json.dumps(rig, separators=(",", ":")) + tail[end:]
