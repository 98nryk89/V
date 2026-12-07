"""Restore the outer left tassel and add light, vertical-driven sleeve sway."""
import json
from zipfile import ZipFile

from export_motion5_nari_accessories import CUTS, attach
from export_motion5_nari_base_front import SCALE, TX
from export_motion5_webcam import DIST, OUTPUT, write_zip

OUTER_TASSEL = ((318, 719), [[
    (315, 716), (321, 716), (324, 724), (323, 735), (320, 744),
    (321, 752), (318, 764), (325, 770), (319, 780), (317, 788),
    (321, 797), (319, 807), (321, 823), (323, 845), (325, 874),
    (328, 907), (331, 949), (332, 966), (324, 972), (293, 972),
    (276, 967), (267, 962), (269, 944), (275, 916), (282, 884),
    (290, 852), (298, 819), (302, 807), (302, 797), (305, 789),
    (307, 781), (302, 774), (299, 769), (310, 761), (311, 751),
    (313, 743), (310, 735), (313, 726),
]])


def apply_costume_motion(rig):
    cuts = {name: value for name, value in CUTS.items() if name != "watch"}
    cuts["tasselL_outer"] = OUTER_TASSEL
    attach(rig, cuts, motion_templates={"tasselL_outer": "tasselL"})
    body = next(part for part in rig["parts"] if part["id"] == "nari_original_lower_body")
    # Reuse the runtime's existing vertical-motion spring. Fade the
    # deflection toward the body so the chest, hair and watch stay fixed.
    for inner, outer, direction in ((305, 68, -1), (1072, 1244, 1)):
        body["effects"].insert(0, {
            "type": "translate", "param": "PhysSleeve",
            "map": [[-1, -direction, -4], [1, direction, 4]],
            "weight": {"mode": "x", "from": (inner-TX)/SCALE,
                       "to": (outer-TX)/SCALE, "pow": 1.5},
        })


def main():
    with ZipFile(DIST / "lunaris_motion5_nari_original_webcam.zip") as base:
        page = base.read(OUTPUT).decode("utf-8")
    prefix, _, tail = page.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(tail)
    apply_costume_motion(rig)
    page = prefix + "window.__RIG__=" + json.dumps(rig, separators=(",", ":")) + tail[end:]
    page = page.replace("MOTION-5 NARI ORIGINAL", "MOTION-5 NARI COSTUME")
    write_zip(page.encode("utf-8"), "lunaris_motion5_nari_costume_webcam.zip")


if __name__ == "__main__":
    main()
