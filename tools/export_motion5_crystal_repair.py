"""Move the lower ribbon pendant's original pixels onto its chain layer."""
import json

import cv2
import numpy as np

from export_motion5_visual_repair import (
    DIST, MODEL as VISUAL_MODEL, SOURCE, VERSION as VISUAL_VERSION,
    encode, full, mask, rebuild,
)

MODEL = "owl_prince_iphone_motion_v5_crystal.html"
VERSION = "MOTION-5 CRYSTAL"


def repair_pendant(parts):
    ribbon, chain = parts["ribbon"], parts["orn_chain"]
    cloth, pendant = full(ribbon), full(chain)
    # Trace the small connector above the ribbon edge, its ring, and the
    # crystal below it. Width includes the dark metal rim and soft source edge.
    contour = mask([
        (776, 509), (781, 510), (784, 514), (784, 518), (781, 522),
        (783, 525), (780, 529), (780, 535), (781, 539), (785, 543),
        (786, 554), (784, 561), (782, 565), (785, 573), (791, 585),
        (792, 590), (788, 599), (782, 612), (777, 622), (773, 622),
        (769, 613), (764, 602), (756, 590), (756, 586), (763, 576),
        (771, 564), (771, 560), (770, 554), (772, 548), (772, 541),
        (773, 535), (776, 529), (776, 523), (773, 520), (771, 516),
        (771, 513),
    ])
    yy, xx = np.indices(contour.shape)
    # Retain the ribbon visible through the upper link's opening.
    hole = mask([(777, 513), (780, 514), (781, 517), (779, 520), (777, 518)])
    alpha = np.rint(SOURCE[..., 3] * contour * (1 - hole)).astype(np.uint8)
    target = contour > 0
    pendant[target, :3] = SOURCE[target, :3]
    pendant[target, 3] = np.maximum(alpha[target], pendant[target, 3])

    # Follow the diagonal hem across the connector. Below it the old cloth
    # coverage is a copy of the metal and gem edges.
    hem_y = 547 - 0.58 * (xx - 776)
    near_hem = (yy >= 542) & (yy < 553) & (xx >= 771) & (xx <= 785)
    near_ring = (yy >= 553) & (yy < 570) & (xx >= 767) & (xx <= 789)
    near_crystal = (yy >= 570) & (yy <= 623) & (xx >= 754) & (xx <= 794)
    below = (near_hem | near_ring | near_crystal) & (yy > hem_y + 1)
    cloth[below] = 0

    above = (contour > 0.04) & (yy <= hem_y + 1)
    # Shift along the gold trim to reconstruct fabric behind the chain and
    # continue the hem instead of dragging its edge across the open gap.
    donor_y = yy[above] + 7
    donor_x = xx[above] - 13
    cloth[above] = cloth[donor_y, donor_x]
    # Blend the narrow repaired cloth band at its outer edge.
    strip = np.s_[507:554, 768:788]
    repair = (above[strip] & (cloth[strip][..., 3] > 220)).astype(np.uint8)
    rgb = cloth[504:558, 764:793, :3].copy()
    smooth_mask = np.zeros(rgb.shape[:2], np.uint8)
    smooth_mask[3:50, 4:24] = repair
    smooth = cv2.inpaint(rgb, smooth_mask, 2, cv2.INPAINT_TELEA)
    fabric = cloth[strip]
    fabric[repair > 0, :3] = np.rint(
        fabric[repair > 0, :3] * 0.7 + smooth[3:50, 4:24][repair > 0] * 0.3
    ).astype(np.uint8)

    # The previous cut also left a hole behind the middle crystal, within
    # the cloth silhouette. Restore that backing so the chain can swing clear.
    box = np.s_[451:515, 755:799]
    cloth_box = cloth[box]
    backing = mask([(772, 453), (783, 456), (794, 476), (793, 491),
                    (781, 514), (767, 509), (760, 487), (762, 468)])[box]
    missing = backing > 0.05
    restored = cv2.inpaint(cloth_box[..., :3].copy(), missing.astype(np.uint8), 4, cv2.INPAINT_TELEA)
    cloth_box[missing, :3] = restored[missing]
    cloth_box[missing, 3] = 255

    x, y, w, h = ribbon["bbox"]
    encode(ribbon, cloth[y:y+h, x:x+w])
    rebuild(chain, pendant, "orn_chain")


def main():
    html = (DIST / VISUAL_MODEL).read_text(encoding="utf-8")
    prefix, _, rest = html.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(rest)
    repair_pendant({part["id"]: part for part in rig["parts"]})
    revised = prefix + "window.__RIG__=" + json.dumps(rig, separators=(",", ":")) + rest[end:]
    revised = (revised.replace(VISUAL_MODEL, MODEL).replace(VISUAL_VERSION, VERSION)
               .replace("首、髪と飾りの境目、まつげ、黒目を整えた版です。",
                        "リボン先端のクリスタルと金具を切り直した版です。"))
    (DIST / MODEL).write_text(revised, encoding="utf-8")


if __name__ == "__main__":
    main()
