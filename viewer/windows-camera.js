function setupWebcamPicker(input, status) {
  const devices = navigator.mediaDevices;
  const picker = document.getElementById('cameraDevice');
  const refresh = document.getElementById('refreshCameras');
  const allow = document.getElementById('allowCameras');
  const start = document.getElementById('start');
  const stop = document.getElementById('stop');
  let listing = 0;
  let busy = false;

  async function listCameras() {
    const request = ++listing;
    const selected = picker.value;
    if (!devices?.enumerateDevices) {
      status('起動ファイルから開いたChromeの接続画面を使ってください。');
      return;
    }
    try {
      const cameras = (await devices.enumerateDevices()).filter(device => device.kind === 'videoinput');
      if (request !== listing) return;
      picker.replaceChildren(new Option('外付けカメラを選択', ''));
      cameras.forEach((camera, index) => {
        if (camera.deviceId) picker.add(new Option(camera.label || `カメラ ${index + 1}`, camera.deviceId));
      });
      allow.hidden = picker.options.length > 1 || !cameras.length;
      if (Array.from(picker.options).some(option => option.value === selected)) picker.value = selected;
      if (!picker.value && !busy && !input.running) {
        status(picker.options.length > 1
          ? '外付けカメラを選択して「開始」を押してください。'
          : cameras.length ? '初回のカメラ許可を行うとカメラを選択できます。'
            : 'カメラが見つかりません。USB接続とWindowsのカメラ権限を確認してください。');
      }
    } catch (error) {
      if (request === listing) status('カメラ一覧を取得できません: ' + error.message);
    }
  }

  function updateControls() {
    allow.disabled = busy || input.running;
    picker.disabled = busy || input.running;
    refresh.disabled = busy || input.running;
    start.disabled = busy || input.running || !picker.value;
    stop.disabled = busy || !input.running;
  }

  const refreshList = async () => {
    await listCameras();
    updateControls();
  };
  picker.onchange = updateControls;
  refresh.onclick = refreshList;
  allow.onclick = async () => {
    busy = true;
    updateControls();
    let probe;
    try {
      probe = await devices.getUserMedia({video: true, audio: false});
      await listCameras();
      status('一覧から外付けカメラを選択してください。');
    } catch (error) {
      status('カメラの許可を取得できません。ChromeとWindowsの設定を確認してください。');
    } finally {
      probe?.getTracks().forEach(track => track.stop());
      busy = false;
      updateControls();
    }
  };
  devices?.addEventListener('devicechange', () => { if (!busy) void refreshList(); });
  void refreshList();

  return {
    async start() {
      if (busy || input.running || !picker.value) return;
      busy = true;
      updateControls();
      input.deviceId = picker.value;
      try {
        await input.start();
        input.video.srcObject?.getVideoTracks().forEach(track => track.addEventListener('ended', () => {
          input.stop();
          void refreshList().then(() => status('カメラの接続が切れました。USB接続を確認し、選び直してください。'));
        }, {once: true}));
        await listCameras();
      } catch (error) {
        if (error.name === 'NotAllowedError') {
          status('ChromeとWindowsの設定でカメラへのアクセスを許可してください。');
        } else if (error.name === 'NotFoundError' || error.name === 'OverconstrainedError') {
          await listCameras();
          status('選択したカメラに接続できません。USB接続を確認し、選び直してください。');
        } else {
          status('カメラを開始できません: ' + error.message);
        }
      } finally {
        busy = false;
        updateControls();
      }
    },
    stop() {
      input.stop();
      updateControls();
    },
  };
}
