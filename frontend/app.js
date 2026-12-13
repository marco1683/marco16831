/**
 * HK Speed Sentinel — Frontend Controller
 * Interactive Hong Kong Dark Map, Live GPS Drive Mode, 2-Stage Tactical Voice Alerts,
 * Built-in HK Expressway Drive Simulator, and RTHK Radio AI Pipeline Controls.
 */

const EARLY_ALERT_M = 950;
const URGENT_ALERT_M = 380;

const state = {
  map: null,
  tempLayer: null,
  driverMarker: null,
  tempCameras: [],
  hotspots: [],
  driveMode: false,
  gpsWatchId: null,
  simTimer: null,
  simActive: false,
  userPos: null, // { lat, lng, heading, speedKmh }
  alertedEarly: new Set(),
  alertedUrgent: new Set(),
};

// Realistic HK Expressway Drive Simulator Routes (passing directly through famous RTHK hotspots)
const SIM_ROUTES = {
  tolo: {
    name: "Tolo Highway → Science Park (Kowloon bound)",
    speedKmh: 98,
    points: [
      [22.4375, 114.2015],
      [22.4342, 114.2044],
      [22.4310, 114.2072],
      [22.4285, 114.2090],
      [22.4264, 114.2102], // Science Park hotspot!
      [22.4230, 114.2116],
      [22.4190, 114.2128],
    ],
  },
  iec: {
    name: "Island Eastern Corridor → Taikoo Shing (Chai Wan bound)",
    speedKmh: 76,
    points: [
      [22.2922, 114.2022],
      [22.2912, 114.2060],
      [22.2901, 114.2098],
      [22.2893, 114.2130],
      [22.2886, 114.2156], // Taikoo Shing hotspot!
      [22.2870, 114.2195],
      [22.2845, 114.2232],
    ],
  },
  wkh: {
    name: "West Kowloon Highway → Nam Cheong (Kwai Chung bound)",
    speedKmh: 96,
    points: [
      [22.3155, 114.1592],
      [22.3188, 114.1575],
      [22.3219, 114.1558],
      [22.3245, 114.1541],
      [22.3267, 114.1528], // Nam Cheong hotspot!
      [22.3302, 114.1506],
      [22.3340, 114.1475],
    ],
  },
};

/* ---------- Utility Functions ---------- */
function showToast(msg, duration = 3200) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("visible");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.remove("visible"), duration);
}

function haversineMeters(lat1, lng1, lat2, lng2) {
  const R = 6371000;
  const toRad = (d) => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLng = toRad(lng2 - lng1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function bearingDeg(lat1, lng1, lat2, lng2) {
  const toRad = (d) => (d * Math.PI) / 180;
  const y = Math.sin(toRad(lng2 - lng1)) * Math.cos(toRad(lat2));
  const x =
    Math.cos(toRad(lat1)) * Math.sin(toRad(lat2)) -
    Math.sin(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.cos(toRad(lng2 - lng1));
  return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
}

function formatDist(m) {
  if (m == null) return "--";
  if (m >= 1000) return `${(m / 1000).toFixed(1)} km`;
  return `${Math.round(m)} m`;
}

function timeAgo(isoStr) {
  if (!isoStr) return "";
  const diffMin = Math.max(0, Math.round((Date.now() - new Date(isoStr).getTime()) / 60000));
  if (diffMin < 1) return "just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  return `${Math.floor(diffMin / 60)}h ${diffMin % 60}m ago`;
}

/* ---------- Map Initialization ---------- */
function initMap() {
  state.map = L.map("map", {
    center: [22.332, 114.172],
    zoom: 12,
    zoomControl: false,
  });

  // Native Dark-Mode Map + Street Labels (Esri World Dark Gray — 100% free, zero API key!)
  L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
    attribution: "&copy; Esri, HERE, Garmin, OpenStreetMap",
    maxZoom: 16,
  }).addTo(state.map);

  L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {
    maxZoom: 16,
    pane: "overlayPane",
  }).addTo(state.map);

  L.control.zoom({ position: "topright" }).addTo(state.map);

  state.tempLayer = L.layerGroup().addTo(state.map);
}

