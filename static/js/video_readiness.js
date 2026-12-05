/* Client-side Video Interview Readiness Check (#1134)
   Strict privacy guarantee: All media, audio levels, luminance estimation,
   and connection latency probes run locally in the browser. Zero media or
   stream data is ever transmitted to or stored on any server. */
(function () {
  "use strict";

  const STORAGE_KEY = "video_readiness_checklist_v1";

  const startBtn = document.getElementById("startMediaCheckBtn");
  const stopBtn = document.getElementById("stopMediaCheckBtn");
  const retryBtn = document.getElementById("retryPermissionBtn");
  const testSpeakerBtn = document.getElementById("testSpeakerBtn");
  const checkConnBtn = document.getElementById("checkConnectionBtn");
  const resetChecklistBtn = document.getElementById("resetChecklistBtn");
  const mirrorToggle = document.getElementById("mirrorPreviewToggle");

  const videoEl = document.getElementById("cameraPreview");
  const placeholderEl = document.getElementById("cameraPlaceholder");
  const cameraSelect = document.getElementById("cameraSelect");
  const micSelect = document.getElementById("micSelect");

  const permissionCard = document.getElementById("permissionDeniedCard");
  const permissionHeading = document.getElementById("permissionErrorHeading");
  const permissionDetail = document.getElementById("permissionErrorDetail");

  const cameraStatusBadge = document.getElementById("cameraStatusBadge");
  const cameraResolutionText = document.getElementById("cameraResolutionText");
  const lightingQualityText = document.getElementById("lightingQualityText");
  const micStatusBadge = document.getElementById("micStatusBadge");
  const micMeterBar = document.getElementById("micMeterBar");
  const micLevelPercent = document.getElementById("micLevelPercent");
  const micGuidanceText = document.getElementById("micGuidanceText");

  const connOnlineStatus = document.getElementById("connOnlineStatus");
  const connLatencyMs = document.getElementById("connLatencyMs");
  const connTypeInfo = document.getElementById("connTypeInfo");
  const connQualitySummary = document.getElementById("connQualitySummary");

  const checklistInputs = Array.from(document.querySelectorAll(".readiness-checklist-item"));
  const checklistBadge = document.getElementById("checklistProgressBadge");
  const batteryHintEl = document.getElementById("batteryHint");

  let activeStream = null;
  let audioContext = null;
  let analyserNode = null;
  let meterAnimationId = null;
  let lightingIntervalId = null;
  let luminanceCanvas = null;

  function setBadge(el, text, tone) {
    if (!el) return;
    const classes = {
      success: "badge bg-success-subtle text-success border border-success-subtle rounded-pill px-3 py-1",
      warning: "badge bg-warning-subtle text-dark border border-warning-subtle rounded-pill px-3 py-1",
      danger: "badge bg-danger-subtle text-danger border border-danger-subtle rounded-pill px-3 py-1",
      secondary: "badge bg-secondary-subtle text-secondary border rounded-pill px-3 py-1"
    };
    el.textContent = text;
    el.className = classes[tone] || classes.secondary;
  }

  function showPermissionGuidance(err) {
    if (!permissionCard) return;
    const errName = (err && err.name) || "";
    let heading = "Camera or Microphone Access Unavailable";
    let detail = "Please check your browser permissions and try again.";

    if (errName === "NotAllowedError" || errName === "PermissionDeniedError") {
      heading = "Camera or Microphone Permission Denied";
      detail = "You declined permission or your browser blocked camera/microphone access for this page. Follow the instructions below to allow access locally.";
    } else if (errName === "NotFoundError" || errName === "DevicesNotFoundError") {
      heading = "No Camera or Microphone Detected";
      detail = "No active webcam or microphone was found. Connect your headset/camera and click Retry.";
    } else if (errName === "NotReadableError" || errName === "TrackStartError") {
      heading = "Camera or Microphone Busy";
      detail = "Another application (such as Zoom, Teams, or Meet) may be using your camera or microphone. Close it and click Retry.";
    } else if (!window.isSecureContext || !navigator.mediaDevices) {
      heading = "Browser Media APIs Require a Secure Context (HTTPS)";
      detail = "Open this page over HTTPS (or localhost) so the browser allows camera and microphone testing.";
    }

    if (permissionHeading) permissionHeading.textContent = heading;
    if (permissionDetail) permissionDetail.textContent = detail;
    permissionCard.classList.remove("d-none");
  }

  function hidePermissionGuidance() {
    permissionCard?.classList.add("d-none");
  }

  function stopActiveMedia() {
    if (meterAnimationId !== null) {
      cancelAnimationFrame(meterAnimationId);
      meterAnimationId = null;
    }
    if (lightingIntervalId !== null) {
      clearInterval(lightingIntervalId);
      lightingIntervalId = null;
    }
    if (audioContext) {
      audioContext.close().catch(() => {});
      audioContext = null;
      analyserNode = null;
    }
    if (activeStream) {
      activeStream.getTracks().forEach((track) => track.stop());
      activeStream = null;
    }
    if (videoEl) {
      videoEl.srcObject = null;
    }
    placeholderEl?.classList.remove("d-none");
    if (startBtn) startBtn.disabled = false;
    if (stopBtn) stopBtn.disabled = true;
    setBadge(cameraStatusBadge, "Stopped", "secondary");
    setBadge(micStatusBadge, "Idle", "secondary");
    if (cameraResolutionText) cameraResolutionText.textContent = "--";
    if (lightingQualityText) lightingQualityText.textContent = "Waiting for camera";
    updateMicMeterUI(0, "Start the check to verify your microphone picks up your voice clearly without clipping.");
  }

  function updateMicMeterUI(percent, guidance) {
    const clamped = Math.max(0, Math.min(100, Math.round(percent)));
    if (micMeterBar) {
      micMeterBar.style.width = `${clamped}%`;
      micMeterBar.setAttribute("aria-valuenow", String(clamped));
      if (clamped >= 85) {
        micMeterBar.style.backgroundColor = "#dc2626";
      } else if (clamped >= 15) {
        micMeterBar.style.backgroundColor = "#16a34a";
      } else {
        micMeterBar.style.backgroundColor = "#ca8a04";
      }
    }
    if (micLevelPercent) micLevelPercent.textContent = `${clamped}%`;
    if (guidance && micGuidanceText) micGuidanceText.textContent = guidance;
  }

  function startAudioLevelMeter(stream) {
    const audioTracks = stream.getAudioTracks();
    if (!audioTracks.length) {
      setBadge(micStatusBadge, "No Mic Track", "warning");
      updateMicMeterUI(0, "No audio input track was returned. Check your microphone device selection.");
      return;
    }

    const track = audioTracks[0];
    if (track.muted || !track.enabled) {
      setBadge(micStatusBadge, "Muted", "warning");
      updateMicMeterUI(0, "Microphone appears muted in hardware or OS settings.");
    } else {
      setBadge(micStatusBadge, "Listening", "success");
    }

    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) {
      updateMicMeterUI(20, "Live meter unavailable in this browser, though microphone track is active.");
      return;
    }

    audioContext = new AudioCtx();
    const source = audioContext.createMediaStreamSource(stream);
    analyserNode = audioContext.createAnalyser();
    analyserNode.fftSize = 512;
    source.connect(analyserNode);

    const buffer = new Uint8Array(analyserNode.fftSize);
    let silentFrames = 0;

    function tick() {
      if (!analyserNode) return;
      analyserNode.getByteTimeDomainData(buffer);
      let sumSquares = 0;
      for (let i = 0; i < buffer.length; i++) {
        const normalized = (buffer[i] - 128) / 128;
        sumSquares += normalized * normalized;
      }
      const rms = Math.sqrt(sumSquares / buffer.length);
      const percent = Math.min(100, Math.round(rms * 320));

      let guidance = "Speaking level looks clear and balanced.";
      if (track.muted) {
        setBadge(micStatusBadge, "Muted", "warning");
        guidance = "Microphone hardware or OS mute switch is active.";
      } else if (percent < 5) {
        silentFrames += 1;
        if (silentFrames > 90) {
          setBadge(micStatusBadge, "Very Quiet", "warning");
          guidance = "Input level is very low. Speak up or check if your microphone is muted.";
        } else {
          setBadge(micStatusBadge, "Listening", "success");
          guidance = "Speak normally to verify microphone level.";
        }
      } else if (percent >= 85) {
        silentFrames = 0;
        setBadge(micStatusBadge, "Loud / Clipping", "warning");
        guidance = "Audio is peaking near maximum. Move slightly back from the microphone.";
      } else {
        silentFrames = 0;
        setBadge(micStatusBadge, "Clear Input", "success");
        guidance = "Good speaking volume detected locally.";
      }

      updateMicMeterUI(percent, guidance);
      meterAnimationId = requestAnimationFrame(tick);
    }

    meterAnimationId = requestAnimationFrame(tick);
  }

  function sampleLocalLighting() {
    if (!videoEl || !videoEl.videoWidth || !videoEl.videoHeight || !lightingQualityText) return;
    if (!luminanceCanvas) {
      luminanceCanvas = document.createElement("canvas");
      luminanceCanvas.width = 64;
      luminanceCanvas.height = 36;
    }
    const ctx = luminanceCanvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) return;

    ctx.drawImage(videoEl, 0, 0, luminanceCanvas.width, luminanceCanvas.height);
    const pixels = ctx.getImageData(0, 0, luminanceCanvas.width, luminanceCanvas.height).data;
    let totalLum = 0;
    const pixelCount = pixels.length / 4;
    for (let i = 0; i < pixels.length; i += 4) {
      totalLum += 0.2126 * pixels[i] + 0.7152 * pixels[i + 1] + 0.0722 * pixels[i + 2];
    }
    const avgLum = totalLum / pixelCount;
    if (avgLum < 55) {
      lightingQualityText.textContent = "Too dim — add a front light";
    } else if (avgLum > 220) {
      lightingQualityText.textContent = "Very bright / overexposed";
    } else {
      lightingQualityText.textContent = "Good balanced lighting";
    }
  }

  async function populateDeviceSelectors(currentVideoId, currentAudioId) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const cameras = devices.filter((d) => d.kind === "videoinput");
      const mics = devices.filter((d) => d.kind === "audioinput");

      if (cameraSelect && cameras.length) {
        cameraSelect.innerHTML = "";
        cameras.forEach((d, idx) => {
          const opt = document.createElement("option");
          opt.value = d.deviceId;
          opt.textContent = d.label || `Camera ${idx + 1}`;
          cameraSelect.appendChild(opt);
        });
        if (currentVideoId) cameraSelect.value = currentVideoId;
        cameraSelect.disabled = cameras.length <= 1;
      }
      if (micSelect && mics.length) {
        micSelect.innerHTML = "";
        mics.forEach((d, idx) => {
          const opt = document.createElement("option");
          opt.value = d.deviceId;
          opt.textContent = d.label || `Microphone ${idx + 1}`;
          micSelect.appendChild(opt);
        });
        if (currentAudioId) micSelect.value = currentAudioId;
        micSelect.disabled = mics.length <= 1;
      }
    } catch (_err) {
      // Device labels optional after permission grant.
    }
  }

  async function startMediaCheck() {
    hidePermissionGuidance();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showPermissionGuidance(new Error("MediaDevicesUnavailable"));
      return;
    }

    stopActiveMedia();
    setBadge(cameraStatusBadge, "Requesting...", "warning");

    const selectedCam = cameraSelect?.value;
    const selectedMic = micSelect?.value;
    const constraints = {
      video: selectedCam ? { deviceId: { exact: selectedCam }, width: { ideal: 1280 }, height: { ideal: 720 } } : { width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: selectedMic ? { deviceId: { exact: selectedMic }, echoCancellation: true, noiseSuppression: true } : { echoCancellation: true, noiseSuppression: true }
    };

    try {
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      activeStream = stream;
      if (videoEl) {
        videoEl.srcObject = stream;
        videoEl.onloadedmetadata = () => {
          if (cameraResolutionText && videoEl.videoWidth) {
            cameraResolutionText.textContent = `${videoEl.videoWidth}x${videoEl.videoHeight}`;
          }
          sampleLocalLighting();
        };
      }
      placeholderEl?.classList.add("d-none");
      setBadge(cameraStatusBadge, "Active (Local Only)", "success");
      if (startBtn) startBtn.disabled = true;
      if (stopBtn) stopBtn.disabled = false;

      const vTrack = stream.getVideoTracks()[0];
      const aTrack = stream.getAudioTracks()[0];
      await populateDeviceSelectors(
        vTrack?.getSettings?.().deviceId,
        aTrack?.getSettings?.().deviceId
      );

      startAudioLevelMeter(stream);
      lightingIntervalId = setInterval(sampleLocalLighting, 1500);
    } catch (err) {
      stopActiveMedia();
      setBadge(cameraStatusBadge, "Blocked / Unavailable", "danger");
      setBadge(micStatusBadge, "Unavailable", "danger");
      showPermissionGuidance(err);
    }
  }

  function playLocalTestChime() {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(523.25, ctx.currentTime);
    osc.frequency.setValueAtTime(659.25, ctx.currentTime + 0.14);
    gain.gain.setValueAtTime(0.08, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.36);
    osc.onended = () => ctx.close().catch(() => {});
  }

  async function runConnectionCheck() {
    if (!navigator.onLine) {
      if (connOnlineStatus) connOnlineStatus.textContent = "Offline";
      if (connLatencyMs) connLatencyMs.textContent = "--";
      if (connTypeInfo) connTypeInfo.textContent = "None";
      if (connQualitySummary) {
        connQualitySummary.textContent = "No active network detected. Reconnect or switch to mobile hotspot.";
      }
      return;
    }

    if (connOnlineStatus) connOnlineStatus.textContent = "Online";
    const navConn = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
    if (connTypeInfo) {
      if (navConn && navConn.effectiveType) {
        const dl = navConn.downlink ? ` (${navConn.downlink} Mbps)` : "";
        connTypeInfo.textContent = `${navConn.effectiveType.toUpperCase()}${dl}`;
      } else {
        connTypeInfo.textContent = "Connected";
      }
    }

    if (connLatencyMs) connLatencyMs.textContent = "...";
    if (connQualitySummary) connQualitySummary.textContent = "Measuring round-trip latency...";

    const samples = [];
    for (let i = 0; i < 3; i++) {
      try {
        const t0 = performance.now();
        await fetch(`/manifest.json?probe=${Date.now()}_${i}`, { method: "GET", cache: "no-store" });
        samples.push(Math.round(performance.now() - t0));
      } catch (_err) {
        // Ignore single failed probe; handle empty below.
      }
    }

    if (!samples.length) {
      if (connLatencyMs) connLatencyMs.textContent = "Failed";
      if (connQualitySummary) {
        connQualitySummary.textContent = "Unable to reach server probe. Check Wi-Fi stability before joining.";
      }
      return;
    }

    const avgMs = Math.round(samples.reduce((a, b) => a + b, 0) / samples.length);
    if (connLatencyMs) connLatencyMs.textContent = `${avgMs} ms`;
    if (connQualitySummary) {
      if (avgMs <= 120) {
        connQualitySummary.textContent = "Strong connection — well suited for live HD video interviews.";
      } else if (avgMs <= 300) {
        connQualitySummary.textContent = "Moderate latency — close background downloads/streams for best stability.";
      } else {
        connQualitySummary.textContent = "High latency detected — consider moving closer to the router or disabling HD video.";
      }
    }
  }

  function loadChecklistState() {
    let saved = {};
    try {
      saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    } catch (_err) {
      saved = {};
    }
    checklistInputs.forEach((input) => {
      const key = input.dataset.key;
      if (key && saved[key]) input.checked = true;
    });
    updateChecklistProgress();
  }

  function saveChecklistState() {
    const state = {};
    checklistInputs.forEach((input) => {
      if (input.dataset.key) state[input.dataset.key] = input.checked;
    });
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_err) {
      // Ignore storage quota restrictions.
    }
    updateChecklistProgress();
  }

  function updateChecklistProgress() {
    const checkedCount = checklistInputs.filter((i) => i.checked).length;
    if (checklistBadge) {
      checklistBadge.textContent = `${checkedCount} / ${checklistInputs.length} checked`;
    }
  }

  async function detectBatteryHint() {
    if (!navigator.getBattery || !batteryHintEl) return;
    try {
      const battery = await navigator.getBattery();
      const pct = Math.round((battery.level || 0) * 100);
      batteryHintEl.textContent = battery.charging ? `(currently ${pct}%, charging)` : `(currently ${pct}%, not plugged in)`;
    } catch (_err) {
      // Optional Battery API.
    }
  }

  startBtn?.addEventListener("click", startMediaCheck);
  retryBtn?.addEventListener("click", startMediaCheck);
  stopBtn?.addEventListener("click", stopActiveMedia);
  testSpeakerBtn?.addEventListener("click", playLocalTestChime);
  checkConnBtn?.addEventListener("click", runConnectionCheck);
  cameraSelect?.addEventListener("change", () => {
    if (activeStream) startMediaCheck();
  });
  micSelect?.addEventListener("change", () => {
    if (activeStream) startMediaCheck();
  });
  mirrorToggle?.addEventListener("change", (e) => {
    videoEl?.classList.toggle("video-mirrored", e.target.checked);
  });
  checklistInputs.forEach((input) => input.addEventListener("change", saveChecklistState));
  resetChecklistBtn?.addEventListener("click", () => {
    checklistInputs.forEach((i) => {
      i.checked = false;
    });
    saveChecklistState();
  });

  window.addEventListener("pagehide", stopActiveMedia);
  window.addEventListener("online", runConnectionCheck);
  window.addEventListener("offline", runConnectionCheck);

  loadChecklistState();
  runConnectionCheck();
  detectBatteryHint();
})();
