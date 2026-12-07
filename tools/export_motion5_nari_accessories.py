"""Separate the visible accessories from the original Nari body artwork."""
import copy
import json
from zipfile import ZipFile

import cv2
import numpy as np

from export_motion5_nari_base_front import BLEND_START, SCALE, TX, TY
from export_motion5_visual_repair import decode, encode, make_mesh
from export_motion5_webcam import DIST, OUTPUT, write_zip
from live2d_ai.decompose import poly_mask

# Source PNG coordinates. The first point set is the fixed attachment
# location, followed by the visible metal and cloth contours. Foreground
# strands crossing the watch are traced separately below.
CUTS = {
    "tasselL": ((354, 669), [[(350,667),(358,667),(360,679),(365,695),
        (366,705),(371,734),(375,764),(378,791),(381,816),
        (376,822),(349,824),(325,818),(328,789),(337,742),
        (345,707),(343,701),(347,688),(347,677)]]),
    "tasselR1": ((977, 728), [[(973,726),(982,727),(987,737),(984,744),(982,751),
        (985,759),(984,773),(989,788),(995,817),(1000,846),(1005,878),
        (993,884),(967,885),(952,879),(956,852),(960,820),(965,789),
        (968,777),(966,768),(970,756),(970,744),(967,738)]]),
    "tasselR2": ((971, 887), [[(969,885),(974,885),(974,919),(980,928),
        (978,936),(975,939),(980,949),(981,960),(986,979),(991,1009),
        (997,1049),(1002,1085),(996,1091),(966,1093),(946,1086),
        (949,1059),(955,1012),(959,982),(964,958),(963,948),
        (966,937),(961,929),(967,921)]]),
    "watch": ((896, 625), [[(893,621),(899,621),(900,635),(910,647),
        (906,655),(907,670),(925,678),(936,693),(944,710),(956,722),
        (953,738),(946,747),(946,765),(933,773),(923,787),(908,793),
        (891,800),(873,787),(862,776),(848,772),(838,758),(838,736),
        (833,727),(839,712),(841,699),(858,684),(879,675),
        (884,655),(883,645),(892,635)]]),
    "watch_gems": ((895, 784), [[(891,787),(899,787),(900,809),(896,818),
        (899,831),(905,844),(909,856),(902,870),(893,881),(885,868),
        (880,854),(886,841),(889,827),(889,815),(892,801)],
        [(910,779),(917,779),(917,797),(925,808),(925,818),
         (919,829),(913,832),(907,817),(903,808),(910,795)]]),
    "hangR3": ((1023, 757), [[(1019,751),(1029,751),(1029,765),(1030,775),
        (1026,783),(1026,792),(1033,807),(1035,816),(1028,833),
        (1032,847),(1031,862),(1039,882),(1046,901),(1039,923),
        (1029,948),(1033,967),(1032,982),(1039,993),(1035,1007),
        (1037,1020),(1036,1034),(1043,1051),(1049,1081),(1058,1123),
        (1070,1194),(1057,1200),(1027,1202),(1003,1199),(1000,1194),
        (1004,1149),(1010,1107),(1013,1074),(1017,1048),(1019,1035),
        (1017,1024),(1021,1008),(1016,996),(1022,983),(1021,974),
        (1024,964),(1022,951),(1014,931),(1007,912),(1003,902),
        (1009,887),(1018,866),(1019,855),(1018,842),(1016,834),
        (1013,819),(1013,810),(1019,795),(1020,782),(1017,773)]]),
}

HAIR = [
    [(808,682),(824,692),(846,711),(863,716),(867,722),(851,720),(831,710),(815,696)],
    [(817,726),(840,744),(858,758),(873,774),(860,768),(844,759),(825,748)],
    [(826,764),(850,777),(871,794),(892,803),(904,805),(907,809),(891,808),
     (870,801),(848,788),(830,777)],
    [(850,820),(878,837),(898,845),(915,850),(926,852),(919,855),
     (899,852),(882,847),(860,837)],
    [(878,875),(900,885),(925,897),(948,899),(965,896),(962,900),
     (944,902),(921,900),(896,892),(879,883)],
    [(931,1058),(942,1068),(949,1074),(954,1078),(945,1077),(936,1072)],
]


