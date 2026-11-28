"""Package the visual revision with its own model and bridge identity."""
import json
from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZipFile

from export_motion5_visual_repair import BASE_MODEL, DIST, MODEL, VERSION

BASE_ZIP = "lunaris_iphone_motion_v5_mac.zip"
OUTPUT_ZIP = "lunaris_iphone_motion_v5_visual_mac.zip"
FOLDER = "Lunaris_MOTION5_VISUAL"
RELEASE = "5.0.1"


def main(model_name=MODEL, version=VERSION, output_zip=OUTPUT_ZIP, folder=FOLDER, release=RELEASE,
         change="首、髪と飾りの境目、目尻と黒目を整えた別版です。"):
    with ZipFile(DIST / BASE_ZIP) as base, ZipFile(DIST / output_zip, "w", ZIP_DEFLATED) as output:
        digests = {}
        model = (DIST / model_name).read_bytes()
        for entry in base.infolist():
            name = entry.filename.split("/", 1)[1]
            if name == "MANIFEST.json":
                manifest_entry = entry
                continue
            data = base.read(entry)
            if name == f"html/{BASE_MODEL}":
                name, data = f"html/{model_name}", model
            elif name == "bridge/portable/model-identity.json":
                data = (json.dumps({"modelSha256": sha256(model).hexdigest()}) + "\n").encode()
            elif name in {"html/owl_prince_iphone_test.html", "bridge/portable/server.js",
                          "bridge/portable/ui/index.html", "bridge/package.json"}:
                data = (data.decode().replace(BASE_MODEL, model_name)
                        .replace("MOTION-5", version).replace("5.0.0", release)).encode()
            elif name == "使い方.txt":
                guide = data.decode("utf-8-sig")
                start, end = guide.index("【今回の変更】"), guide.index("【すでに起動.command")
                guide = (guide[:start] + "【今回の変更】\n"
                         f"{change}\n"
                         "既存の方向設定を引き継ぎます。\n\n" + guide[end:])
                start = guide.index("1. 現在のLunaris_iPhone")
                end = guide.index("【初めて使う方】")
                guide = (guide[:start] +
                         "このZIPを現在のセットとは別のフォルダに解凍し、その中の起動.commandを開きます。\n"
                         "接続画面からMOTION-5のモデルを開いてください。\n\n" + guide[end:])
                guide = guide.replace("画像・パーツ・表情・回転範囲は従来通りです。",
                                      "感度・回転範囲は従来通りです。")
                data = guide.replace("MOTION-5", version).encode("utf-8-sig")
            entry.filename = f"{folder}/{name}"
            output.writestr(entry, data)
            digests[name] = sha256(data).hexdigest()
        manifest = {"version": release, "modelVersion": version, "files": digests}
        manifest_entry.filename = f"{folder}/MANIFEST.json"
        output.writestr(manifest_entry, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    with ZipFile(DIST / output_zip) as output:
        assert output.testzip() is None
        assert all(sha256(output.read(f"{folder}/{name}")).hexdigest() == digest
                   for name, digest in digests.items())


if __name__ == "__main__":
    main()
