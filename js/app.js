// ============================================================
// app.js —— 数字孪生车间 · 主程序（重写版）
// 加载布局 → 渲染车间 → A* 寻路 → 物料沿路径平滑移动 → MQTT 上报
// ============================================================

const CELL = 20;

let L = null;
let blocked = new Set();
let wp = {};
let mat = { x: 0, y: 0 };
let path = null;      // 当前段路径格点
let cum = [];         // 累计长度
let total = 0;        // 总长
let dist = 0;         // 已走距离
let legIndex = 0;
let phase = "idle";   // idle | plan | move | action | done
let timer = 0;
let running = false;
let speed = 2.5;      // 格/秒
let battery = 100;
let load = false;
let mqttMode = "connecting";
let mqttClient = null;
const TOPIC_TEL = "dt24/ws/mat1/telemetry";
const TOPIC_CMD = "dt24/ws/mat1/cmd";

const $ = (id) => document.getElementById(id);

async function init() {
  const res = await fetch("layout.json");
  L = await res.json();
  blocked = new Set(L.blocked);
  L.waypoints.forEach((w) => (wp[w.id] = { x: w.x, y: w.y, name: w.name }));
  const s = wp[L.start];
  mat = { x: s.x, y: s.y };
  buildSteps();
  wireUI();
  connectMQTT();
  logEvent("系统就绪，0.6 秒后自动开始演示");
  render();
  setInterval(tickLoop, 50);
  setTimeout(() => { if (phase === "idle") start(); }, 600);
}

function buildSteps() {
  const box = $("steps");
  box.innerHTML = "";
  L.journey.forEach((j, i) => {
    const d = document.createElement("div");
    d.className = "step"; d.id = "step" + i;
    d.textContent = (i + 1) + ". " + j.label;
    box.appendChild(d);
  });
}
function highlightStep() {
  L.journey.forEach((_, i) => {
    const el = $("step" + i);
    el.className = "step" + (i === legIndex ? " cur" : i < legIndex ? " done" : "");
  });
}

let last = performance.now();
function tickLoop() {
  const now = performance.now();
  const dt = Math.min((now - last) / 1000, 0.1);
  last = now;
  if (running) {
    if (phase === "plan") { timer -= dt; if (timer <= 0) { phase = "move"; logEvent("路径确认，物料出发"); } }
    else if (phase === "move") advance(dt);
    else if (phase === "action") { timer -= dt; if (timer <= 0) finishAction(); }
  }
  render();
}

function advance(dt) {
  dist += speed * dt;
  battery = Math.max(0, battery - speed * dt * 0.15);
  if (dist >= total) { const p = path[path.length - 1]; mat = { x: p.x, y: p.y }; arrive(); }
  else { const p = posAt(dist); mat = { x: p.x, y: p.y }; }
}

function posAt(d) {
  for (let i = 0; i < cum.length - 1; i++) {
    if (d <= cum[i + 1]) {
      const t = (d - cum[i]) / (cum[i + 1] - cum[i] || 1);
      return { x: path[i].x + (path[i + 1].x - path[i].x) * t, y: path[i].y + (path[i + 1].y - path[i].y) * t };
    }
  }
  return path[path.length - 1];
}

function arrive() {
  const t = wp[L.journey[legIndex].wp];
  mat = { x: t.x, y: t.y };
  phase = "action"; timer = 1.0;
  logEvent("到站：" + L.journey[legIndex].label);
}

function finishAction() {
  const j = L.journey[legIndex];
  if (j.action === "pickup") { load = true; logEvent("✔ 取料完成，物料载料"); }
  if (j.action === "deliver" && j.wp === "wp_fin") { load = false; logEvent("✔ 入库完成，空载"); }
  if (j.action === "charge") { battery = 100; logEvent("✔ 充电完成"); }
  legIndex++;
  if (legIndex >= L.journey.length) { phase = "done"; running = false; $("btnStart").textContent = "开始演示"; logEvent("🏁 全部流程完成"); }
  else startLeg();
}

function startLeg() {
  const target = wp[L.journey[legIndex].wp];
  const from = { x: Math.round(mat.x), y: Math.round(mat.y) };
  path = astar({ cols: L.grid.cols, rows: L.grid.rows, isBlocked: (x, y) => blocked.has(x + "," + y), start: from, goal: { x: target.x, y: target.y } });
  if (!path) { logEvent("⚠ 无法到达 " + target.name); phase = "done"; running = false; return; }
  cum = [0]; total = 0;
  for (let i = 0; i < path.length - 1; i++) { total += Math.hypot(path[i + 1].x - path[i].x, path[i + 1].y - path[i].y); cum.push(total); }
  dist = 0;
  phase = "plan"; timer = 0.5;
  logEvent("A* 寻路：去「" + target.name + "」，共 " + (path.length - 1) + " 步");
  publish({ leg: legIndex, to: L.journey[legIndex].wp, steps: path.length - 1 });
  highlightStep();
}

function start() { running = true; $("btnStart").textContent = "暂停"; if (phase === "idle") startLeg(); logEvent("▶ 演示开始"); }

function wireUI() {
  $("btnStart").onclick = () => {
    if (phase === "done") { reset(); }
    if (running) { running = false; $("btnStart").textContent = "继续"; logEvent("⏸ 暂停"); }
    else start();
  };
  $("btnStep").onclick = () => {
    if (phase === "idle") { startLeg(); phase = "move"; }
    else if (phase === "plan") phase = "move";
    else if (phase === "move") { dist = total; const p = path[path.length - 1]; mat = { x: p.x, y: p.y }; arrive(); }
    else if (phase === "action") finishAction();
    render();
  };
  $("btnReset").onclick = reset;
  $("speed").oninput = (e) => (speed = +e.target.value);
}
function reset() {
  running = false; legIndex = 0; phase = "idle"; battery = 100; load = false;
  const s = wp[L.start]; mat = { x: s.x, y: s.y }; path = null;
  $("btnStart").textContent = "开始演示"; highlightStep(); logEvent("↺ 已重置"); render();
}

