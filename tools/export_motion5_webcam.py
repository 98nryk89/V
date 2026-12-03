"""Export a single HTML for Chrome USB webcam tracking without a local server."""
import json

from package_motion5_windows import DIST, ROOT, model_html, replace, tracker_js
from export_motion5_crystal_repair import MODEL as CRYSTAL_MODEL

OUTPUT = "lunaris_motion5_usb_webcam.html"


def main():
    html = model_html((DIST / CRYSTAL_MODEL).read_text(encoding="utf-8"))
    tracker = tracker_js((DIST / "tracking_webcam_legacy.js").read_text(encoding="utf-8"))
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
    (DIST / OUTPUT).write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
