"""Rebuild the isolated MOTION-5 visual revision from the pinned baseline assets."""
import base64
import copy
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from live2d_ai.build import make_mesh
from live2d_ai.decompose import poly_mask
from live2d_ai.headmodel import HeadModel

DIST = ROOT / "dist"
MODEL = "owl_prince_iphone_motion_v5_visual.html"
BASE_MODEL = "owl_prince_iphone_motion_v5.html"
VERSION = "MOTION-5 VISUAL"
SPEC = ROOT / "projects/owl_prince"
HEAD = HeadModel(str(SPEC / "head_model.json"))
RIG_SPEC = json.loads((SPEC / "rig_spec.json").read_text())["parts"]
SOURCE = cv2.imread(str(ROOT / "samples/ref12.png"), cv2.IMREAD_UNCHANGED)
SHAPE = SOURCE.shape[:2]


def decode(part):
    png = base64.b64decode(part["tex"].split(",", 1)[1])
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)


def encode(part, pixels):
    ok, png = cv2.imencode(".png", pixels)
    if not ok:
        raise ValueError(f"Could not encode {part['id']}")
    part["tex"] = "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def full(part):
    x, y, w, h = part["bbox"]
    pixels = np.zeros((*SHAPE, 4), np.uint8)
    pixels[y:y+h, x:x+w] = decode(part)
    return pixels


def rebuild(part, pixels, geometry):
    x, y, w, h = cv2.boundingRect(pixels[..., 3].copy())
    x, y, w, h = x-2, y-2, w+4, h+4
    crop = pixels[y:y+h, x:x+w]
    mesh = make_mesh(crop[..., 3] / 255, x, y, RIG_SPEC[geometry].get("mesh_step", 12))
    if depth := RIG_SPEC[geometry].get("depth"):
        spec = depth.copy()
        layer = spec.pop("layer")
        vx, vy = np.array(mesh["verts"]).reshape(-1, 2).T
        mesh["z"] = np.round(HEAD.z(vx, vy, layer, **spec), 2).tolist()
    part.update(mesh=mesh, bbox=[x, y, w, h])
    encode(part, crop)


def mask(points):
    return poly_mask(SHAPE, points)


def neck_backing(parts):
    neck = parts["neck"]
    x0, y0, x1, y1 = 455, 475, 688, 650
    roi = np.s_[y0:y1, x0:x1]
    skin = cv2.imread(str(ROOT / "samples/skin_layer_aligned.png"))[roi]
    # Use chromatic skin seeds from the aligned layer. The layer is RGB with
    # a baked neutral checkerboard outside the neck.
    blue, _, red = skin.astype(np.int16).transpose(2, 0, 1)
    seed = (red - blue > 24) & (red >= 180) & (blue >= 107)
    _, (iy, ix) = ndimage.distance_transform_edt(~seed, return_indices=True)
    backing = np.zeros_like(SOURCE)
    backing[roi][:, :, :3] = cv2.GaussianBlur(skin[iy, ix], (0, 0), 1.5)
    backing[..., 3] = np.rint(mask([
        [477, 476], [666, 476], [673, 499], [675, 528], [678, 553],
        [674, 569], [659, 587], [628, 617], [575, 644], [530, 627],
        [503, 605], [481, 582], [465, 566], [470, 549], [471, 524],
    ]) * 255).astype(np.uint8)
    layer = copy.deepcopy(neck)
    layer.update(id="neck_underlap", z=-0.1)
    rebuild(layer, backing, "neck")
    return layer


def continue_hair(parts):
    hair = parts["hair_head"]
    pixels = full(hair)
    base = pixels.copy()
    # These narrow areas follow the edge of the dark strands entering the
    # mask/ribbon join and the silver lock descending in front of the ribbon.
    # Follow those strands upstream to sample colour and linework.
    strips = [
        ([(716, 312), (744, 318), (759, 337), (757, 355), (727, 347), (714, 333)], -13, -13),
        ([(725, 339), (743, 342), (751, 362), (753, 384), (749, 409),
          (745, 434), (738, 451), (728, 458), (731, 432), (735, 408),
          (736, 380), (732, 363)], -11, -9),
    ]
    for contour, dx, dy in strips:
        a = mask(contour)
        yy, xx = np.nonzero((a > 0) & (base[..., 3] < 250))
        for offset_x, offset_y in [(dx, dy), (2*dx, 2*dy), (-18, -3)]:
            donor = base[yy + offset_y, xx + offset_x]
            opacity = np.rint(a[yy, xx] * donor[:, 3]).astype(np.uint8)
            use = (donor[:, 3] >= 220) & (opacity > pixels[yy, xx, 3])
            pixels[yy[use], xx[use], :3] = donor[use, :3]
            pixels[yy[use], xx[use], 3] = opacity[use]
    return pixels