/* ---------- Render Sudden Police Cameras on Map & Sidebar ---------- */
function renderMapMarkers() {
  state.tempLayer.clearLayers();

  // Active Sudden / Temporary Police Speed Cameras (pulsing radar markers)
  state.tempCameras.forEach((cam) => {
    const icon = L.divIcon({
      className: "",
      html: `<div class="temp-cam-marker"><div class="temp-cam-ring"></div><div class="temp-cam-core"></div></div>`,
      iconSize: [22, 22],
      iconAnchor: [11, 11],
    });
    const marker = L.marker([cam.lat, cam.lng], { icon });
    marker.bindPopup(
      `<div style="font-size:12.5px;line-height:1.45">
        <strong style="color:#e11d48">🚨 TEMP POLICE SPEED CAMERA</strong><br/>
        <strong>${cam.road_en}</strong> ${cam.road_zh ? `(${cam.road_zh})` : ""}<br/>
        ${cam.direction_en || ""} ${cam.landmark_en || ""}<br/>
        <span style="color:#64748b">Limit: ${cam.speed_limit_kmh} km/h · Source: ${cam.source} · ${timeAgo(cam.reported_at)}</span>
      </div>`
    );
    marker.addTo(state.tempLayer);
  });
}

function updateNextRthkCountdown() {
  const now = new Date();
  const mins = now.getMinutes();
  const secs = now.getSeconds();
  const nextMin = mins < 30 ? 30 : 60;
  const remSec = (nextMin - mins) * 60 - secs;
  const mm = String(Math.floor(remSec / 60)).padStart(2, "0");
  const ss = String(remSec % 60).padStart(2, "0");
  const el = document.getElementById("statNextRthk");
  if (el) el.textContent = `${mm}:${ss}`;
}

function renderTempCameraList() {
  const container = document.getElementById("tempCameraList");
  document.getElementById("statTemp").textContent = state.tempCameras.length;
  document.getElementById("tabTempCount").textContent = state.tempCameras.length;

  if (!state.tempCameras.length) {
    container.innerHTML = `
      <div class="empty-state">
        No active temporary speed cameras reported right now.<br/><br/>
        Open <strong>📻 RTHK Radio</strong> to scan live RTHK audio or run an instant bulletin simulation.
      </div>`;
    return;
  }

  // Sort by distance if user position is known
  const sorted = [...state.tempCameras].map((c) => {
    if (state.userPos) {
      return {
        ...c,
        distance_m: haversineMeters(state.userPos.lat, state.userPos.lng, c.lat, c.lng),
      };
    }
    return c;
  });
  if (state.userPos) {
    sorted.sort((a, b) => (a.distance_m ?? 9e9) - (b.distance_m ?? 9e9));
  }

  container.innerHTML = sorted
    .map(
      (cam) => `
      <div class="cam-card" data-lat="${cam.lat}" data-lng="${cam.lng}">
        <div class="cam-card-top">
          <div>
            <div class="cam-road">${cam.road_en}</div>
            ${cam.road_zh ? `<div class="cam-road-zh">${cam.road_zh} ${cam.direction_zh || ""} ${cam.landmark_zh || ""}</div>` : ""}
          </div>
          <button class="btn btn-sm" onclick="event.stopPropagation(); dismissCamera(${cam.id})" title="Dismiss">✕</button>
        </div>
        <div class="cam-meta">
          ${cam.distance_m != null ? `<span class="pill pill-red">${formatDist(cam.distance_m)}</span>` : ""}
          ${cam.direction_en ? `<span class="pill">${cam.direction_en}</span>` : ""}
          ${cam.landmark_en ? `<span class="pill">${cam.landmark_en}</span>` : ""}
          <span class="pill pill-amber">${cam.speed_limit_kmh} km/h</span>
          <span class="pill pill-cyan">${cam.source} · ${timeAgo(cam.reported_at)}</span>
        </div>
        ${cam.transcript_quote ? `<div class="cam-quote">"${cam.transcript_quote}"</div>` : ""}
      </div>`
    )
    .join("");

  container.querySelectorAll(".cam-card").forEach((card) => {
    card.addEventListener("click", () => {
      const lat = parseFloat(card.dataset.lat);
      const lng = parseFloat(card.dataset.lng);
      state.map.flyTo([lat, lng], 15, { duration: 0.7 });
    });
  });
}

