"""Export a single HTML for Chrome USB webcam tracking without a local server."""
import json
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from package_motion5_windows import DIST, ROOT, model_html, replace, tracker_js
from export_motion5_crystal_repair import MODEL as CRYSTAL_MODEL

OUTPUT = "lunaris_motion5_usb_webcam.html"


def webcam_html():
    html = model_html((DIST / CRYSTAL_MODEL).read_text(encoding="utf-8"))
    tracker = tracker_js((DIST / "tracking_webcam_legacy.js").read_text(encoding="utf-8"))
    tracker = replace(tracker, "deviceId: { exact: deviceId }",
                      "...(deviceId === 'chrome-default' ? {} : { deviceId: { exact: deviceId } })")
    config = json.loads((DIST / "owl_prince_tracking_config_v5.json").read_text(encoding="utf-8"))
    config.pop("wsUrl")
    html = html.replace("MOTION-5 WINDOWS", "MOTION-5 USB WEBCAM")
    html = html.replace("Windows Chrome版", "外付けWebカメラ専用版")
    html = replace(html, "iPhoneまたは外付けWebカメラでトラッキングできます。",
                   "使用する外付けカメラを選択し、開始を押してください。")
    html = replace(html, '<label>入力 <select id="source">', '<label hidden>入力 <select id="source">')
    html = replace(html, '<details><summary>iPhone入力の確認', '<details hidden><summary>iPhone入力の確認')
    html = replace(html, '<p id="calibrationStatus" role="status">iPhoneを固定し、正面で0.3秒ほど静止してCキーで基準を記録してください。',
                   '<p id="calibrationStatus" role="status">カメラに顔を映し、正面・真顔でCキーを押してください。')
    html = replace(html, " const source=q.get('source')||'iphone';", " const source='webcam';")
    start = html.index(" let config={};")
    end = html.index(" const motionStorageKey=", start)
    html = html[:start] + " const config=" + json.dumps(config, ensure_ascii=False) + ";\n" + html[end:]
    html = replace(html, "<script>\n(async()=>{",
                   "<script>\n" + tracker + "</script>\n<script>\n(async()=>{")
    html = replace(html, "setupWebcamPicker(input,status)",
                   "setupWebcamPicker(input,status,{allowChromeDefault:true})")
    html = replace(html, "内蔵カメラを使いたくない場合は、先にChromeのカメラ設定で外付けを既定にしてください。",
                   "一覧に外付けが出ない場合は、Chromeのアドレス欄で chrome://settings/content/camera を開き、外付けを既定にしてから「Chromeの既定カメラ」を選んでください。")
    return html


def write_zip(data, filename):

    launcher = ROOT / "kamikan-bridge/portable-windows"
    files = {OUTPUT: data,
             "Start-Webcam.cmd": (launcher / "Start-Webcam.cmd").read_text().replace("\n", "\r\n").encode("ascii"),
             "Serve-Webcam.ps1": (launcher / "Serve-Webcam.ps1").read_bytes(),
             "使い方.txt": (ROOT / "docs/motion5-webcam-usb.md").read_text().replace("\n", "\r\n").encode("utf-8-sig")}
    path = DIST / filename
    with ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        assert all(archive.read(name) == content for name, content in files.items())


def main():
    data = webcam_html().encode("utf-8")
    (DIST / OUTPUT).write_bytes(data)
    write_zip(data, "lunaris_motion5_usb_webcam.zip")


if __name__ == "__main__":
    main()
