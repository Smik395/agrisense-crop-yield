let charts = {};
let LOCATIONS = {};
let WORLD_STATES = {};
let CITY_CACHE = {};
let CURRENT_ZONES = [];
let AUTH_TOKEN = localStorage.getItem("agrisense_token") || "";
let CURRENT_FARMER = null;

// Custom Chart.js plugin to draw value labels directly on top/end of bars
const barValueLabelPlugin = {
  id: "barValueLabels",
  afterDatasetsDraw(chart) {
    const { ctx } = chart;
    const isHorizontal = chart.options.indexAxis === "y";
    chart.data.datasets.forEach((dataset, dsIndex) => {
      if (dataset.type === "line" || dataset.skipBarLabel) return;
      const meta = chart.getDatasetMeta(dsIndex);
      if (meta.hidden) return;
      const unit = dataset.unitSuffix || "";
      ctx.save();
      ctx.font = "bold 11px -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
      ctx.fillStyle = "#16241a";
      meta.data.forEach((bar, i) => {
        const val = dataset.data[i];
        if (val === null || val === undefined) return;
        const label = `${val}${unit}`;
        if (isHorizontal) {
          ctx.textAlign = "left";
          ctx.textBaseline = "middle";
          const xPos = val >= 0 ? bar.x + 5 : bar.x - 5;
          if (val < 0) ctx.textAlign = "right";
          ctx.fillText(label, xPos, bar.y);
        } else {
          ctx.textAlign = "center";
          ctx.textBaseline = "bottom";
          ctx.fillText(label, bar.x, bar.y - 4);
        }
      });
      ctx.restore();
    });
  },
};

function authHeaders(extra = {}) {
  const h = { ...extra };
  if (AUTH_TOKEN) h["X-Auth-Token"] = AUTH_TOKEN;
  return h;
}

function destroyChart(id) {
  if (charts[id]) {
    charts[id].destroy();
    delete charts[id];
  }
}

// ---------- AUTHENTICATION UI ----------
document.getElementById("showLoginBtn").addEventListener("click", () => {
  document.getElementById("showLoginBtn").classList.add("active");
  document.getElementById("showSignupBtn").classList.remove("active");
  document.getElementById("loginForm").style.display = "block";
  document.getElementById("signupForm").style.display = "none";
});

document.getElementById("showSignupBtn").addEventListener("click", () => {
  document.getElementById("showSignupBtn").classList.add("active");
  document.getElementById("showLoginBtn").classList.remove("active");
  document.getElementById("signupForm").style.display = "block";
  document.getElementById("loginForm").style.display = "none";
});

// ---------- MAIN PAGE WORLD COUNTRY -> STATE -> CITY -> REAL ZONE ----------
async function initWorldLocations() {
  const localRes = await fetch("/api/locations").then((r) => r.json());
  LOCATIONS = localRes.locations || {};
  Object.keys(LOCATIONS).forEach((c) => {
    WORLD_STATES[c] = Object.keys(LOCATIONS[c]);
  });

  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 3000);
    const res = await fetch("https://countriesnow.space/api/v0.1/countries/states", { signal: ctrl.signal });
    clearTimeout(timer);
    if (res.ok) {
      const json = await res.json();
      if (json && Array.isArray(json.data)) {
        json.data.forEach((item) => {
          const cname = item.name;
          const states = (item.states || []).map((s) => s.name);
          if (!WORLD_STATES[cname]) {
            WORLD_STATES[cname] = states.length ? states : [cname];
          } else {
            WORLD_STATES[cname] = Array.from(new Set([...WORLD_STATES[cname], ...states]));
          }
        });
      }
    }
  } catch (_) {}

  const cSel = document.getElementById("country");
  const countries = Object.keys(WORLD_STATES).sort((a, b) => a.localeCompare(b));
  cSel.innerHTML = countries.map((c) => `<option value="${c}">${c}</option>`).join("");
  if (WORLD_STATES["India"]) cSel.value = "India";

  cSel.onchange = updateStates;
  document.getElementById("state").onchange = updateCities;
  document.getElementById("city").onchange = updateZones;
  document.getElementById("zone_name").onchange = applyZoneDefaults;

  await updateStates();
}