/* ---------- Proximity Engine & Tactical Voice Alerts ---------- */
function updateDriverPosition(lat, lng, speedKmh = 0, heading = null) {
  state.userPos = { lat, lng, speedKmh, heading };
  document.getElementById("hudSpeed").textContent = Math.round(speedKmh);

  if (!state.driverMarker) {
    const icon = L.divIcon({
      className: "",
      html: `<div class="driver-marker"></div>`,
      iconSize: [18, 18],
      iconAnchor: [9, 9],
    });
    state.driverMarker = L.marker([lat, lng], { icon, zIndexOffset: 1000 }).addTo(state.map);
  } else {
    state.driverMarker.setLatLng([lat, lng]);
  }

  // Evaluate distance to all active temporary speed cameras
  let nearest = null;
  let nearestDist = Infinity;

  state.tempCameras.forEach((cam) => {
    const dist = haversineMeters(lat, lng, cam.lat, cam.lng);
    if (dist < nearestDist) {
      nearestDist = dist;
      nearest = cam;
    }

    // Reset alert flags once driver has moved far away (> 1.4km)
    if (dist > 1400) {
      state.alertedEarly.delete(cam.id);
      state.alertedUrgent.delete(cam.id);
      return;
    }

    // Stage 2: Urgent Proximity Alert (< 380m)
    if (dist <= URGENT_ALERT_M && !state.alertedUrgent.has(cam.id)) {
      state.alertedUrgent.add(cam.id);
      state.alertedEarly.add(cam.id);
      window.voiceEngine.announceUrgentTempCamera(cam, dist);
    }
    // Stage 1: Early Warning Alert (< 950m)
    else if (dist <= EARLY_ALERT_M && !state.alertedEarly.has(cam.id)) {
      state.alertedEarly.add(cam.id);
      window.voiceEngine.announceEarlyTempCamera(cam, dist);
    }
  });

  const hudNearest = document.getElementById("hudNearest");
  const hudNearestRoad = document.getElementById("hudNearestRoad");
  const banner = document.getElementById("alertBanner");

  if (!nearest) {
    hudNearest.textContent = "--";
    hudNearest.className = "hud-value alert-green";
    hudNearestRoad.textContent = "No active threat";
    banner.classList.remove("visible", "early");
    return;
  }

  hudNearest.textContent = formatDist(nearestDist);
  hudNearestRoad.textContent = nearest.road_en;

  if (nearestDist <= EARLY_ALERT_M) {
    const isUrgent = nearestDist <= URGENT_ALERT_M;
    hudNearest.className = `hud-value ${isUrgent ? "alert-red" : "alert-amber"}`;

    banner.classList.add("visible");
    banner.classList.toggle("early", !isUrgent);

    document.getElementById("alertBadge").textContent = isUrgent
      ? "⚠ SPEED CHECK IMMEDIATELY AHEAD"
      : "📡 TEMPORARY POLICE CAMERA AHEAD";
    document.getElementById("alertDist").textContent = formatDist(nearestDist);
    document.getElementById("alertRoad").textContent = `${nearest.road_en}${nearest.road_zh ? ` · ${nearest.road_zh}` : ""}`;
    document.getElementById("alertSub").textContent =
      `${nearest.direction_en || ""} ${nearest.landmark_en || ""} · Limit ${nearest.speed_limit_kmh} km/h`;

    const pct = Math.max(5, Math.min(100, ((EARLY_ALERT_M - nearestDist) / EARLY_ALERT_M) * 100));
    document.getElementById("alertProgress").style.width = `${pct}%`;
  } else {
    hudNearest.className = "hud-value alert-green";
    banner.classList.remove("visible", "early");
  }

  renderTempCameraList();
}

/* ---------- Live GPS Drive Mode ---------- */
function toggleDriveMode() {
  const btn = document.getElementById("btnDriveMode");
  if (state.driveMode) {
    if (state.gpsWatchId !== null) navigator.geolocation.clearWatch(state.gpsWatchId);
    state.gpsWatchId = null;
    state.driveMode = false;
    btn.textContent = "🚗 Start GPS Drive Mode";
    btn.className = "btn btn-primary";
    showToast("GPS Drive Mode stopped");
    return;
  }

  if (!("geolocation" in navigator)) {
    showToast("Geolocation is not supported in this browser");
    return;
  }

  stopDriveSimulator();
  state.driveMode = true;
  btn.textContent = "🛑 Stop GPS Drive Mode";
  btn.className = "btn btn-danger";
  window.voiceEngine.playEarlyWarningChime();
  showToast("Live GPS Drive Mode active — monitoring proximity");

  state.gpsWatchId = navigator.geolocation.watchPosition(
    (pos) => {
      const { latitude, longitude, speed, heading } = pos.coords;
      const kmh = speed != null && speed >= 0 ? speed * 3.6 : 0;
      updateDriverPosition(latitude, longitude, kmh, heading);
      state.map.panTo([latitude, longitude], { animate: true });
    },
    (err) => {
      showToast(`GPS Error: ${err.message}`);
    },
    { enableHighAccuracy: true, maximumAge: 1000, timeout: 10000 }
  );
}

