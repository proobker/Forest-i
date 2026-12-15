// forest-i dashboard. Plain JS + Leaflet, no build step, so it runs straight from the Pi.

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtTime = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const fmtAgo = (ts) => {
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return `${Math.round(s)} s ago`;
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  return `${Math.round(s / 3600)} h ago`;
};

async function api(path, opts) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail; } catch (e) {}
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return r.json();
}
const post = (path, body) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });

// latest data for each card, also used by the download buttons
const state = { alerts: [], risk: null, sensors: [], sat: null, hotspots: null, system: null, events: [], trials: null };

// ---------- small i18n (English / Nepali) ----------
const NE = {
  tagline: "नेपाल वन निगरानी", openPilot: "पाइलट क्षेत्र", layers: "तहहरू", basemap: "आधार नक्सा",
  analysis: "भू-उपग्रह विश्लेषण", fire: "आगलागी", hotspots: "भू-उपग्रह तातो बिन्दु", burn: "सम्भावित डढेलो क्षेत्र",
  forestry: "वन", vegloss: "सम्भावित वनस्पति क्षति", pilot: "पाइलट क्षेत्र सीमा", imagery: "भू-उपग्रह तस्बिर",
  swipe: "पहिले / पछि तुलना", local: "स्थानीय सेन्सर", controls: "नियन्त्रण प्यानल",
  stats: "तथ्याङ्क", alerts: "सतर्कता", allClear: "सबै सामान्य", ackAll: "सबै स्वीकार गर्नुहोस्",
  risk: "आगलागी-मौसम जोखिम", sensors: "स्थानीय सेन्सर नोड", camera: "क्यामेरा", activity: "गतिविधि",
  banner: "नक्साले सम्भावित परिवर्तन र ताप संकेत देखाउँछ। स्थलगत प्रमाणीकरण आवश्यक छ।",
};
const EN = {};
let lang = localStorage.getItem("fi-lang") || "en";
function applyLang() {
  $$("[data-i18n]").forEach((el) => {
    const k = el.dataset.i18n;
    if (!(k in EN)) EN[k] = el.textContent;
    el.textContent = lang === "ne" ? NE[k] || EN[k] : EN[k];
  });
  $("#lang-label").textContent = lang === "ne" ? "English" : "नेपाली";
  document.documentElement.lang = lang === "ne" ? "ne" : "en";
}
$("#btn-lang").onclick = () => { lang = lang === "ne" ? "en" : "ne"; localStorage.setItem("fi-lang", lang); applyLang(); };

// ---------- toast + dialog ----------
let toastTimer;
function toast(msg, alert = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast show" + (alert ? " alert" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.className = "toast"), alert ? 6000 : 3000);
}

function dialog(title, html, confirm = false) {
  const d = $("#dlg");
  $("#dlg-title").textContent = title;
  $("#dlg-body").innerHTML = html;
  $("#dlg-cancel").hidden = !confirm;
  $("#dlg-ok").textContent = confirm ? "Confirm" : "OK";
  d.showModal();
  return new Promise((res) => {
    $("#dlg-ok").onclick = () => { d.close(); res(true); };
    $("#dlg-cancel").onclick = () => { d.close(); res(false); };
    d.onclose = () => res(false);
  });
}

const INFO = {
  about: `<p><b>forest-i</b> joins three things on one screen: satellite views of a Nepal pilot forest, public fire hotspots, and a small local sensor node with a camera.</p>
    <h5>What the layers mean</h5>
    <ul><li><b>Possible vegetation loss</b>: tree-cover pixels where NDVI fell a lot between two images from the same season.</li>
    <li><b>Possible burn scars</b>: pixels where the burn ratio (dNBR) changed a lot in the 2021 fire season.</li>
    <li><b>Satellite hotspots</b>: VIIRS heat signals from NASA FIRMS. A hotspot is not a confirmed fire.</li></ul>
    <h5>Limits</h5>
    <ul><li>Clouds, shadows, crops, harvests, landslides and leaf fall can all look like loss.</li>
    <li>Satellites can miss fires because of cloud cover or timing.</li>
    <li>The MQ-2 gas sensor is not calibrated. It reacts to smoke but also to other gases. We only use it next to a tabletop model.</li>
    <li>The risk score is a simple, explained checklist, not a trained model. We have no labelled test set yet, so we do not claim an accuracy number.</li>
    <li>A local AI model decides if the sensor and camera data looks like a fire. It can be wrong, and it can be slow on small computers. If it is off or fails, the plain rules decide.</li></ul>
    <p>Every alert means "go and check", not "fire confirmed". forest-i is meant to support Nepal's existing fire monitoring, not replace it.</p>`,
  alerts: `<p>Alerts come from the local node (gas anomaly, high temperature, low humidity), the camera (lots of flame-coloured pixels), a node going offline, or a field team pressing SW2 on the control panel.</p>
    <p>Gas, heat and flame-colour hits first go to the <b>local AI</b>. It looks at all the readings and the camera photo and says fire or not fire. Only "fire" becomes an alert, with the AI's reason added. If the AI is off or down, every hit is an alert, as before. High and critical alerts are also sent to the team's Telegram when that is set up.</p>
    <p>Acknowledge from here or press <b>SW1</b> on the Uno shield. The Uno LEDs and buzzer stay on while any alert is open.</p>`,
  risk: `<p>A checklist score from 0 to 100 for the pilot area. Each row shows how many points it added and why.</p>
    <ul><li><b>Angström index</b> = RH/20 + (27 − T)/10. Below 2.5 means weather that favours fire.</li>
    <li><b>Days without rain</b>: 3 points per dry day, up to 20.</li>
    <li><b>Wind</b>: 8 points from 12 km/h, 15 points from 25 km/h.</li>
    <li><b>Hotspots</b>: 5 points per VIIRS hotspot within 30 km in the last 7 days, up to 20.</li></ul>
    <p>Weather: Open-Meteo. Hotspots: NASA FIRMS.</p>`,
  sensors: `<p>The Arduino Uno shield sends a reading every 2 s over USB: DHT11 temperature and humidity, light level, and the MQ-2 gas sensor on A3 (average of 16 reads).</p>
    <p>The gateway learns a running baseline for the gas reading. It flags a reading that is far above normal (z ≥ 4) and at least 25% higher. It ignores the first 30 seconds while the heater warms up, and does not update the baseline during a spike.</p>
    <p>If the MQ-2 reading jumps around, the wire is loose: the card shows "check A3 wire" and smoke checks pause. Gas values are raw ADC counts and volts, not ppm.</p>`,
  camera: `<p>A USB webcam on the Raspberry Pi watches the tabletop forest model. The gateway also measures how much of the frame is flame coloured. This is a rough colour check that orange objects can fool, so the local AI also looks at the photo before an alert is raised.</p>
    <p>If the Pi has no camera you can use this device's camera instead.</p>`,
  hotspots: `<p>NASA FIRMS near-real-time VIIRS 375 m hotspots for Nepal from the last 7 days (S-NPP, NOAA-20 and NOAA-21). Each point is a heat signal seen by a satellite. It needs checking. Clouds and timing mean some fires are missed.</p>`,
};
$("#btn-help").onclick = () => dialog("About forest-i", INFO.about);