def collar_backing(parts):
    body = parts["body"]
    original = full(body)
    backing = np.zeros_like(SOURCE)
    # Short continuations behind the collar's outer turns, where the hair
    # moves away from the jacket. Sample the collar and jacket on each side.
    for contour, dx in [
        ([(470, 554), (483, 560), (493, 581), (506, 608), (488, 620),
          (474, 606), (465, 580)], 9),
        ([(648, 563), (664, 552), (682, 565), (680, 588), (655, 612),
          (636, 613), (642, 589)], -15),
    ]:
        alpha = mask(contour)
        yy, xx = np.nonzero(alpha > 0)
        for dy in (0, 5):
            donor = original[yy + dy, xx + dx]
            a = np.rint(alpha[yy, xx] * donor[:, 3]).astype(np.uint8)
            use = (donor[:, 3] > 225) & (a > backing[yy, xx, 3])
            backing[yy[use], xx[use]] = donor[use]
            backing[yy[use], xx[use], 3] = a[use]
    layer = copy.deepcopy(body)
    layer.update(id="collar_underlap", z=-0.05)
    rebuild(layer, backing, "body")
    return layer


def repair_ribbon(parts):
    part = parts["ribbon"]
    x, y, w, h = part["bbox"]
    pixels = decode(part)
    # The chain's inner holes are transparent. Restore only the missing
    # ribbon underneath them and the small interior hole in its upper fold.
    chain = mask([(760, 369), (777, 367), (780, 520), (781, 557),
                  (762, 565), (755, 487), (756, 414)])
    fold = mask([(817, 274), (844, 274), (846, 288), (815, 289)])
    roi = np.s_[y:y+h, x:x+w]
    region = ((chain + fold)[roi] > 0.5) & (SOURCE[roi][..., 3] > 245)
    missing = region & (pixels[..., 3] < 245)
    seeds = pixels[..., 3] >= 250
    _, (iy, ix) = ndimage.distance_transform_edt(~seeds, return_indices=True)
    colors = pixels[iy, ix, :3]
    filled = cv2.inpaint(colors, missing.astype(np.uint8), 3, cv2.INPAINT_TELEA)
    pixels[missing, :3] = filled[missing]
    pixels[missing, 3] = 255
    encode(part, pixels)


EYES = {
    "L": {
        "iris": [(460, 376), (499, 376), (502, 381), (500, 386), (498, 391),
                 (493, 394), (482, 396), (474, 395), (468, 392), (464, 387), (462, 383)],
        "opening": [(439, 382), (457, 377), (480, 375), (498, 377), (513, 381),
                    (522, 385), (514, 391), (495, 396), (476, 398), (455, 393)],
        "lash": [(424, 381), (435, 378), (442, 374), (453, 371), (477, 371),
                 (494, 373), (508, 376), (522, 382), (528, 387), (518, 385),
                 (505, 381), (493, 378), (477, 378), (465, 378), (449, 381), (435, 384)],
        "fragment": [(423, 380), (439, 377), (443, 381), (435, 385), (424, 384)],
    },
    "R": {
        "iris": [(615, 369), (651, 365), (653, 370), (651, 376), (649, 382),
                 (645, 386), (635, 388), (624, 387), (619, 384), (616, 380)],
        "opening": [(602, 378), (616, 370), (634, 366), (654, 365), (675, 369),
                    (682, 373), (671, 382), (650, 389), (630, 390), (614, 387)],
        "lash": [(593, 382), (604, 372), (618, 365), (634, 361), (654, 360),
                 (674, 362), (683, 366), (697, 366), (692, 371), (680, 373),
                 (674, 370), (658, 367), (644, 367), (630, 368), (618, 371),
                 (608, 375), (601, 380)],
        "fragment": [(685, 365), (700, 365), (698, 370), (686, 371)],
    },
}