function connectMQTT() {
  setMode("connecting");
  let done = false;
  const to = setTimeout(() => { if (!done) { done = true; setMode("local"); logEvent("MQTT 超时 → 本地模拟"); } }, 4000);
  try {
    mqttClient = mqtt.connect("wss://broker.hivemq.com:8884/mqtt", { clientId: "dt24_" + Math.random().toString(16).slice(2), clean: true, reconnectPeriod: 0 });
    mqttClient.on("connect", () => { done = true; clearTimeout(to); setMode("online"); mqttClient.subscribe(TOPIC_CMD); logEvent("🟢 MQTT 已连接"); publish({ hello: "mat1" }); });
    mqttClient.on("error", () => { if (!done) { done = true; clearTimeout(to); setMode("local"); } });
    mqttClient.on("close", () => { if (mqttMode === "online") setMode("local"); });
    mqttClient.on("message", (t, p) => logMQTT("SUB", t, p.toString()));
  } catch (e) { done = true; clearTimeout(to); setMode("local"); }
}
function setMode(m) {
  mqttMode = m;
  const el = $("stMqtt");
  el.textContent = m === "online" ? "🟢 MQTT 在线" : m === "local" ? "🟡 本地模拟" : "⚪ 连接中…";
  el.className = "val " + (m === "online" ? "ok" : m === "local" ? "warn" : "");
}
function publish(obj) {
  const s = JSON.stringify(obj);
  logMQTT("PUB", TOPIC_TEL, s);
  if (mqttMode === "online" && mqttClient) mqttClient.publish(TOPIC_TEL, s);
}

function render() {
  const cv = $("cv"), ctx = cv.getContext("2d");
  const W = L.grid.cols * CELL, H = L.grid.rows * CELL;
  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = "#0f172a"; ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = "#1e293b"; ctx.lineWidth = 1;
  for (let x = 0; x <= L.grid.cols; x++) { ctx.beginPath(); ctx.moveTo(x * CELL, 0); ctx.lineTo(x * CELL, H); ctx.stroke(); }
  for (let y = 0; y <= L.grid.rows; y++) { ctx.beginPath(); ctx.moveTo(0, y * CELL); ctx.lineTo(W, y * CELL); ctx.stroke(); }
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  L.obstacles.forEach((o) => {
    ctx.fillStyle = o.color + "33"; ctx.strokeStyle = o.color; ctx.lineWidth = 2;
    ctx.fillRect(o.x * CELL, o.y * CELL, o.w * CELL, o.h * CELL);
    ctx.strokeRect(o.x * CELL, o.y * CELL, o.w * CELL, o.h * CELL);
    ctx.fillStyle = o.color; ctx.font = "bold 13px sans-serif";
    ctx.fillText(o.name, (o.x + o.w / 2) * CELL, (o.y + o.h / 2) * CELL);
  });
  if (path) {
    ctx.strokeStyle = "#22d3ee"; ctx.lineWidth = 3; ctx.beginPath();
    path.forEach((p, i) => { const cx = (p.x + 0.5) * CELL, cy = (p.y + 0.5) * CELL; i ? ctx.lineTo(cx, cy) : ctx.moveTo(cx, cy); });
    ctx.stroke();
  }
  if (legIndex < L.journey.length) {
    const t = wp[L.journey[legIndex].wp];
    ctx.strokeStyle = "#f59e0b"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc((t.x + 0.5) * CELL, (t.y + 0.5) * CELL, 8 + 3 * Math.sin(performance.now() / 200), 0, 7); ctx.stroke();
  }
  L.waypoints.forEach((w) => { ctx.fillStyle = "#64748b"; ctx.beginPath(); ctx.arc((w.x + 0.5) * CELL, (w.y + 0.5) * CELL, 3, 0, 7); ctx.fill(); });
  ctx.fillStyle = "#f97316"; ctx.beginPath(); ctx.arc((mat.x + 0.5) * CELL, (mat.y + 0.5) * CELL, 7, 0, 7); ctx.fill();
  ctx.fillStyle = "#fff"; ctx.font = "bold 9px sans-serif"; ctx.fillText("物料", (mat.x + 0.5) * CELL, (mat.y + 0.5) * CELL);
  $("stTask").textContent = legIndex < L.journey.length ? L.journey[legIndex].label : "完成";
  $("stPhase").textContent = { idle: "待命", plan: "寻路中", move: "移动中", action: "作业中", done: "已完成" }[phase];
  $("stPos").textContent = "(" + mat.x.toFixed(1) + ", " + mat.y.toFixed(1) + ")";
  $("stBattery").textContent = battery.toFixed(0) + "%";
  $("stLoad").textContent = load ? "载料" : "空载";
}

function logEvent(msg) { $("elog").insertAdjacentHTML("afterbegin", `<div><span class="t">${new Date().toLocaleTimeString()}</span> ${msg}</div>`); }
function logMQTT(dir, topic, payload) {
  const box = $("mlog");
  box.insertAdjacentHTML("afterbegin", `<div><span class="d ${dir === "PUB" ? "pub" : "sub"}">${dir}</span> <span class="tp">${topic}</span> ${payload}</div>`);
  while (box.children.length > 40) box.removeChild(box.lastChild);
}

init();