// ---------- map ----------
const map = L.map("map", { zoomControl: false, attributionControl: true }).setView([28.2, 84.1], 7);
L.control.zoom({ position: "bottomleft" }).addTo(map);
L.control.scale({ position: "bottomleft", imperial: false }).addTo(map);
const basemaps = {
  sat: L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    { maxZoom: 18, attribution: "Imagery © Esri, Maxar, Earthstar Geographics" }),
  topo: L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", { maxZoom: 17, attribution: "© OpenTopoMap, © OpenStreetMap" }),
  osm: L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" }),
};
let basemap = basemaps.sat.addTo(map);
$("#basemap").onchange = (e) => { map.removeLayer(basemap); basemap = basemaps[e.target.value].addTo(map).bringToBack(); };

map.createPane("imagery").style.zIndex = 350;
map.createPane("change").style.zIndex = 420;
const layers = {
  hotspots: L.layerGroup(), radius: L.layerGroup(), burn: L.layerGroup(), vegloss: L.layerGroup(),
  patches: L.layerGroup(), pilot: L.layerGroup(), before: L.layerGroup(), after: L.layerGroup(),
  nepal: L.layerGroup(), districts: L.layerGroup(), node: L.layerGroup(), swipe: L.layerGroup(),
};
let pilot = null;
let scenarios = [];
let satStats = {};
let districtIndex = [];

function layerOn(name) { return $(`[data-layer="${name}"]`)?.checked; }
function syncLayers() {
  for (const [name, g] of Object.entries(layers)) {
    if (name === "swipe") continue;
    if (layerOn(name)) g.addTo(map); else map.removeLayer(g);
  }
  setSwipe(layerOn("swipe"));
  $("#timebar").hidden = !layerOn("hotspots") || !tb.points.length;
  renderLegend();
}
$$("[data-layer]").forEach((el) => (el.onchange = syncLayers));
$$(".acc-row").forEach((b) => (b.onclick = () => b.parentElement.classList.toggle("open")));

// ---------- boundaries ----------
fetch("data/npl_ADM0.geojson").then((r) => r.json()).then((g) => {
  L.geoJSON(g, { style: { color: "#FFFFFF", weight: 2, fill: false, opacity: .9, dashArray: "6 4" }, interactive: false }).addTo(layers.nepal);
}).catch(() => {});
fetch("data/npl_ADM2.geojson").then((r) => r.json()).then((g) => {
  L.geoJSON(g, {
    style: { color: "#E8F0FA", weight: 1, fill: true, fillOpacity: 0, opacity: .7 },
    onEachFeature: (f, l) => {
      districtIndex.push({ name: f.properties.shapeName, kind: "District", bounds: l.getBounds() });
      l.bindTooltip(f.properties.shapeName, { sticky: true });
    },
  }).addTo(layers.districts);
}).catch(() => {});

// ---------- pilot area + sensor node ----------
let nodeMarker;
function drawPilot(p) {
  pilot = p;
  $("#pilot-name").textContent = p.name;
  $("#pilot-name-small").textContent = p.name;
  const [w, s, e, n] = p.bbox;
  layers.pilot.clearLayers();
  L.rectangle([[s, w], [n, e]], { color: "#FFD54F", weight: 2, fill: false, dashArray: "4 3", pane: "change" })
    .bindTooltip(`Pilot area: ${esc(p.name)}`).addTo(layers.pilot);
  layers.radius.clearLayers();
  L.circle([p.lat, p.lon], { radius: 30000, color: "#FFFFFF", weight: 1, dashArray: "3 5", fillOpacity: .04 }).addTo(layers.radius);
  layers.node.clearLayers();
  nodeMarker = L.marker(p.node || [p.lat, p.lon], { icon: L.divIcon({ className: "", html: '<div class="node-marker" id="node-dot"></div>', iconSize: [18, 18] }) })
    .bindPopup("<b>Sensor node</b><br>Uno shield: DHT11, light, MQ-2 gas.<br>Live readings in the Statistics panel.")
    .addTo(layers.node);
}
function zoomPilot() {
  if (!pilot) return;
  const [w, s, e, n] = pilot.bbox;
  map.fitBounds([[s, w], [n, e]], { padding: [30, 30] });
}
$("#btn-locate").onclick = zoomPilot;
$("#btn-pilot").onclick = zoomPilot;

// ---------- satellite scenarios ----------
async function loadScenarios() {
  try {
    const r = await fetch("data/scenarios.json");
    if (!r.ok) throw new Error("missing");
    scenarios = await r.json();
  } catch (e) {
    $("#scenario").innerHTML = "<option>No analysis yet: run analysis/satellite_change.py</option>";
    return;
  }
  for (const sc of scenarios) satStats[sc.id] = await (await fetch(`data/${sc.id}/stats.json`)).json();
  $("#scenario").innerHTML = scenarios.map((s) => `<option value="${s.id}">${esc(s.title)}</option>`).join("");
  // the burn layer always shows the dNBR result, the loss layer the NDVI one
  const burn = scenarios.find((s) => s.index === "dNBR");
  const veg = scenarios.find((s) => s.index === "NDVI");
  if (veg) addChange(veg, layers.vegloss, "#E6281E");
  if (burn) addChange(burn, layers.burn, "#FF7800");
  selectScenario(veg ? veg.id : scenarios[0].id);
}