async function updateStates() {
  const c = document.getElementById("country").value;
  const sSel = document.getElementById("state");
  const states = WORLD_STATES[c] || [c];
  sSel.innerHTML = states.map((s) => `<option value="${s}">${s}</option>`).join("");
  if (c === "India" && states.includes("West Bengal")) sSel.value = "West Bengal";
  await updateCities();
}

async function updateCities() {
  const c = document.getElementById("country").value;
  const s = document.getElementById("state").value;
  const citySel = document.getElementById("city");
  const cacheKey = `${c}|${s}`;

  let cities = Object.keys((LOCATIONS[c] || {})[s] || {});
  if (CITY_CACHE[cacheKey]) {
    cities = CITY_CACHE[cacheKey];
  } else {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 3000);
      const res = await fetch("https://countriesnow.space/api/v0.1/countries/state/cities", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ country: c, state: s }),
        signal: ctrl.signal,
      });
      clearTimeout(timer);
      if (res.ok) {
        const json = await res.json();
        if (json && Array.isArray(json.data) && json.data.length) {
          cities = Array.from(new Set([...cities, ...json.data]));
        }
      }
    } catch (_) {}
    if (!cities.length) cities = [s];
    CITY_CACHE[cacheKey] = cities;
  }

  citySel.innerHTML = cities.map((ci) => `<option value="${ci}">${ci}</option>`).join("");
  if (s === "West Bengal" && cities.includes("Howrah")) citySel.value = "Howrah";
  await updateZones();
}

async function updateZones() {
  const c = document.getElementById("country").value;
  const s = document.getElementById("state").value;
  const ci = document.getElementById("city").value;
  const zSel = document.getElementById("zone_name");

  const res = await fetch(
    `/api/zones?country=${encodeURIComponent(c)}&state=${encodeURIComponent(s)}&city=${encodeURIComponent(ci)}`
  );
  const data = await res.json();
  CURRENT_ZONES = data.zones || [];

  zSel.innerHTML = CURRENT_ZONES.map((z) => `<option value="${z.zone_name}">${z.zone_name}</option>`).join("");
  applyZoneDefaults();
}

const ALL_CROPS = [
  "Rice", "Wheat", "Ash Gourd", "Maize", "Potato", "Jute", "Mustard",
  "Sugarcane", "Cotton", "Soybean", "Groundnut", "Chickpea", "Tomato",
  "Banana", "Millet", "Tea"
];

function applyZoneDefaults() {
  const zn = document.getElementById("zone_name").value;
  const z = CURRENT_ZONES.find((item) => item.zone_name === zn) || CURRENT_ZONES[0];
  if (!z) return;

  const suited = z.suitable_crops || ["Rice", "Wheat", "Maize"];
  document.getElementById("zoneSoilBadge").textContent =
    `Soil Type: ${z.soil_type} | Fertility: ${z.fertility_index} | Suited Crops: ${suited.join(", ")}`;

  const cropSel = document.getElementById("crop");
  const prevCrop = cropSel.value;
  const others = ALL_CROPS.filter((c) => !suited.includes(c));
  cropSel.innerHTML = [
    `<optgroup label="Best Suited for ${z.soil_type}">`,
    ...suited.map((c) => `<option value="${c}">★ ${c} (Suited for this soil)</option>`),
    `</optgroup>`,
    `<optgroup label="Other Crops (Test Compatibility)">`,
    ...others.map((c) => `<option value="${c}">${c}</option>`),
    `</optgroup>`,
  ].join("");
  cropSel.value = suited.includes(prevCrop) ? prevCrop : suited[0];

  const setSlider = (id, val, labelId) => {
    document.getElementById(id).value = val;
    document.getElementById(labelId).textContent = val;
  };
  setSlider("nitrogen", z.n, "val_nitrogen");
  setSlider("phosphorus", z.p, "val_phosphorus");
  setSlider("potassium", z.k, "val_potassium");
  setSlider("soil_ph", z.ph, "val_soil_ph");
  setSlider("temperature", z.temp_c, "val_temperature");
  setSlider("rainfall", z.rain_mm, "val_rainfall");
}

async function enterApp(farmer) {
  CURRENT_FARMER = farmer;
  document.getElementById("authScreen").style.display = "none";
  document.getElementById("appShell").style.display = "block";
  document.getElementById("farmerBadge").textContent = `Farmer: ${farmer.full_name}`;

  await initWorldLocations();

  await runPrediction();
  await loadWeatherOutlook();
}