def attach(rig, cuts=CUTS, motion_templates=None):
    motion_templates = motion_templates or {}
    parts = {part["id"]: part for part in rig["parts"]}
    body = parts["nari_original_lower_body"]
    pixels = decode(body)
    h, w = pixels.shape[:2]
    source_shape = (h+BLEND_START, w)
    hair = np.maximum.reduce([poly_mask(source_shape, p) for p in HAIR])[BLEND_START:]
    mattes = {}
    occupied = np.zeros((h, w), np.float32)
    for name, (_, shapes) in cuts.items():
        matte = np.maximum.reduce([poly_mask(source_shape, p) for p in shapes])[BLEND_START:]
        matte *= (1-hair)
        matte = np.minimum(matte, 1-occupied)
        occupied += matte
        mattes[name] = matte

    hidden = np.uint8(occupied > .03)
    # Only the area behind a moving piece needs reconstruction. Preserve
    # the submitted image, including the uninterrupted silver strands,
    # everywhere else.
    backing = cv2.inpaint(pixels[..., :3].copy(), hidden, 5, cv2.INPAINT_TELEA)
    body_image = pixels.copy()
    body_image[hidden > 0, :3] = backing[hidden > 0]
    encode(body, body_image)
    for name, (anchor, _) in cuts.items():
        matte = mattes[name]
        alpha = np.rint(matte*pixels[..., 3]).astype(np.uint8)
        x, y, width, height = cv2.boundingRect(alpha)
        crop = pixels[y:y+height, x:x+width].copy()
        m = matte[y:y+height, x:x+width, None]
        under = backing[y:y+height, x:x+width].astype(np.float32)
        # Remove the cloth color from antialiased source edges.
        rgb = (crop[..., :3].astype(np.float32)-under*(1-m))/np.maximum(m,.03)
        crop[..., :3] = np.clip(np.rint(rgb),0,255).astype(np.uint8)
        crop[..., 3] = alpha[y:y+height, x:x+width]
        mesh = make_mesh(crop[..., 3]/255.0, x, y+BLEND_START, 5)
        coords = np.array(mesh["verts"]).reshape(-1,2)
        mesh["verts"] = ((coords-[TX,TY])/SCALE).ravel().round(3).tolist()
        moving = copy.deepcopy(parts[motion_templates.get(name, name)])
        moving.update(id="nari_sway_"+name, z=9,
                      bbox=[(x-TX)/SCALE,(y+BLEND_START-TY)/SCALE,width/SCALE,height/SCALE],
                      mesh=mesh)
        pivot = [(anchor[0]-TX)/SCALE,(anchor[1]-TY)/SCALE]
        for effect in moving["effects"]:
            if effect.get("param","").startswith("PhysTassel"):
                effect["pivot"] = pivot
                effect["weight"]["pivot"] = pivot
        encode(moving, crop)
        rig["parts"].append(moving)


def main():
    with ZipFile(DIST/"lunaris_motion5_nari_original_webcam.zip") as base:
        page = base.read(OUTPUT).decode("utf-8")
    prefix, _, tail = page.partition("window.__RIG__=")
    rig, end = json.JSONDecoder().raw_decode(tail)
    attach(rig)
    page = prefix + "window.__RIG__=" + json.dumps(rig,separators=(",",":")) + tail[end:]
    page = page.replace("MOTION-5 NARI ORIGINAL","MOTION-5 NARI SWAY")
    write_zip(page.encode("utf-8"),"lunaris_motion5_nari_sway_webcam.zip")


if __name__ == "__main__":
    main()