function boundsOf(st) { const [w, s, e, n] = st.bbox; return [[s, w], [n, e]]; }

async function addChange(sc, group, colour) {
  const st = satStats[sc.id];
  L.imageOverlay(`data/${sc.id}/change.png`, boundsOf(st), { pane: "change", opacity: .95 }).addTo(group);
  const gj = await (await fetch(`data/${sc.id}/change.geojson`)).json();
  const label = sc.index === "NDVI" ? "NDVI drop" : "dNBR";
  L.geoJSON(gj, {
    pane: "change",
    style: { color: colour, weight: 1.5, fill: true, fillOpacity: 0.05 },
    onEachFeature: (f, l) => l.bindPopup(
      `<b>${sc.index === "NDVI" ? "Possible vegetation loss" : "Possible burn scar"}</b> #${f.properties.rank}<br>
       Area: ${f.properties.area_ha} ha<br>Mean ${label}: ${Math.abs(f.properties.mean_change).toFixed(2)}<br>
       ${esc(st.before.date)} → ${esc(st.after.date)}<br><i>Needs checking on the ground</i>`),
  }).addTo(sc.index === "NDVI" ? layers.patches : group);
}

let beforeImg, afterImg;
function selectScenario(id) {
  const st = satStats[id];
  if (!st) return;
  state.sat = st;
  $("#scenario").value = id;
  layers.before.clearLayers();
  layers.after.clearLayers();
  beforeImg = L.imageOverlay(`data/${id}/before.jpg`, boundsOf(st), { pane: "imagery" });
  afterImg = L.imageOverlay(`data/${id}/after.jpg`, boundsOf(st), { pane: "imagery" });
  beforeImg.addTo(layers.before);
  afterImg.addTo(layers.after);
  $("#before-date").textContent = `Sentinel-2 · ${st.before.date}`;
  $("#after-date").textContent = `Sentinel-2 · ${st.after.date}`;
  $("#swipe-dates").textContent = `${st.before.date} ↔ ${st.after.date}`;
  $("#tag-before").textContent = `◀ ${st.before.date}`;
  $("#tag-after").textContent = `${st.after.date} ▶`;
  renderSat(st);
  if (layerOn("swipe")) setSwipe(true);
}
$("#scenario").onchange = (e) => selectScenario(e.target.value);
$("#scenario-info").onclick = () => state.sat && dialog(state.sat.title, satInfo(state.sat));

function satInfo(st) {
  const thr = st.index === "NDVI" ? `NDVI dropped by ${Math.abs(st.threshold)} or more (and was at least 0.5 before)` : `dNBR of ${st.threshold} or more (USGS "moderate-low" burn severity and above)`;
  return `<p>${esc(st.note)}</p>
    <h5>How it works</h5>
    <ul><li>Pick the clearest Sentinel-2 image in each date window.</li>
    <li>Remove cloud and shadow pixels using the Sentinel-2 scene classification band.</li>
    <li>Keep only tree-cover pixels from ESA WorldCover 2021.</li>
    <li>Flag a pixel when ${thr}. Drop patches smaller than about 0.3 ha.</li>
    ${st.index === "dNBR" ? "<li>Before that, take off the median change of the whole forest (mostly leaf fall), and only keep pixels with a low NBR after (NBR ≤ 0.1), like real burn scars.</li>" : ""}</ul>
    <h5>Scenes</h5><p>Before: ${st.before.scenes.map(esc).join(", ")}<br>After: ${st.after.scenes.map(esc).join(", ")}</p>
    <p>Sources: ${st.sources.map(esc).join("; ")}. Generated ${esc(st.generated)}.</p>`;
}

// before/after swipe: the after image is clipped to the right of the white line
let swipeX = 0.5;
function setSwipe(on) {
  $("#swipe").classList.toggle("on", !!on);
  if (!beforeImg) return;
  if (on) {
    beforeImg.addTo(map);
    afterImg.addTo(map);
    clipSwipe();
  } else {
    if (!layerOn("before")) map.removeLayer(beforeImg);
    if (!layerOn("after")) map.removeLayer(afterImg);
    const el = afterImg.getElement();
    if (el) el.style.clipPath = "";
  }
}
function clipSwipe() {
  if (!$("#swipe").classList.contains("on") || !afterImg?.getElement()) return;
  const box = map.getContainer().getBoundingClientRect();
  const x = box.left + box.width * swipeX;
  $("#swipe").style.left = `${box.width * swipeX}px`;
  const el = afterImg.getElement();
  const r = el.getBoundingClientRect();
  const scale = r.width / el.offsetWidth || 1;
  el.style.clipPath = `inset(0 0 0 ${Math.max(0, (x - r.left) / scale)}px)`;
}
map.on("move zoom zoomend resize", clipSwipe);
(() => {
  const sw = $("#swipe");
  let drag = false;
  sw.addEventListener("pointerdown", (e) => { drag = true; sw.setPointerCapture(e.pointerId); map.dragging.disable(); });
  sw.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const box = map.getContainer().getBoundingClientRect();
    swipeX = Math.min(0.98, Math.max(0.02, (e.clientX - box.left) / box.width));
    clipSwipe();
  });
  sw.addEventListener("pointerup", () => { drag = false; map.dragging.enable(); });
})();

// ---------- legend ----------
function renderLegend() {
  const g = [];
  const grp = (name, items, one) => g.push(`<div class="grp"><div class="grp-name"><span class="grip">⠿⠿</span>${name}</div><div class="sw${one ? " one" : ""}">${items.map(([c, l]) => `<div><i style="background:${c}"></i>${l}</div>`).join("")}</div></div>`);
  if (layerOn("hotspots")) grp("Satellite hotspots", [["#FFEB3B", "Low conf."], ["#FF9800", "Nominal"], ["#D50000", "High conf."], ["#FFFFFF", "Newest 6 h"]]);
  if (layerOn("vegloss")) grp("Possible veg. loss", [["#E6281E", "NDVI ↓ ≥ 0.2"]], true);
  if (layerOn("burn")) grp("Possible burn scar", [["#FF7800", "dNBR ≥ 0.27"]], true);
  if (layerOn("pilot")) grp("Pilot area", [["#FFD54F", pilot ? esc(pilot.name) : "Pilot"]], true);
  if (layerOn("node")) grp("Local node", [["#4F86C6", "Normal"], ["#B71C1C", "Alert"]]);
  if (layerOn("swipe") && state.sat) grp("Swipe compare", [["#9E9E9E", `L: ${state.sat.before.date}`], ["#616161", `R: ${state.sat.after.date}`]], true);
  $("#legend-body").innerHTML = g.join("") || '<div class="card-meta">No layers on</div>';
}

