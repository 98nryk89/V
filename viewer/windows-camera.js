function setupWebcamPicker(input, status, {allowChromeDefault = false} = {}) {
  const devices = navigator.mediaDevices;
  const picker = document.getElementById('cameraDevice');
  const refresh = document.getElementById('refreshCameras');
  const allow = document.getElementById('allowCameras');
  const start = document.getElementById('start');
  const stop = document.getElementById('stop');
  let listing = 0;
  let busy = false;
  let permissionChecked = false;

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
      const identified = picker.options.length > 1;
      allow.hidden = identified || (!cameras.length && !allowChromeDefault) || permissionChecked;
      if (allowChromeDefault && (identified || permissionChecked)) {
        picker.add(new Option('Chromeの既定カメラ（外付けに設定済みの場合）', 'chrome-default'));
      }
      if (Array.from(picker.options).some(option => option.value === selected)) picker.value = selected;
      if (!picker.value && !busy && !input.running) {
        status(identified
          ? '外付けカメラを選択して「開始」を押してください。'
          : permissionChecked ? 'Chromeがカメラ名を取得できませんでした。外付けをChromeの既定に設定してから、一覧で「Chromeの既定カメラ」を選んでください。'
            : cameras.length ? '初回のカメラ許可を行ってください。'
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
    if (busy || input.running) return;
    busy = true;
    updateControls();
    let probe;
    try {
      probe = await devices.getUserMedia({video: true, audio: false});
      permissionChecked = allowChromeDefault;
      await listCameras();
      if (!picker.value) status(picker.options.length > (allowChromeDefault ? 2 : 1)
        ? '一覧から外付けカメラを選択してください。'
        : '外付けが一覧にない場合は、Chromeの設定で外付けを既定にしてください。');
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