/* ---------- Built-in Hong Kong Drive Simulator ---------- */
function stopDriveSimulator() {
  if (state.simTimer) clearInterval(state.simTimer);
  state.simTimer = null;
  state.simActive = false;
  state.userPos = null;
  if (state.driverMarker) {
    state.map.removeLayer(state.driverMarker);
    state.driverMarker = null;
  }
  document.getElementById("hudSpeed").textContent = "0";
  document.getElementById("hudNearest").textContent = "--";
  document.getElementById("hudNearest").className = "hud-value alert-green";
  document.getElementById("hudNearestRoad").textContent = "No active threat";
  document.getElementById("alertBanner").classList.remove("visible", "early");
  window.voiceEngine.stopSpeaking();

  const btn = document.getElementById("btnSimulateDrive");
  btn.textContent = "▶ Simulate Drive";
  btn.className = "btn btn-amber btn-sm";
  renderTempCameraList();
}

async function toggleDriveSimulator() {
  if (state.simActive) {
    stopDriveSimulator();
    showToast("Drive simulator stopped");
    return;
  }

  // Ensure there are active temp cameras on the map so the simulator hits a real alert!
  if (state.tempCameras.length === 0) {
    showToast("Loading simulated RTHK bulletin cameras first...");
    await simulateBulletin(0);
  }

  const routeKey = document.getElementById("simRouteSelect").value;
  const route = SIM_ROUTES[routeKey] || SIM_ROUTES.tolo;

  // Interpolate smooth GPS steps along the route
  const steps = [];
  const subStepsPerSegment = 14;
  for (let i = 0; i < route.points.length - 1; i++) {
    const [lat1, lng1] = route.points[i];
    const [lat2, lng2] = route.points[i + 1];
    for (let s = 0; s < subStepsPerSegment; s++) {
      const t = s / subStepsPerSegment;
      steps.push([lat1 + (lat2 - lat1) * t, lng1 + (lng2 - lng1) * t]);
    }
  }
  steps.push(route.points[route.points.length - 1]);

  state.alertedEarly.clear();
  state.alertedUrgent.clear();
  state.simActive = true;

  const btn = document.getElementById("btnSimulateDrive");
  btn.textContent = "⏹ Stop Sim";
  btn.className = "btn btn-danger btn-sm";
  showToast(`Simulating: ${route.name}`);

  let idx = 0;
  state.map.setView(steps[0], 15);

  state.simTimer = setInterval(() => {
    if (idx >= steps.length) {
      stopDriveSimulator();
      showToast("Simulated route complete!");
      return;
    }
    const [lat, lng] = steps[idx];
    const next = steps[Math.min(idx + 1, steps.length - 1)];
    const hdg = bearingDeg(lat, lng, next[0], next[1]);
    const jitter = (Math.random() - 0.5) * 4;
    updateDriverPosition(lat, lng, route.speedKmh + jitter, hdg);
    state.map.panTo([lat, lng], { animate: true, duration: 0.3 });
    idx += 1;
  }, 450);
}

/* ---------- Backend API Calls ---------- */
async function fetchCameras() {
  try {
    const res = await fetch("/api/cameras");
    const data = await res.json();
    state.tempCameras = data.temp_cameras || [];
    renderMapMarkers();
    renderTempCameraList();
  } catch (e) {
    showToast("Failed to load cameras from server");
  }
}

async function fetchRadioLogs() {
  try {
    const res = await fetch("/api/radio/logs?limit=15");
    const data = await res.json();
    const logs = data.logs || [];
    const el = document.getElementById("radioLogsList");
    if (!logs.length) {
      el.innerHTML = `<div class="empty-state">No radio scans yet.</div>`;
      return;
    }
    el.innerHTML = logs
      .map(
        (l) => `
        <div class="log-item">
          <div class="log-head">
            <span>${l.station} · ${l.status}</span>
            <span>${timeAgo(l.captured_at)} · +${l.extracted_count} cams</span>
          </div>
          <div style="color:#cbd5e1;line-height:1.45">${l.transcript || l.error_message || "(empty)"}</div>
        </div>`
      )
      .join("");
  } catch (e) {}
}