// ---------- hotspots ----------
function hsColour(c) { return c === "h" || c === "high" ? "#D50000" : c === "l" || c === "low" ? "#FFEB3B" : "#FF9800"; }
// time slider: show only hotspots seen in a window that ends at the slider time
const HOUR = 36e5;
const tb = { points: [], min: 0, max: 0, follow: true, timer: null };
const hsTime = (p) => Date.parse(`${p.date}T${p.time_utc}:00Z`);
const npt = (ms) => new Date(ms).toLocaleString("en-GB", { timeZone: "Asia/Kathmandu", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

async function loadHotspots() {
  try {
    const d = await api("/api/hotspots");
    state.hotspots = d;
    tb.points = d.points.map((p) => ({ ...p, t: hsTime(p) })).sort((a, b) => a.t - b.t);
    setupSlider();
    renderHotspots(d);
  } catch (e) {
    $("#hs-meta").textContent = `NASA FIRMS unavailable: ${e.message}`;
  }
}

function setupSlider() {
  const slider = $("#tb-slider");
  if (!tb.points.length) { $("#timebar").hidden = true; return; }
  $("#timebar").hidden = !layerOn("hotspots");
  tb.min = Math.floor(tb.points[0].t / HOUR) * HOUR;
  tb.max = Math.ceil(Math.max(Date.now(), tb.points[tb.points.length - 1].t) / HOUR) * HOUR;
  slider.min = tb.min;
  slider.max = tb.max;
  slider.step = HOUR;
  if (tb.follow || +slider.value < tb.min) slider.value = tb.max;
  drawHotspots();
}

function drawHotspots() {
  const end = +$("#tb-slider").value;
  const win = +$("#tb-window").value;
  const start = win ? end - win * HOUR : tb.min;
  const shown = tb.points.filter((p) => p.t > start && p.t <= end);
  layers.hotspots.clearLayers();
  for (const p of shown) {
    const age = (end - p.t) / Math.max(end - start, HOUR);   // 0 = newest, 1 = oldest in window
    const fresh = end - p.t < 6 * HOUR;
    L.circleMarker([p.lat, p.lon], {
      radius: 4 + Math.min(6, Math.sqrt(p.frp_mw || 0)), color: fresh ? "#FFFFFF" : "#5D1A00", weight: fresh ? 2 : 1,
      fillColor: hsColour(p.confidence), fillOpacity: 0.95 - age * 0.6, opacity: 1 - age * 0.5,
    }).bindPopup(`<b>Potential hotspot</b><br>${npt(p.t)} NPT (${p.daynight === "N" ? "night" : "day"} pass)<br>
      ${esc(p.satellite)} · confidence ${esc(p.confidence)}<br>Fire radiative power ${p.frp_mw} MW<br>
      ${p.lat.toFixed(4)}, ${p.lon.toFixed(4)}<br><i>Heat signal, not a confirmed fire. Needs checking.</i>`).addTo(layers.hotspots);
  }
  $("#tb-time").textContent = `${npt(end)} NPT`;
  $("#tb-range").textContent = win ? `${npt(start)} → ${npt(end)}` : `All up to ${npt(end)}`;
  $("#tb-count").textContent = `${shown.length} hotspot${shown.length === 1 ? "" : "s"}`;
  tb.shown = shown.length;
  if (state.hotspots) renderHotspots(state.hotspots);
}

function playSlider() {
  const btn = $("#tb-play"), slider = $("#tb-slider");
  if (tb.timer) { clearInterval(tb.timer); tb.timer = null; btn.textContent = "▶"; return; }
  if (+slider.value >= tb.max) slider.value = tb.min;
  tb.follow = false;
  btn.textContent = "❚❚";
  tb.timer = setInterval(() => {
    slider.value = Math.min(tb.max, +slider.value + 3 * HOUR);
    drawHotspots();
    if (+slider.value >= tb.max) { playSlider(); tb.follow = true; }
  }, 300);
}
$("#tb-play").onclick = playSlider;
$("#tb-slider").oninput = () => { tb.follow = +$("#tb-slider").value >= tb.max; drawHotspots(); };
$("#tb-window").onchange = drawHotspots;
$("#tb-now").onclick = () => { $("#tb-slider").value = tb.max; tb.follow = true; drawHotspots(); };

function renderHotspots(d) {
  $("#cnt-fire").textContent = d.points.length ? d.points.length : "";
  $("#hs-meta").textContent = d.loading ? "NASA FIRMS · downloading, this can take a minute" : `${d.source} · ${d.range}`;
  const near = pilot ? d.points.filter((p) => distKm(pilot.lat, pilot.lon, p.lat, p.lon) <= 30).length : 0;
  const sats = {};
  d.points.forEach((p) => (sats[p.satellite] = (sats[p.satellite] || 0) + 1));
  const latest = d.points.reduce((a, p) => (!a || `${p.date}${p.time_utc}` > `${a.date}${a.time_utc}` ? p : a), null);
  kv("#hs-table", [
    ["Hotspots in Nepal", d.points.length],
    ["Shown on map (time slider)", tb.shown ?? d.points.length],
    ["Within 30 km of pilot", near, near > 0],
    ["High confidence", d.points.filter((p) => p.confidence === "h" || p.confidence === "high").length],
    ["Latest detection", latest ? `${latest.date} ${latest.time_utc} UTC` : "None"],
    ...Object.entries(sats).map(([s, n]) => [s, n]),
    ["Fetched", d.fetched_ts ? fmtAgo(d.fetched_ts) : "Pending"],
  ]);
  const days = {};
  for (let i = 6; i >= 0; i--) days[new Date(Date.now() - i * 864e5).toISOString().slice(0, 10)] = 0;
  d.points.forEach((p) => { if (p.date in days) days[p.date]++; });
  bars("#hs-chart", Object.values(days), Object.keys(days).map((k) => k.slice(5)), { yTitle: "count" });
}

function distKm(a, b, c, d) {
  const r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(x));
}

// ---------- charts (tiny hand-made SVG) ----------
const short = (v) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : v >= 1e4 ? `${Math.round(v / 1e3)}k` : +v.toFixed(v < 5 ? 1 : 0));
function bars(sel, values, labels, { yTitle = "", colour = "var(--color-chart-fill)", h = 92 } = {}) {
  const svg = $(sel);
  const W = svg.clientWidth || 280, L0 = 34, B = 26, T = 6;
  const max = Math.max(1, ...values);
  const bw = (W - L0) / values.length;
  let out = `<line class="axis" x1="${L0}" y1="${h - B}" x2="${W}" y2="${h - B}"/>`;
  for (const f of [0, 0.5, 1]) {
    const y = h - B - (h - B - T) * f;
    out += `<text x="${L0 - 4}" y="${y + 3}" text-anchor="end">${short(max * f)}</text>`;
    if (f) out += `<line class="grid" x1="${L0}" y1="${y}" x2="${W}" y2="${y}"/>`;
  }
  values.forEach((v, i) => {
    const bh = (h - B - T) * (v / max), x = L0 + i * bw + bw * 0.15;
    out += `<rect x="${x}" y="${h - B - bh}" width="${bw * 0.7}" height="${bh}" fill="${colour}"><title>${esc(labels[i])}: ${v}</title></rect>`;
    out += `<text transform="translate(${x + bw * 0.35},${h - B + 8}) rotate(-45)" text-anchor="end">${esc(labels[i])}</text>`;
  });
  if (yTitle) out += `<text transform="translate(7,${(h - B) / 2}) rotate(-90)" text-anchor="middle">${esc(yTitle)}</text>`;
  svg.setAttribute("viewBox", `0 0 ${W} ${h}`);
  svg.setAttribute("height", h);
  svg.innerHTML = out;
}