document.getElementById("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  document.getElementById("loginError").textContent = "";
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username: document.getElementById("loginUsername").value,
      password: document.getElementById("loginPassword").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    document.getElementById("loginError").textContent = data.detail || "Login failed";
    return;
  }
  AUTH_TOKEN = data.token;
  localStorage.setItem("agrisense_token", AUTH_TOKEN);
  await enterApp(data.farmer);
});

document.getElementById("demoLoginBtn").addEventListener("click", async () => {
  document.getElementById("loginUsername").value = "farmer@demo";
  document.getElementById("loginPassword").value = "demo1234";
  document.getElementById("loginForm").dispatchEvent(new Event("submit"));
});

document.getElementById("signupForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  document.getElementById("signupError").textContent = "";
  const res = await fetch("/api/auth/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      full_name: document.getElementById("suName").value,
      username: document.getElementById("suUsername").value,
      password: document.getElementById("suPassword").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    document.getElementById("signupError").textContent = data.detail || "Sign up failed";
    return;
  }
  AUTH_TOKEN = data.token;
  localStorage.setItem("agrisense_token", AUTH_TOKEN);
  await enterApp(data.farmer);
});

document.getElementById("logoutBtn").addEventListener("click", () => {
  localStorage.removeItem("agrisense_token");
  AUTH_TOKEN = "";
  CURRENT_FARMER = null;
  document.getElementById("appShell").style.display = "none";
  document.getElementById("authScreen").style.display = "grid";
});

// ---------- TABS ----------
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "database") loadHistory();
  });
});

["nitrogen", "phosphorus", "potassium", "soil_ph", "temperature", "rainfall", "subsidy_inr"].forEach((id) => {
  const el = document.getElementById(id);
  const labelId = id === "subsidy_inr" ? "val_subsidy" : `val_${id}`;
  el.addEventListener("input", () => {
    document.getElementById(labelId).textContent = id === "subsidy_inr" ? `₹${el.value}` : el.value;
  });
});

function getFormPayload() {
  return {
    country: document.getElementById("country").value,
    state: document.getElementById("state").value,
    city: document.getElementById("city").value,
    zone_name: document.getElementById("zone_name").value,
    crop: document.getElementById("crop").value,
    season: document.getElementById("season").value,
    area_ha: parseFloat(document.getElementById("area_ha").value),
    nitrogen: parseFloat(document.getElementById("nitrogen").value),
    phosphorus: parseFloat(document.getElementById("phosphorus").value),
    potassium: parseFloat(document.getElementById("potassium").value),
    temperature: parseFloat(document.getElementById("temperature").value),
    rainfall: parseFloat(document.getElementById("rainfall").value),
    soil_ph: parseFloat(document.getElementById("soil_ph").value),
    subsidy_inr: parseFloat(document.getElementById("subsidy_inr").value),
  };
}