async function fetchHotspots() {
  try {
    const res = await fetch("/api/hotspots");
    const data = await res.json();
    state.hotspots = data.hotspots || [];
    const sel = document.getElementById("hotspotSelect");
    state.hotspots.forEach((h, idx) => {
      const opt = document.createElement("option");
      opt.value = idx;
      opt.textContent = `${h.road_en} (${h.road_zh}) — ${h.landmark_en}`;
      sel.appendChild(opt);
    });
  } catch (e) {}
}

async function fetchSettings() {
  try {
    const res = await fetch("/api/settings");
    const data = await res.json();
    document.getElementById("autoScanCheck").checked = !!data.auto_scan_enabled;
    const statusEl = document.getElementById("geminiStatusText");
    if (data.groq_configured) {
      statusEl.innerHTML = `<span class="pill pill-green">Groq Whisper Connected (${data.groq_key_masked})</span> Live RTHK Cantonese &amp; English AI transcription enabled!`;
    } else if (data.gemini_configured) {
      statusEl.innerHTML = `<span class="pill pill-green">Gemini API Connected (${data.gemini_key_masked})</span> Live RTHK audio AI transcription enabled.`;
    } else {
      statusEl.innerHTML = `<span class="pill pill-amber">No AI Key Yet</span> Get a free key in Hong Kong at <strong>console.groq.com</strong> (no credit card) to enable live RTHK audio transcription.`;
    }
  } catch (e) {}
}

async function scanLiveRTHK(station) {
  showToast(`Connecting to live ${station === "rthk_radio1" ? "RTHK Radio 1" : "RTHK Radio 3"} HLS stream...`, 5000);
  try {
    const res = await fetch("/api/radio/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ station, duration_sec: 20 }),
    });
    const data = await res.json();
    await fetchCameras();
    await fetchRadioLogs();

    if (data.needs_api_key) {
      showToast(`Captured ${Math.round((data.audio_bytes || 0) / 1024)} KB live RTHK audio! Add GEMINI_API_KEY in Setup to transcribe.`, 5500);
    } else if (data.ok) {
      showToast(`RTHK scan complete: ${data.cameras.length} camera location(s) extracted!`);
    } else {
      showToast(`Scan error: ${data.error || "Unknown"}`);
    }
  } catch (e) {
    showToast("Failed to scan RTHK stream");
  }
}

async function simulateBulletin(index) {
  showToast("Running RTHK traffic bulletin extractor...");
  try {
    const res = await fetch(`/api/radio/simulate?index=${index}`, { method: "POST" });
    const data = await res.json();
    await fetchCameras();
    await fetchRadioLogs();
    showToast(`Extracted ${data.cameras.length} temporary speed camera locations!`);
  } catch (e) {
    showToast("Simulation failed");
  }
}

async function dismissCamera(id) {
  await fetch(`/api/cameras/temp/${id}`, { method: "DELETE" });
  await fetchCameras();
  showToast("Camera dismissed");
}
window.dismissCamera = dismissCamera;