function gasChart(rows) {
  const svg = $("#gas-chart");
  const W = svg.clientWidth || 280, H = 110, L0 = 30, B = 18, T = 6;
  if (rows.length < 2) { svg.innerHTML = ""; return; }
  const ys = rows.flatMap((r) => [r.gas_raw, r.gas_baseline ?? r.gas_raw]);
  let lo = Math.min(...ys), hi = Math.max(...ys);
  const pad = Math.max(20, (hi - lo) * 0.1);
  lo -= pad; hi += pad;
  const t0 = rows[0].ts, t1 = rows[rows.length - 1].ts;
  const X = (t) => L0 + (W - L0) * ((t - t0) / Math.max(1, t1 - t0));
  const Y = (v) => H - B - (H - B - T) * ((v - lo) / (hi - lo));
  const raw = rows.map((r) => `${X(r.ts).toFixed(1)},${Y(r.gas_raw).toFixed(1)}`).join(" ");
  const base = rows.filter((r) => r.gas_baseline != null).map((r) => `${X(r.ts).toFixed(1)},${Y(r.gas_baseline).toFixed(1)}`).join(" ");
  let out = `<polygon points="${X(t0)},${H - B} ${raw} ${X(t1)},${H - B}" fill="var(--color-chart-fill)" opacity=".45"/>
    <polyline points="${raw}" fill="none" stroke="#6E8F6A" stroke-width="1.2"/>
    <polyline points="${base}" fill="none" stroke="#616161" stroke-width="1.2" stroke-dasharray="3 2"/>
    <line class="axis" x1="${L0}" y1="${H - B}" x2="${W}" y2="${H - B}"/>`;
  for (const f of [0, 0.5, 1]) {
    const v = lo + (hi - lo) * f;
    out += `<text x="${L0 - 4}" y="${Y(v) + 3}" text-anchor="end">${Math.round(v)}</text>`;
  }
  rows.filter((r) => r.gas_anomaly).forEach((r) => (out += `<circle cx="${X(r.ts)}" cy="${Y(r.gas_raw)}" r="2.6" fill="var(--sev-critical)"/>`));
  out += `<text x="${L0}" y="${H - 4}">${fmtTime(t0)}</text><text x="${W}" y="${H - 4}" text-anchor="end">${fmtTime(t1)}</text>`;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("height", H);
  svg.innerHTML = out;
}

function gauge(score) {
  const a = Math.PI * (1 - score / 100), r = 32, cx = 38, cy = 40;
  const x = cx + r * Math.cos(a), y = cy - r * Math.sin(a);
  const col = score >= 75 ? "#B71C1C" : score >= 50 ? "#D84315" : score >= 25 ? "#F9A825" : "#2E7D32";
  $("#gauge").innerHTML = `<path d="M6 40 A32 32 0 0 1 70 40" fill="none" stroke="#EEEEEE" stroke-width="7"/>
    <path d="M6 40 A32 32 0 0 1 ${x.toFixed(1)} ${y.toFixed(1)}" fill="none" stroke="${col}" stroke-width="7"/>`;
}

function kv(sel, rows) {
  $(sel).innerHTML = rows.map(([k, v, warn, note]) =>
    `<tr class="${warn ? "warn" : ""}"><td>${esc(k)}${note ? `<small>${esc(note)}</small>` : ""}</td><td>${esc(v)}</td></tr>`).join("");
}

// ---------- cards ----------
function renderSat(st) {
  $("#sat-title").textContent = st.index === "NDVI" ? "Vegetation change" : "Burn indicator";
  $("#sat-meta").textContent = `${st.index} · ${st.before.date} → ${st.after.date}`;
  $("#cnt-forest").textContent = satStats.veg_change ? `${satStats.veg_change.patches}` : "";
  kv("#sat-table", [
    ["Before image", `${st.before.date} · ${st.before.cloud_pct}% cloud`],
    ["After image", `${st.after.date} · ${st.after.cloud_pct}% cloud`],
    [`Mean ${st.index === "NDVI" ? "NDVI" : "NBR"} before`, st.before.mean_index],
    [`Mean ${st.index === "NDVI" ? "NDVI" : "NBR"} after`, st.after.mean_index],
    ["Tree cover in pilot", `${st.tree_cover_ha.toLocaleString()} ha`],
    ["Analysed (cloud-free)", `${st.analysed_ha.toLocaleString()} ha`],
    [st.index === "NDVI" ? "Possible loss" : "Possible burn", `${st.flagged_ha} ha (${st.flagged_pct_of_analysed}%)`, st.flagged_ha > 0],
    ...(st.offset != null ? [["Seasonal change removed", `dNBR ${st.offset}`, false, "Median change over all forest, mostly leaf fall"]] : []),
    ["Flagged patches", st.patches, false, "Possible change only. Needs field or high-resolution checking."],
  ]);
  const labels = st.histogram.map((_, i) => (-1 + i * 0.1).toFixed(1));
  bars("#sat-chart", st.histogram, labels, { yTitle: "pixels" });
}

