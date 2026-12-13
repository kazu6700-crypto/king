/* 테스트용 카메라 흉내 — getUserMedia 를 캔버스 스트림으로 바꾼다.
   · facingMode 'user'      → window.__FACE_SRC 사진(얼굴)
   · facingMode 'environment' → window.__QR_SRC (QR 이미지 data URL), 없으면 얼굴
   · __FACE_SRC 를 '' 로 두면 빈 화면(얼굴 없음) */
window.__FACE_SRC = '/tmp/testfaces/face_a.jpg';
window.__FACE_CACHE = {};
window.__QR_SRC = '';

navigator.mediaDevices.getUserMedia = async function (c) {
  const mode = (c && c.video && c.video.facingMode) || 'user';
  const cv = document.createElement('canvas');
  cv.width = 480; cv.height = 640;
  const ctx = cv.getContext('2d');
  window.__drawCam = async function () {
    const useQr = (mode === 'environment') && !!window.__QR_SRC;
    const src = useQr ? window.__QR_SRC : window.__FACE_SRC;
    ctx.fillStyle = useQr ? '#ffffff' : '#101624';
    ctx.fillRect(0, 0, 480, 640);
    if (!src) return;
    let img = window.__FACE_CACHE[src];
    if (!img) {
      img = new Image();
      img.src = src;
      try { await img.decode(); } catch (e) { return; }
      window.__FACE_CACHE[src] = img;
    }
    if (useQr) {
      ctx.imageSmoothingEnabled = false;   // QR 격자가 뭉개지지 않게 — 원본 픽셀 크기 그대로 가운데에
      let w = img.width, h = img.height;
      if (w > 460) { const k = 460 / w; w = Math.round(w * k); h = Math.round(h * k); }
      ctx.drawImage(img, Math.round((480 - w) / 2), Math.round((640 - h) / 2), w, h);
      ctx.imageSmoothingEnabled = true;
    } else {
      const s = Math.min(img.width, img.height);
      ctx.drawImage(img, (img.width - s) / 2, (img.height - s) / 2, s, s, 0, 0, 480, 640);
    }
  };
  await window.__drawCam();
  clearInterval(window.__drawTimer);
  window.__drawTimer = setInterval(() => { window.__drawCam(); }, 500);
  return cv.captureStream(12);
};