async function runPrediction() {
  const payload = getFormPayload();
  const res = await fetch("/api/predict-yield", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  const data = await res.json();

  document.getElementById("kpiBaseYield").textContent = `${data.baseline.yield_q_ha} quintals/ha`;
  document.getElementById("kpiBaseTotal").textContent = `Total: ${data.baseline.total_production_q} quintals (${payload.area_ha} ha)`;
  document.getElementById("kpiBoostYield").textContent = `${data.with_subsidy.yield_q_ha} quintals/ha`;
  document.getElementById("kpiBoostTotal").textContent = `Total: ${data.with_subsidy.total_production_q} quintals`;
  document.getElementById("kpiDefRisk").textContent = `${data.baseline.deficiency.overall_risk_pct}% risk`;
  document.getElementById("kpiDefAfter").textContent = `Drops to ${data.with_subsidy.deficiency.overall_risk_pct}% with subsidy`;
  document.getElementById("kpiBestCrop").textContent = data.recommended_crop;

  document.getElementById("suggestionsList").innerHTML = data.suggestions.map((s) => `<li>${s}</li>`).join("");

  // Clear dual-scale Before vs After Subsidy Chart with value labels on top of every bar
  destroyChart("subsidyBarChart");
  charts["subsidyBarChart"] = new Chart(document.getElementById("subsidyBarChart"), {
    type: "bar",
    plugins: [barValueLabelPlugin],
    data: {
      labels: [
        "Expected Harvest (quintals/ha)",
        "Overall Shortage Risk (%)",
        "Nitrogen Shortage (%)",
        "Potassium Shortage (%)",
      ],
      datasets: [
        {
          label: "Before Subsidy (Current Soil)",
          data: [
            data.baseline.yield_q_ha,
            data.baseline.deficiency.overall_risk_pct,
            data.baseline.deficiency.n_deficiency_pct,
            data.baseline.deficiency.k_deficiency_pct,
          ],
          backgroundColor: "#95a5a6",
          unitSuffix: "",
        },
        {
          label: `After Subsidy (₹${payload.subsidy_inr}/ha)`,
          data: [
            data.with_subsidy.yield_q_ha,
            data.with_subsidy.deficiency.overall_risk_pct,
            data.with_subsidy.deficiency.n_deficiency_pct,
            data.with_subsidy.deficiency.k_deficiency_pct,
          ],
          backgroundColor: "#1f7a4c",
          unitSuffix: "",
        },
      ],
    },
    options: {
      responsive: true,
      layout: { padding: { top: 22 } },
      plugins: {
        legend: { position: "top" },
        tooltip: {
          callbacks: {
            label: (ctx) => {
              const unit = ctx.dataIndex === 0 ? " quintals/ha" : "% shortage risk";
              return `${ctx.dataset.label}: ${ctx.parsed.y}${unit}`;
            },
          },
        },
      },
      scales: {
        y: { beginAtZero: true, title: { display: true, text: "Value (quintals/ha or %)" } },
      },
    },
  });

  // Horizontal Bar Chart for Nearby Agricultural Zones with exact q/ha labels
  destroyChart("zoneBarChart");
  charts["zoneBarChart"] = new Chart(document.getElementById("zoneBarChart"), {
    type: "bar",
    plugins: [barValueLabelPlugin],
    data: {
      labels: data.zone_comparison.map((z) => z.zone_name.split(" ").slice(0, 3).join(" ")),
      datasets: [{
        label: "Expected Harvest",
        data: data.zone_comparison.map((z) => z.predicted_yield_q_ha),
        backgroundColor: ["#2980b9", "#1f7a4c", "#e67e22"],
        unitSuffix: " q/ha",
      }],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      layout: { padding: { right: 55 } },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => `Expected Harvest: ${ctx.parsed.x} quintals/hectare`,
          },
        },
      },
      scales: {
        x: { beginAtZero: true, title: { display: true, text: "Expected Harvest (quintals / hectare)" } },
      },
    },
  });

  await runSweep();
}

async function runSweep() {
  const payload = getFormPayload();
  const target = document.getElementById("sweepTarget").value;
  payload.sweep_target = target;
  const res = await fetch("/api/simulate-whatif", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(payload),
  });
  const data = await res.json();

  const xLabelMap = {
    nitrogen: "Nitrogen (N) Added (kg / hectare)",
    phosphorus: "Phosphorus (P) Added (kg / hectare)",
    potassium: "Potassium (K) Added (kg / hectare)",
    subsidy: "Government / Fertilizer Subsidy (₹ / hectare)",
  };
  const xUnit = target === "subsidy" ? "₹" : " kg/ha";
  const formattedLabels = data.points.map((p) => (target === "subsidy" ? `₹${p.level}` : `${p.level} kg/ha`));

  destroyChart("sweepChart");
  charts["sweepChart"] = new Chart(document.getElementById("sweepChart"), {
    type: "bar",
    plugins: [barValueLabelPlugin],
    data: {
      labels: formattedLabels,
      datasets: [
        {
          type: "line",
          label: "Expected Harvest (quintals/ha — read LEFT)",
          data: data.points.map((p) => p.yield_q_ha),
          borderColor: "#1f7a4c",
          backgroundColor: "#1f7a4c",
          borderWidth: 3,
          pointRadius: 5,
          yAxisID: "y",
          tension: 0.25,
        },
        {
          type: "bar",
          label: "Nutrient Shortage Risk (% — read RIGHT)",
          data: data.points.map((p) => p.deficiency_risk_pct),
          backgroundColor: "rgba(230, 126, 34, 0.72)",
          yAxisID: "y1",
          unitSuffix: "%",
        },
      ],
    },
    options: {
      responsive: true,
      layout: { padding: { top: 20 } },
      interaction: { mode: "index", intersect: false },
      plugins: {
        tooltip: {
          callbacks: {
            title: (items) => `At ${items[0].label}:`,
            label: (ctx) => {
              if (ctx.datasetIndex === 0) return `Expected Harvest: ${ctx.parsed.y} quintals/ha`;
              return `Nutrient Shortage Risk: ${ctx.parsed.y}%`;
            },
          },
        },
      },
      scales: {
        x: {
          title: { display: true, text: xLabelMap[target], font: { weight: "bold" } },
        },
        y: {
          type: "linear",
          position: "left",
          beginAtZero: false,
          ticks: { color: "#1f7a4c", font: { weight: "bold" } },
          title: { display: true, text: "Expected Harvest (quintals/ha)", color: "#1f7a4c", font: { weight: "bold" } },
        },
        y1: {
          type: "linear",
          position: "right",
          beginAtZero: true,
          suggestedMax: 40,
          grid: { drawOnChartArea: false },
          ticks: { color: "#d35400", font: { weight: "bold" }, callback: (v) => `${v}%` },
          title: { display: true, text: "Nutrient Shortage Risk (%)", color: "#d35400", font: { weight: "bold" } },
        },
      },
    },
  });
}