async function loadRisk() {
  try {
    const r = await api("/api/risk");
    state.risk = r;
    gauge(r.score);
    $("#risk-score").textContent = r.score;
    $("#risk-level").textContent = r.level;
    $("#risk-level").className = `risk-lvl lvl-${r.level.split(" ")[0]}`;
    const w = r.weather;
    $("#risk-meta").textContent = `${w.time.replace("T", " ")} NPT · ${r.sources.join(" + ")}`;
    kv("#risk-table", [
      ["Air temperature", `${w.temperature_2m} °C`],
      ["Relative humidity", `${w.relative_humidity_2m} %`],
      ["Wind", `${w.wind_speed_10m} km/h`],
      ...r.factors.map((f) => [f.name, `+${f.points}`, f.points >= 15, f.why]),
      ...(r.hotspot_error ? [["Hotspots", r.hotspot_error]] : []),
    ]);
    bars("#risk-chart", r.factors.map((f) => f.points), ["Angström", "Dry days", "Wind", "Hotspots"], { yTitle: "points" });
    bars("#rain-chart", r.daily.precipitation_sum.map((v) => v ?? 0), r.daily.time.map((t) => t.slice(5)), { colour: "#7FA7D6", yTitle: "mm" });
  } catch (e) {
    $("#risk-level").textContent = "Unavailable";
    $("#risk-meta").textContent = e.message;
  }
}

let lastAlertId = null;
let ackedOpen = false;
function renderAlerts(list) {
  state.alerts = list;
  const open = list.filter((a) => !a.acked_ts);
  const acked = list.filter((a) => a.acked_ts);
  const hero = $("#status-hero");
  hero.classList.toggle("alert", open.length > 0);
  hero.innerHTML = open.length
    ? `<svg><use href="#i-warn"/></svg><div><b>${open.length} open alert${open.length > 1 ? "s" : ""}</b><small>${esc(open[0].message)}</small></div>`
    : `<svg><use href="#i-ok"/></svg><div><b data-i18n="allClear">${lang === "ne" ? NE.allClear : "All clear"}</b><small>No open alerts</small></div>`;
  const row = (a) => `
    <li class="${a.acked_ts ? "acked" : ""}"><span class="sev sev-${a.severity}"></span>
      <div class="body"><div class="meta">${fmtTime(a.ts)} · ${esc(a.source)} · ${esc(a.severity)}${a.acked_ts ? " · acknowledged" : ""}</div>${esc(a.message)}</div>
      <span class="ack">${a.acked_ts ? "" : `<button class="btn flat" data-ack="${a.id}">Ack</button>`}<button class="btn flat" data-share="${a.id}" title="Copy a message for SMS or Viber">Share</button></span></li>`;
  const openHtml = open.map(row).join("");
  const ackedHtml = acked.length
    ? `<details class="acked-group"${ackedOpen ? " open" : ""}><summary>Past acknowledged (${acked.length})</summary><ul class="alerts">${acked.slice(0, 12).map(row).join("")}</ul></details>`
    : "";
  $("#alert-list").innerHTML = (openHtml || (acked.length ? "" : '<li class="empty-note">No alerts yet</li>')) + ackedHtml;
  const det = $("#alert-list .acked-group");
  if (det) det.ontoggle = () => { ackedOpen = det.open; };
  $$("[data-ack]").forEach((b) => (b.onclick = () => ack(+b.dataset.ack)));
  $$("[data-share]").forEach((b) => (b.onclick = () => shareAlert(list.find((a) => a.id === +b.dataset.share))));
  const dot = $("#node-dot");
  if (dot) dot.classList.toggle("alert", open.length > 0);
  $("#alert-pill").hidden = !open.length;
  $("#alert-pill-text").textContent = `${open.length} alert${open.length > 1 ? "s" : ""}`;
  // pop a toast for each new alert
  if (list.length && lastAlertId !== null && list[0].id > lastAlertId && !list[0].acked_ts) toast(`⚠ ${list[0].message}`, true);
  if (list.length) lastAlertId = Math.max(lastAlertId ?? 0, list[0].id);
  else lastAlertId = 0;
}
// short bilingual message that a ranger or community group can forward
async function shareAlert(a) {
  const when = new Date(a.ts * 1000).toLocaleString();
  const where = pilot ? `${pilot.name} (${pilot.lat.toFixed(4)}, ${pilot.lon.toFixed(4)})` : "pilot area";
  const link = pilot ? `https://maps.google.com/?q=${pilot.lat},${pilot.lon}` : "";
  const text = `forest-i alert (${a.severity}) ${when}\n${a.message}\nPlace: ${where}\nPlease check and report back. ${link}\n\n` +
    `forest-i सतर्कता: ${where} मा सम्भावित आगलागी/धुवाँ संकेत। कृपया जाँच गरी जानकारी दिनुहोस्।`;
  try {
    await navigator.clipboard.writeText(text);
    toast("Alert message copied. Paste it into SMS or Viber.");
  } catch (e) {
    dialog("Copy this message", `<pre style="white-space:pre-wrap;font:inherit">${esc(text)}</pre>`);
  }
}

async function ack(id) {
  await post("/api/alerts/ack", id ? { id } : {});
  renderAlerts(await api("/api/alerts"));
}
$("#btn-ack-all").onclick = () => ack(null);

