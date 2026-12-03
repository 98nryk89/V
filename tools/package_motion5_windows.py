"""Build the Windows Chrome release from the CRYSTAL model and bridge."""
import json
from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from export_motion5_crystal_repair import MODEL as CRYSTAL_MODEL, VERSION as CRYSTAL_VERSION
from export_motion5_visual_repair import DIST, ROOT

MODEL = "owl_prince_motion5_windows.html"
VERSION = "MOTION-5 WINDOWS"
RELEASE = "5.1.0"
FOLDER = "Lunaris_MOTION5_WINDOWS"
TRACKER = "tracking_webcam_windows.js"


def replace(text, old, new):
    if old not in text:
        raise ValueError(f"Release input changed: {old}")
    return text.replace(old, new, 1)


def model_html(source):
    source = source.replace(CRYSTAL_VERSION, VERSION).replace(CRYSTAL_MODEL, MODEL)
    source = source.replace("起動.command", "Start-Lunaris.cmd").replace("iPhone動作設定版", "Windows Chrome版")
    source = source.replace("リボン先端のクリスタルと金具を切り直した版です。",
                            "iPhoneまたは外付けWebカメラでトラッキングできます。")
    source = replace(source, '<div><button id="start">', '''<div id="cameraControls" hidden>
<label>使用するカメラ <select id="cameraDevice"><option value="">外付けカメラを選択</option></select></label>
<button id="refreshCameras">一覧を更新</button>
<button id="allowCameras" hidden>初回のカメラ許可</button>
<p>初回の許可ではChromeの既定カメラを短時間使って一覧を取得します。内蔵カメラを使いたくない場合は、先にChromeのカメラ設定で外付けを既定にしてください。</p>
</div>
<div><button id="start">''')
    source = replace(source, "await tr.start(this.video,this.status);",
                     "await tr.start(this.video,this.status,this.deviceId);")
    source = replace(source, "tracking_webcam_legacy.js':'", f"{TRACKER}':'")
    source = replace(source, " const syncOptions=", ''' const cameraPanel=$('cameraControls');
 cameraPanel.hidden=source!=='webcam';
 const webcam=source==='webcam'?setupWebcamPicker(input,status):null;
 if(webcam)$('verifiedVersion').textContent='実行版 MOTION-5 WINDOWS ／ 外付けWebカメラ';
 const syncOptions=''')
    source = replace(source, " async function start(){\n  $('start')", " async function start(){\n  if(webcam)return webcam.start();\n  $('start')")
    source = replace(source, "$('stop').onclick=()=>input.stop();", "$('stop').onclick=()=>webcam?webcam.stop():input.stop();")
    source = replace(source, "}else status('開始を押すとWebカメラを起動します');", "}")
    source = replace(source, "<script>\n(async()=>{",
                     "<script>\n" + (ROOT / "viewer/windows-camera.js").read_text() + "</script>\n<script>\n(async()=>{")
    return source


def tracker_js(source):
    return replace(source, """async start(video, onStatus = () => {}) {
      onStatus('カメラを起動中…');
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: 'user' }, audio: false });""",
                   """async start(video, onStatus, deviceId) {
      if (!deviceId) throw new Error('外付けカメラを選択してください。');
      onStatus('カメラを起動中…');
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, deviceId: { exact: deviceId } },
        audio: false,
      });""")


def chrome_launcher(source):
    return replace(source, "else if(process.platform==='win32')launch('explorer.exe',[url]);", """else if(process.platform==='win32'){
    // cmd's start command resolves Chrome through Windows App Paths.
    // The only caller supplies the fixed local setup URL.
    launch(process.env.ComSpec || 'cmd.exe',['/d','/c','start','chrome.exe',url]);
    console.log('If Chrome does not open, open this URL in Google Chrome: '+url);
  }""")


def setup_page(source):
    source = source.replace('MacとiPhoneを同じWi-Fiにつなぎます。', 'Windows PCとiPhoneを同じローカルネットワークにつなぎます。PCは有線LANでも使えます。')
    source = source.replace('MacのIPではありません。', 'iPhone側に表示されたアドレスを入力します。')
    source = source.replace('起動.command', 'Start-Lunaris.cmd')
    return replace(source, '<section><h2>1．iPhoneを準備', f'''<section><h2>外付けWebカメラを使う</h2>
<p>USBカメラを接続し、モデル画面でカメラを選択してください。</p>
<a class="button" href="/{MODEL}?source=webcam" target="_blank" rel="noopener">外付けWebカメラでモデルを開く</a></section>
<section><h2>1．iPhoneを準備''')


def main():
    output = DIST / "lunaris_motion5_windows.zip"
    with ZipFile(DIST / "lunaris_iphone_motion_v5_crystal_mac.zip") as base, ZipFile(output, "w") as archive:
        files = {}
        for entry in base.infolist():
            name = entry.filename.split("/", 1)[1]
            if name in {"MANIFEST.json", "使い方.txt", "起動.command"}:
                continue
            data = base.read(entry)
            if name == f"html/{CRYSTAL_MODEL}":
                name, data = f"html/{MODEL}", model_html(data.decode()).encode()
            elif name == "html/tracking_webcam_legacy.js":
                name, data = f"html/{TRACKER}", tracker_js(data.decode()).encode()
            elif name in {"html/owl_prince_iphone_test.html", "bridge/portable/server.js",
                          "bridge/portable/ui/index.html", "bridge/package.json"}:
                source = data.decode().replace(CRYSTAL_MODEL, MODEL).replace(CRYSTAL_VERSION, VERSION).replace("5.0.2", RELEASE)
                data = (setup_page(source) if name.endswith("/index.html") else source).encode()
            elif name == "bridge/portable/run.js":
                data = chrome_launcher(data.decode()).encode()
            files[name] = data
        files["bridge/portable/model-identity.json"] = (json.dumps({
            "modelSha256": sha256(files[f"html/{MODEL}"]).hexdigest()
        }) + "\n").encode()
        launcher = (ROOT / "kamikan-bridge/portable-windows/Start-Lunaris.cmd").read_text()
        files["Start-Lunaris.cmd"] = launcher.replace("\n", "\r\n").encode("ascii")
        files["使い方.txt"] = (ROOT / "docs/motion5-windows.md").read_text().replace("\n", "\r\n").encode("utf-8-sig")
        manifest = {"version": RELEASE, "modelVersion": VERSION,
                    "files": {name: sha256(data).hexdigest() for name, data in files.items()}}
        files["MANIFEST.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode()
        for name, data in sorted(files.items()):
            entry = ZipInfo(f"{FOLDER}/{name}")
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        assert all(sha256(archive.read(f"{FOLDER}/{name}")).hexdigest() == digest
                   for name, digest in manifest["files"].items())


if __name__ == "__main__":
    main()