document.getElementById("predictForm").addEventListener("submit", (e) => {
  e.preventDefault();
  runPrediction();
});
document.getElementById("sweepTarget").addEventListener("change", runSweep);

// TAB 2: LEAF DIAGNOSIS
async function renderLeafResult(data, previewUrl) {
  const img = document.getElementById("leafPreview");
  img.src = previewUrl;
  img.style.display = "block";

  document.getElementById("leafClass").textContent = data.predicted_class;
  document.getElementById("leafConf").textContent = `AI Confidence: ${data.confidence_pct}%`;
  document.getElementById("leafYieldLoss").textContent = `${data.estimated_yield_loss_pct}% loss`;

  const f = data.opencv_features;
  document.getElementById("opencvMetrics").innerHTML = `
    <span class="pill">Healthy Green: ${f.green_ratio_pct}%</span>
    <span class="pill">Yellowing: ${f.yellow_chlorosis_pct}%</span>
    <span class="pill">Brown Spots: ${f.brown_necrosis_pct}%</span>
    <span class="pill">Edge Damage: ${f.margin_stress_pct}%</span>
  `;

  document.getElementById("ragAdviceBox").innerHTML = data.rag_advice.answer;

  destroyChart("leafProbChart");
  charts["leafProbChart"] = new Chart(document.getElementById("leafProbChart"), {
    type: "bar",
    plugins: [barValueLabelPlugin],
    data: {
      labels: Object.keys(data.class_probabilities),
      datasets: [{
        label: "Probability (%)",
        data: Object.values(data.class_probabilities),
        backgroundColor: ["#27ae60", "#f1c40f", "#e67e22", "#8e44ad"],
        unitSuffix: "%",
      }],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      layout: { padding: { right: 45 } },
      plugins: { legend: { display: false } },
      scales: { x: { beginAtZero: true, max: 100, title: { display: true, text: "Confidence (%)" } } },
    },
  });
}

window.diagnoseSample = async (sampleName) => {
  try {
    const fd = new FormData();
    fd.append("crop_species", document.getElementById("leafCrop").value);
    fd.append("growth_stage", document.getElementById("leafStage").value);
    fd.append("sample_name", sampleName);
    const res = await fetch("/api/diagnose-leaf", { method: "POST", headers: authHeaders(), body: fd });
    const data = await res.json();
    if (!res.ok) return alert(data.detail || "Could not analyze sample leaf.");
    renderLeafResult(data, `/api/sample-leaf/${sampleName}`);
  } catch (err) {
    alert("Error analyzing sample leaf: " + err.message);
  }
};

document.getElementById("uploadLeafBtn").addEventListener("click", async () => {
  const fileInput = document.getElementById("leafFile");
  if (!fileInput.files.length) return alert("Please select a leaf image first.");
  const btn = document.getElementById("uploadLeafBtn");
  const origText = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Analyzing Leaf...";
  try {
    const fd = new FormData();
    fd.append("crop_species", document.getElementById("leafCrop").value);
    fd.append("growth_stage", document.getElementById("leafStage").value);
    fd.append("file", fileInput.files[0]);
    const res = await fetch("/api/diagnose-leaf", { method: "POST", headers: authHeaders(), body: fd });
    const data = await res.json();
    if (!res.ok) {
      alert("Leaf analysis failed: " + (data.detail || res.statusText));
      return;
    }
    renderLeafResult(data, URL.createObjectURL(fileInput.files[0]));
  } catch (err) {
    alert("Error uploading leaf image: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = origText;
  }
});

document.getElementById("ragAskBtn").addEventListener("click", async () => {
  const q = document.getElementById("ragInput").value.trim();
  if (!q) return;
  const res = await fetch("/api/rag-chat", {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ query: q, crop: document.getElementById("leafCrop").value }),
  });
  const data = await res.json();
  document.getElementById("ragAdviceBox").innerHTML = data.answer;
});