/* ---------- Wire Up UI Events ---------- */
function bindEvents() {
  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-content").forEach((c) => c.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });

  // Language toggle
  const langLabel = document.getElementById("langLabel");
  langLabel.textContent = window.voiceEngine.lang === "zh-HK" ? "粵語" : "EN";
  document.getElementById("btnLangToggle").addEventListener("click", () => {
    const next = window.voiceEngine.lang === "zh-HK" ? "en" : "zh-HK";
    window.voiceEngine.setLang(next);
    langLabel.textContent = next === "zh-HK" ? "粵語" : "EN";
    showToast(`Voice language: ${next === "zh-HK" ? "Cantonese (廣東話)" : "English"}`);
  });

  // Test Voice & Mute
  document.getElementById("btnTestVoice").addEventListener("click", () => {
    window.voiceEngine.testVoice();
  });

  document.getElementById("btnMuteToggle").addEventListener("click", (e) => {
    const nextMuted = !window.voiceEngine.muted;
    window.voiceEngine.setMuted(nextMuted);
    e.currentTarget.textContent = nextMuted ? "🔇 Muted" : "🔔 On";
  });

  // Speak all active locations (no radio needed!)
  document.getElementById("btnReadAll").addEventListener("click", () => {
    window.voiceEngine.announceAllActiveLocations(state.tempCameras);
  });

  document.getElementById("btnRefreshCams").addEventListener("click", fetchCameras);
  document.getElementById("btnClearAllCams").addEventListener("click", async () => {
    stopDriveSimulator();
    await fetch("/api/cameras/temp", { method: "DELETE" });
    await fetchCameras();
    showToast("All cameras cleared!");
  });
  document.getElementById("btnDriveMode").addEventListener("click", toggleDriveMode);
  document.getElementById("btnSimulateDrive").addEventListener("click", toggleDriveSimulator);

  // Radio actions
  document.getElementById("btnScanR1").addEventListener("click", () => scanLiveRTHK("rthk_radio1"));
  document.getElementById("btnScanR3").addEventListener("click", () => scanLiveRTHK("rthk_radio3"));
  document.getElementById("btnSimR1").addEventListener("click", () => simulateBulletin(0));
  document.getElementById("btnSimR3").addEventListener("click", () => simulateBulletin(1));

  document.getElementById("btnParseBulletin").addEventListener("click", async () => {
    const text = document.getElementById("bulletinInput").value.trim();
    if (!text) return showToast("Paste a traffic bulletin first");
    const res = await fetch("/api/radio/parse-bulletin", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, station: "rthk_radio1" }),
    });
    const data = await res.json();
    await fetchCameras();
    await fetchRadioLogs();
    showToast(`Extracted ${data.cameras.length} location(s) from bulletin!`);
  });

  // Manual report
  document.getElementById("hotspotSelect").addEventListener("change", (e) => {
    const idx = e.target.value;
    if (idx === "") return;
    const h = state.hotspots[parseInt(idx, 10)];
    if (h) {
      document.getElementById("reportRoad").value = `${h.road_en} ${h.landmark_en}`;
      document.getElementById("reportDirection").value = h.direction_en;
    }
  });

  document.getElementById("btnSubmitReport").addEventListener("click", async () => {
    const road = document.getElementById("reportRoad").value.trim();
    const direction = document.getElementById("reportDirection").value.trim();
    if (!road) return showToast("Enter a road name or pick a hotspot");

    const res = await fetch("/api/cameras/temp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ road_en: road, direction_en: direction }),
    });
    if (!res.ok) {
      const err = await res.json();
      return showToast(err.detail || "Could not pin location");
    }
    document.getElementById("reportRoad").value = "";
    document.getElementById("reportDirection").value = "";
    document.getElementById("hotspotSelect").value = "";
    await fetchCameras();
    showToast("Temporary police speed camera pinned!");
  });

  document.getElementById("btnReportMyGPS").addEventListener("click", () => {
    if (!("geolocation" in navigator)) return showToast("Geolocation unavailable");
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const res = await fetch("/api/cameras/temp", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            road_en: "Driver GPS Spot",
            lat: pos.coords.latitude,
            lng: pos.coords.longitude,
            notes: "Pinned via driver GPS",
          }),
        });
        if (res.ok) {
          await fetchCameras();
          showToast("Pinned temporary camera at your GPS location!");
        }
      },
      (err) => showToast(`GPS Error: ${err.message}`),
      { enableHighAccuracy: true }
    );
  });

  // Settings
  document.getElementById("btnSaveSettings").addEventListener("click", async () => {
    const groqKey = document.getElementById("groqKeyInput").value.trim();
    const key = document.getElementById("geminiKeyInput").value.trim();
    const autoScan = document.getElementById("autoScanCheck").checked;
    const body = { auto_scan_enabled: autoScan };
    if (groqKey) body.groq_api_key = groqKey;
    if (key) body.gemini_api_key = key;
    await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    document.getElementById("groqKeyInput").value = "";
    document.getElementById("geminiKeyInput").value = "";
    await fetchSettings();
    showToast("Settings saved!");
  });
}

/* ---------- Boot ---------- */
window.addEventListener("DOMContentLoaded", async () => {
  initMap();
  bindEvents();
  updateNextRthkCountdown();
  setInterval(updateNextRthkCountdown, 1000);
  await Promise.all([fetchCameras(), fetchRadioLogs(), fetchHotspots(), fetchSettings()]);
  // Auto-refresh active cameras every 20s while open
  setInterval(fetchCameras, 20000);
});