const NAMES = {
  gas_raw: ["MQ-2 raw (ADC)", (v) => v], gas_voltage: ["MQ-2 voltage at pin", (v) => `${v.toFixed(3)} V`],
  gas_baseline: ["Learned baseline", (v) => v], gas_rise_pct: ["Above baseline", (v) => `${v} %`], gas_z: ["Anomaly z-score", (v) => v],
  temperature: ["Temperature (DHT11)", (v) => `${v} °C`], humidity: ["Humidity (DHT11)", (v) => `${v} %`],
  lm35_c: ["Temperature (LM35)", (v) => `${v} °C`], light_raw: ["Light (LDR raw)", (v) => v], rssi: ["Wi-Fi signal", (v) => `${v} dBm`],
  gas_wiring_fault: ["MQ-2 wiring", () => "CHECK A3 WIRE"],
};
async function loadSensors() {
  const list = await api("/api/sensors");
  state.sensors = list;
  $("#cnt-nodes").textContent = list.length ? `${list.filter((d) => d.online).length}/${list.length}` : "";
  if (!list.length) { $("#sensor-meta").textContent = "No readings yet"; return; }
  $("#sensor-meta").innerHTML = list.map((d) =>
    `${esc(d.device_id)} <span class="chip live">${d.online ? "live" : "offline"}</span>`).join(" ");
  const rows = [];
  for (const d of list) {
    rows.push([`${d.device_id}`, d.online ? `updated ${fmtAgo(d.ts)}` : `OFFLINE · ${fmtAgo(d.ts)}`, !d.online]);
    if (d.gas_warming_up) rows.push(["MQ-2 status", "warming up / learning baseline"]);
    for (const [k, [label, f]] of Object.entries(NAMES)) {
      if (d[k] === undefined || d[k] === null) continue;
      rows.push([label, f(d[k]), (k === "gas_raw" && d.gas_anomaly) || k === "gas_wiring_fault"]);
    }
  }
  kv("#sensor-table", rows);
  const gasDev = list.find((d) => d.gas_raw !== undefined);
  if (gasDev) gasChart(await api(`/api/history?device_id=${encodeURIComponent(gasDev.device_id)}&minutes=10`));
}

// one short line: what the AI last said about fire, and when
function aiText(a) {
  if (!a || !a.ts) return a ? a.by : "off";
  const when = new Date(a.ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  if (a.fire == null) return `${a.by} · ${when}`;
  return `${a.fire ? "🔥 possible fire" : "✅ no fire"} (${a.confidence}%) · ${when} · ${a.reason}`;
}

function renderStatus(s) {
  state.system = s;
  const up = s.uptime_s;
  const rows = [
    ["Gateway uptime", `${Math.floor(up / 3600)} h ${Math.floor((up % 3600) / 60)} min`],
    ["Uno serial link", s.serial.connected ? `connected (${s.serial.port})` : "not connected", !s.serial.connected],
    ["Camera", s.camera.ok ? `streaming · flame-colour ${(s.camera.flame_frac * 100).toFixed(1)}%` : s.camera.error || "off"],
    ["AI fire check", aiText(s.ai), s.ai.fire === true],
    ["Auto Telegram report", s.telegram_auto ? "on" : "off (not set up)"],
    ["Open alerts", s.open_alerts, s.open_alerts > 0],
    ...s.devices_10min.map((d) => [`${d.device_id} delivery (10 min)`, `${d.delivery_pct}% · ${d.n} msgs`, d.delivery_pct < 90]),
  ];
  const t = state.trials;
  if (t && (t.trials.length || t.running)) {
    rows.push(
      ["Smoke tests run", `${t.trials.length}${t.running ? " (+1 running)" : ""}`],
      ["Detected / missed", `${t.detected} / ${t.missed}`, t.missed > 0],
      ["False alerts since first test", t.false_alerts, t.false_alerts > 0],
      ["Alert delay (mean / max)", t.mean_delay_s == null ? "n/a" : `${t.mean_delay_s} s / ${t.max_delay_s} s`],
    );
  }
  kv("#sys-table", rows);
}

function renderEvents(ev) {
  state.events = ev;
  $("#log").innerHTML = ev.slice(0, 25).map((e) => `<li><time>${fmtTime(e.ts)}</time><span class="k">${esc(e.kind)}</span><span>${esc(e.message)}</span></li>`).join("");
}

// ---------- polling ----------
let online = false;
async function tick() {
  try {
    const [s, a, ev, tr] = await Promise.all([api("/api/status"), api("/api/alerts"), api("/api/events"), api("/api/trial/report")]);
    state.trials = tr;
    if (!pilot) { drawPilot(s.pilot); zoomPilot(); renderLegend(); }
    renderStatus(s);
    renderAlerts(a);
    renderEvents(ev);
    await loadSensors();
    if (!online) { online = true; $("#conn-dot").classList.add("on"); $("#conn-text").textContent = "Gateway online"; }
  } catch (e) {
    online = false;
    $("#conn-dot").classList.remove("on");
    $("#conn-text").textContent = "Gateway offline";
  }
}

// ---------- controls ----------
async function sendCmd(cmd) {
  try {
    const r = await post("/api/command", { cmd });
    toast(`${r.cmd}: ${r.note}`);
  } catch (e) {
    toast(`Command failed: ${e.message}`, true);
  }
  tick();
}
$$("[data-cmd]").forEach((b) => (b.onclick = () => sendCmd(b.dataset.cmd)));
async function trialCmd(action) {
  try { await post("/api/trial", { action }); toast(action === "start" ? "Smoke test started" : "Smoke test ended"); } catch (e) { toast(e.message, true); }
  tick();
}
$("#btn-trial-start").onclick = () => trialCmd("start");
$("#btn-trial-stop").onclick = () => trialCmd("stop");

// ---------- card buttons ----------
$$("[data-collapse]").forEach((b) => (b.onclick = () => b.closest(".card").classList.toggle("collapsed")));
$$("[data-info]").forEach((b) => (b.onclick = () => {
  const k = b.dataset.info;
  if (k === "sat") return state.sat && dialog(state.sat.title, satInfo(state.sat));
  dialog(b.closest(".card").querySelector(".card-title").textContent, INFO[k]);
}));
$$("[data-dl]").forEach((b) => (b.onclick = () => {
  const k = b.dataset.dl;
  const blob = new Blob([JSON.stringify(state[k], null, 2)], { type: "application/json" });
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `forest-i-${k}-${new Date().toISOString().slice(0, 19)}.json` });
  a.click();
  URL.revokeObjectURL(a.href);
}));