// 6-MONTH WEATHER OUTLOOK ON TAB 1 (AUTO-DETECTS CURRENT MONTH: PAST 6 + NEXT 6)
async function loadWeatherOutlook() {
  const wData = await fetch("/api/weather-forecast").then((r) => r.json());
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const nowMonth = new Date().getMonth(); // 0=Jan .. 11=Dec

  const pastIdx = Array.from({ length: 6 }, (_, i) => (nowMonth - 5 + i + 12) % 12);
  const nextIdx = Array.from({ length: 6 }, (_, i) => (nowMonth + 1 + i) % 12);
  const labels = [
    ...pastIdx.map((m) => MONTHS[m]),
    ...nextIdx.map((m) => `${MONTHS[m]} (Est)`),
  ];

  const rainAll = wData.rainfall_rnn.history_mm;
  const rainPast = pastIdx.map((m) => rainAll[m]);
  const rainPred = wData.rainfall_rnn.forecast_mm.slice(0, 6);

  destroyChart("rnnChart");
  charts["rnnChart"] = new Chart(document.getElementById("rnnChart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Past 6M Rain (mm)", data: [...rainPast, ...Array(6).fill(null)], borderColor: "#2980b9", tension: 0.25 },
        { label: "Next 6M Expected (mm)", data: [...Array(5).fill(null), rainPast[5], ...rainPred], borderColor: "#1f7a4c", borderDash: [5, 5], tension: 0.25 },
      ],
    },
    options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: "Rainfall (mm)" } } } },
  });

  const tAll = wData.temperature_lstm.history_c;
  const tPast = pastIdx.map((m) => tAll[m]);
  const tPred = wData.temperature_lstm.forecast_c.slice(0, 6);

  destroyChart("lstmChart");
  charts["lstmChart"] = new Chart(document.getElementById("lstmChart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Past 6M Temp (°C)", data: [...tPast, ...Array(6).fill(null)], borderColor: "#e67e22", tension: 0.25 },
        { label: "Next 6M Expected (°C)", data: [...Array(5).fill(null), tPast[5], ...tPred], borderColor: "#c0392b", borderDash: [5, 5], tension: 0.25 },
      ],
    },
    options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: "Temperature (°C)" } } } },
  });
}

// TAB 4: DATABASE HISTORY
window.loadHistory = async () => {
  const res = await fetch("/api/history", { headers: authHeaders() });
  const data = await res.json();
  document.querySelector("#predHistoryTable tbody").innerHTML = data.predictions
    .map((p) => `<tr><td>${p.city}: ${p.zone_name}</td><td>${p.crop}</td><td>${p.nitrogen}/${p.phosphorus}/${p.potassium}</td><td>₹${p.subsidy_inr}</td><td>${p.predicted_yield_q_ha} q/ha</td><td>${p.boosted_yield_q_ha} q/ha</td><td>${p.deficiency_risk_pct}% → ${p.boosted_deficiency_pct}%</td></tr>`)
    .join("");
  document.querySelector("#leafHistoryTable tbody").innerHTML = data.leaf_diagnoses
    .map((l) => `<tr><td>${l.image_name}</td><td>${l.crop_species}</td><td>${l.predicted_class}</td><td>${l.confidence}%</td><td>${l.estimated_yield_loss_pct}%</td></tr>`)
    .join("");
};

// ---------- BOOTSTRAP ----------
(async () => {
  if (AUTH_TOKEN) {
    const meRes = await fetch("/api/auth/me", { headers: authHeaders() });
    if (meRes.ok) {
      const meData = await meRes.json();
      await enterApp(meData.farmer);
      return;
    }
    localStorage.removeItem("agrisense_token");
    AUTH_TOKEN = "";
  }
})();