def repair_eyes(parts, hair):
    tips = []
    for side, contours in EYES.items():
        iris = parts[f"eye{side}_iris"]
        white = parts[f"eye{side}_white"]
        lash = parts[f"eye{side}_lash"]
        clip = parts[iris["clip"]]
        opening = mask(contours["opening"])
        iris_alpha = mask(contours["iris"])
        lash_alpha = mask(contours["lash"])
        fragment = (mask(contours["fragment"]) > 0.2) & (hair[..., 3] > 128)
        # Lift only the dark line mixed into the hair cutout.
        fragment &= SOURCE[..., :3].max(axis=2) < 105
        x, y, w, h = cv2.boundingRect(fragment.astype(np.uint8))
        if w:
            box = np.s_[y-4:y+h+4, x-4:x+w+4]
            hair[box][..., :3] = cv2.inpaint(hair[box][..., :3].copy(),
                                           fragment[box].astype(np.uint8), 2, cv2.INPAINT_TELEA)

        colors = SOURCE[..., :3].copy()
        x, y, w, h = cv2.boundingRect((opening > 0).astype(np.uint8))
        box = np.s_[y-2:y+h+2, x-2:x+w+2]
        # Preserve the original iris pattern. A small luminance-only correction
        # restores local contrast without shifting the lavender hue.
        lab = cv2.cvtColor(colors[box], cv2.COLOR_BGR2LAB)
        light = lab[..., 0].astype(np.float32)
        detail = light - cv2.GaussianBlur(light, (0, 0), 0.72)
        lab[..., 0] = np.clip(light + np.clip(detail * 0.26, -6, 6), 0, 255)
        sharp = colors.copy()
        sharp[box] = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        rebuild(iris, np.dstack((sharp, np.rint(iris_alpha * 255).astype(np.uint8))), iris["id"])

        # Remove iris colours from the stationary eye interior, retaining
        # original sclera outside the moving iris and shading under the lid.
        inner = colors[box].copy()
        rgb = inner.astype(np.int16)
        a = iris_alpha[box]
        sclera = (opening[box] > 0.7) & (a < 0.01) & (rgb.min(axis=2) > 115)
        sclera &= (rgb[..., 0] - rgb[..., 2] < 10)
        _, (iy, ix) = ndimage.distance_transform_edt(~sclera, return_indices=True)
        backing = cv2.GaussianBlur(inner[iy, ix], (0, 0), 1.4)
        replace = (cv2.dilate(a, np.ones((3, 3), np.uint8)) > 0.15) & (opening[box] > 0)
        inner[replace] = backing[replace]
        white_pixels = full(white)
        use = opening[box] > 0.08
        white_pixels[box][use, :3] = inner[use]
        white_pixels[box][use, 3] = np.maximum(white_pixels[box][use, 3],
                                               np.rint(opening[box][use] * 255).astype(np.uint8))
        rebuild(white, white_pixels, white["id"])
        # The outermost tips fall beyond the blink patches. Keep those
        # pixels on the same eye transform, and fade them as that eyelid closes.
        columns = np.arange(SHAPE[1])
        outer = columns < 438 if side == "L" else columns >= 690
        alpha = np.rint(lash_alpha * 255).astype(np.uint8)
        tip = copy.deepcopy(lash)
        tip.update(id=f"eye{side}_lash_tip")
        tip["effects"].extend([
            {"type": "opacity", "param": f"Eye{side}Open", "map": [[0.86, 0], [0.89, 1]]},
            {"type": "opacity", "param": "Smile", "map": [[0, 1], [1, 0]]},
            {"type": "opacity", "param": "Surprise", "map": [[0, 1], [1, 0]]},
        ])
        rebuild(tip, np.dstack((colors, np.where(outer, alpha, 0))), lash["id"])
        tips.append(tip)
        rebuild(lash, np.dstack((colors, np.where(outer, 0, alpha))), lash["id"])
        # The clip moves with the eyelid; the iris retains its existing gaze offsets.
        update = np.rint(opening * 255).astype(np.uint8)
        clip_pixels = full(clip)
        clip_pixels[..., 3] = update
        rebuild(clip, clip_pixels, white["id"])
        clip["effects"] = copy.deepcopy(white["effects"])
    return tips


def main():
    original = (DIST / BASE_MODEL).read_text(encoding="utf-8")
    prefix, _, rest = original.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(rest)
    parts = {part["id"]: part for part in rig["parts"]}
    rig["parts"].extend((neck_backing(parts), collar_backing(parts)))
    hair = continue_hair(parts)
    repair_ribbon(parts)
    rig["parts"].extend(repair_eyes(parts, hair))
    x, y, w, h = parts["hair_head"]["bbox"]
    encode(parts["hair_head"], hair[y:y+h, x:x+w])
    html = prefix + "window.__RIG__=" + json.dumps(rig, separators=(",", ":")) + rest[end:]
    html = (html.replace("MOTION-5｜", VERSION + "｜")
            .replace("上向きの黒目移動はOFF。横移動の幅を1.5倍にし、小さな口の動きにも反応します。",
                     "首、髪と飾りの境目、まつげ、黒目を整えた版です。")
            .replace("!=='MOTION-5'", f"!=='{VERSION}'")
            .replace("実行版 MOTION-5 ／", f"実行版 {VERSION} ／")
            .replace(BASE_MODEL, MODEL))
    (DIST / MODEL).write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