// ---------- panel collapse ----------
$("#tab-left").onclick = () => { const c = $("#main").classList.toggle("left-collapsed"); $("#tab-left").textContent = c ? "›" : "‹"; setTimeout(() => map.invalidateSize(), 200); };
$("#tab-right").onclick = () => { const c = $("#main").classList.toggle("right-collapsed"); $("#tab-right").textContent = c ? "‹" : "›"; setTimeout(() => map.invalidateSize(), 200); };

// ---------- camera ----------
function startCamera() {
  const box = $("#cam");
  const img = new Image();
  img.alt = "Live view of the tabletop forest model";
  img.onload = () => { box.innerHTML = '<span class="live-tag">● live · Pi webcam</span>'; box.prepend(img); $("#cam-meta").textContent = "USB webcam on the Raspberry Pi"; };
  img.onerror = () => {
    box.innerHTML = `<div class="empty">No camera on the gateway.<br><br><button class="btn" id="btn-localcam">Use this device's camera</button></div>`;
    $("#btn-localcam").onclick = useLocalCam;
    setTimeout(startCamera, 15000);
  };
  img.src = `/api/camera.mjpg?t=${Date.now()}`;
}
async function useLocalCam() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } });
    const v = Object.assign(document.createElement("video"), { autoplay: true, muted: true, playsInline: true, srcObject: stream });
    $("#cam").innerHTML = '<span class="live-tag">● live · this device</span>';
    $("#cam").prepend(v);
    $("#cam-meta").textContent = "Browser camera (not sent to the gateway)";
  } catch (e) {
    toast(`Camera blocked: ${e.message}`, true);
  }
}
$("#cam-snap").onclick = () => {
  const src = $("#cam img, #cam video");
  if (!src) return toast("No camera image yet");
  const c = document.createElement("canvas");
  c.width = src.videoWidth || src.naturalWidth || 640;
  c.height = src.videoHeight || src.naturalHeight || 480;
  c.getContext("2d").drawImage(src, 0, 0, c.width, c.height);
  const a = Object.assign(document.createElement("a"), { href: c.toDataURL("image/jpeg", .9), download: `forest-i-camera-${Date.now()}.jpg` });
  a.click();
};

// ---------- search ----------
const PLACES = [
  ["Kathmandu", 27.7172, 85.324], ["Pokhara", 28.2096, 83.9856], ["Bharatpur", 27.6766, 84.4304], ["Hetauda", 27.4284, 85.0322],
  ["Chitwan National Park", 27.5, 84.33], ["Parsa National Park", 27.33, 84.75], ["Bardiya National Park", 28.39, 81.5],
  ["Shivapuri Nagarjun National Park", 27.8, 85.39], ["Langtang National Park", 28.21, 85.52], ["Sagarmatha National Park", 27.95, 86.9],
  ["Banke National Park", 28.17, 81.83], ["Shuklaphanta National Park", 28.85, 80.2], ["Dhangadhi", 28.6833, 80.6], ["Nepalgunj", 28.05, 81.6167],
  ["Biratnagar", 26.4525, 87.2718], ["Ilam", 26.9094, 87.9282], ["Butwal", 27.7, 83.45], ["Janakpur", 26.7288, 85.9263],
].map(([name, lat, lon]) => ({ name, kind: "Place", lat, lon }));

let results = [], sel = 0;
$("#search").addEventListener("input", (e) => {
  const q = e.target.value.trim().toLowerCase();
  const ul = $("#search-results");
  const m = q.match(/^(-?\d+(?:\.\d+)?)\s*[, ]\s*(-?\d+(?:\.\d+)?)$/);
  results = m ? [{ name: `${m[1]}, ${m[2]}`, kind: "Coordinates", lat: +m[1], lon: +m[2] }]
    : q.length < 2 ? [] : [...PLACES, ...districtIndex].filter((p) => p.name.toLowerCase().includes(q)).slice(0, 10);
  sel = 0;
  ul.hidden = !results.length;
  ul.innerHTML = results.map((r, i) => `<li data-i="${i}" class="${i === 0 ? "sel" : ""}">${esc(r.name)}<small>${r.kind}</small></li>`).join("");
});
$("#search").addEventListener("keydown", (e) => {
  if (!results.length) return;
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    sel = (sel + (e.key === "ArrowDown" ? 1 : results.length - 1)) % results.length;
    $$("#search-results li").forEach((li, i) => li.classList.toggle("sel", i === sel));
    e.preventDefault();
  } else if (e.key === "Enter") goTo(results[sel]);
  else if (e.key === "Escape") $("#search-results").hidden = true;
});
$("#search-results").addEventListener("mousedown", (e) => { const li = e.target.closest("li"); if (li) goTo(results[+li.dataset.i]); });
$("#search").addEventListener("blur", () => setTimeout(() => ($("#search-results").hidden = true), 150));
function goTo(r) {
  $("#search-results").hidden = true;
  $("#search").value = r.name;
  if (r.bounds) {
    map.fitBounds(r.bounds);
    $('[data-layer="districts"]').checked = true;
    syncLayers();
  } else map.setView([r.lat, r.lon], r.kind === "Coordinates" ? 13 : 11);
}

// ---------- start ----------
applyLang();
syncLayers();
loadScenarios().then(renderLegend);
tick();
setInterval(tick, 2000);
loadRisk();
setInterval(loadRisk, 5 * 60 * 1000);
loadHotspots();
setInterval(loadHotspots, 60 * 1000);
startCamera();

// AI situation report: the Pi gathers the data, the local AI model writes it up, we hand it to WhatsApp
$("#btn-report").onclick = async () => {
  const btn = $("#btn-report");
  btn.disabled = true;
  btn.textContent = "Writing…";
  try {
    const r = await api("/api/report", { method: "POST" });
    $("#report-text").innerHTML = esc(r.text).replace(/\*([^*]+)\*/g, "<b>$1</b>");
    $("#report-text").hidden = false;
    $("#btn-whatsapp").href = r.whatsapp_url;
    $("#btn-whatsapp").hidden = false;
    $("#report-meta").textContent = `Written by ${r.by} · ${new Date().toLocaleTimeString()}`;
  } catch (e) {
    $("#report-meta").textContent = `Report failed: ${e.message}`;
  }
  btn.disabled = false;
  btn.textContent = "Write again";
};
