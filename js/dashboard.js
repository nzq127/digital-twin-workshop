// 仪表板主控：加载契约数据 → 渲染车间/齿轮箱 → A* 排产 → 模拟执行 → MQTT 上报
(function () {
  const $ = function (id) { return document.getElementById(id); };
  const mapCanvas = $("mapCanvas"), mapCtx = mapCanvas.getContext("2d");
  const gearCanvas = $("gearboxCanvas"), gearCtx = gearCanvas.getContext("2d");

  const ZONE_NAMES = { warehouse: "原料库", cnc: "CNC加工区", assembly: "装配区", finished: "成品库", charging: "充电桩" };
  const ZONE_COLORS = { warehouse: "#4aa3ff", cnc: "#ffb43c", assembly: "#78ffa0", finished: "#c878ff", charging: "#ff7878" };
  const WP_NAMES = { home: "出发点", warehouse_pick: "取料点", cnc_load: "上料点", assembly: "合装点", finished_store: "入库点", charging: "充电点" };
  const TEMP_THRESHOLD = 82;

  const state = {
    layout: null, order: null, calc: null, routes: null, schedule: null, fasteners: null,
    liveResult: null,
    running: false, finished: false, speed: 1,
    agv: null, agvCell: null, path: null, pathIdx: 0, moveProgress: 0,
    queue: [], phase: "idle", dwell: 0, phaseNeed: 0, currentTask: "",
    stepIdx: 0, temp: 42, bearingRed: false, alarmFired: false, fastenerAnim: 0, gearAngle: 0,
    alarms: [], telemetry: [],
  };
  const twin = new TwinMQTT();

  function cellOf(x, y) {
    const cs = state.layout.meta.cellSize;
    return [Math.floor(x / cs), Math.floor(y / cs)];
  }
  function centerOf(c, r) {
    const cs = state.layout.meta.cellSize;
    return [(c + 0.5) * cs, (r + 0.5) * cs];
  }
  function wpCell(name) {
    const p = state.layout.waypoints[name];
    return cellOf(p[0], p[1]);
  }

  async function loadAll() {
    const get = function (u) { return fetch(u).then(function (r) { return r.json(); }); };
    const results = await Promise.all([
      get("Output_Data/layout.json"), get("Output_Data/gearbox_order.json"), get("Output_Data/gearbox_calc.json"),
      get("Output_Data/process_routes.json"), get("Output_Data/schedule_result.json"), get("Output_Data/fasteners.json"),
    ]);
    state.layout = results[0]; state.order = results[1]; state.calc = results[2];
    state.routes = results[3]; state.schedule = results[4]; state.fasteners = results[5];
  }

  // ---------- 车间地图 ----------
  function drawMap() {
    const L = state.layout;
    if (!L) return;
    const cs = L.meta.cellSize;
    const W = mapCanvas.width, H = mapCanvas.height;
    const s = Math.min(W / L.meta.width, H / L.meta.height);
    const ox = (W - L.meta.width * s) / 2;
    const X = function (x) { return ox + x * s; };
    const Y = function (y) { return (H - L.meta.height * s) / 2 + (L.meta.height - y) * s; };
    mapCtx.fillStyle = "#0d1420";
    mapCtx.fillRect(0, 0, W, H);
    mapCtx.strokeStyle = "#16202e";
    mapCtx.lineWidth = 1;
    for (let c = 0; c <= L.grid.cols; c++) {
      mapCtx.beginPath(); mapCtx.moveTo(X(c * cs), Y(0)); mapCtx.lineTo(X(c * cs), Y(L.meta.height)); mapCtx.stroke();
    }
    for (let r = 0; r <= L.grid.rows; r++) {
      mapCtx.beginPath(); mapCtx.moveTo(X(0), Y(r * cs)); mapCtx.lineTo(X(L.meta.width), Y(r * cs)); mapCtx.stroke();
    }
    mapCtx.fillStyle = "#3a2030";
    L.blocked.forEach(function (b) {
      mapCtx.fillRect(X(b[0] * cs), Y((b[1] + 1) * cs), cs * s, cs * s);
    });
    Object.keys(L.zones).forEach(function (key) {
      const z = L.zones[key];
      const col = ZONE_COLORS[key] || "#888888";
      mapCtx.fillStyle = col + "22";
      mapCtx.fillRect(X(z.x), Y(z.y + z.h), z.w * s, z.h * s);
      mapCtx.strokeStyle = col;
      mapCtx.strokeRect(X(z.x), Y(z.y + z.h), z.w * s, z.h * s);
      mapCtx.fillStyle = col;
      mapCtx.font = "13px sans-serif";
      mapCtx.fillText(ZONE_NAMES[key] || key, X(z.x) + 6, Y(z.y + z.h) + 17);
    });
    mapCtx.strokeStyle = "#3d5a80";
    mapCtx.setLineDash([6, 6]);
    mapCtx.beginPath();
    L.journey.forEach(function (name, i) {
      const p = L.waypoints[name];
      if (i === 0) mapCtx.moveTo(X(p[0]), Y(p[1])); else mapCtx.lineTo(X(p[0]), Y(p[1]));
    });
    mapCtx.stroke();
    mapCtx.setLineDash([]);
    Object.keys(L.waypoints).forEach(function (name) {
      const p = L.waypoints[name];
      mapCtx.fillStyle = "#ffd166";
      mapCtx.beginPath(); mapCtx.arc(X(p[0]), Y(p[1]), 4, 0, 7); mapCtx.fill();
      mapCtx.fillStyle = "#9fb3c8";
      mapCtx.font = "11px sans-serif";
      mapCtx.fillText(WP_NAMES[name] || name, X(p[0]) + 7, Y(p[1]) - 6);
    });
    if (state.path) {
      mapCtx.strokeStyle = "#22d3ee";
      mapCtx.lineWidth = 2;
      mapCtx.beginPath();
      state.path.forEach(function (cell, i) {
        const p = centerOf(cell[0], cell[1]);
        if (i === 0) mapCtx.moveTo(X(p[0]), Y(p[1])); else mapCtx.lineTo(X(p[0]), Y(p[1]));
      });
      mapCtx.stroke();
      mapCtx.lineWidth = 1;
    }
    if (state.phase === "assembly" || state.fastenerAnim > 0) {
      drawFasteners(X, Y, s);
    }
    if (state.agv) {
      mapCtx.fillStyle = state.bearingRed ? "#ff3b30" : "#ffd60a";
      mapCtx.beginPath(); mapCtx.arc(X(state.agv[0]), Y(state.agv[1]), 7, 0, 7); mapCtx.fill();
      mapCtx.strokeStyle = "#0d1420"; mapCtx.stroke();
    }
  }

  function drawFasteners(X, Y, s) {
    const p = state.layout.waypoints.assembly;
    const px = X(p[0]), py = Y(p[1]);
    const bolts = Math.ceil(4 * state.fastenerAnim);
    const nuts = Math.ceil(4 * state.fastenerAnim);
    const washers = Math.ceil(8 * state.fastenerAnim);
    mapCtx.font = "11px sans-serif";
    for (let i = 0; i < bolts; i++) {
      const ang = (Math.PI / 2) * i + Math.PI / 4;
      mapCtx.fillStyle = "#ffd166";
      mapCtx.beginPath();
      mapCtx.arc(px + 26 * Math.cos(ang), py - 26 * Math.sin(ang), 4, 0, 7);
      mapCtx.fill();
    }
    for (let i = 0; i < nuts; i++) {
      mapCtx.fillStyle = "#ff9f43";
      mapCtx.fillRect(px - 40 + i * 9, py + 16, 6, 6);
    }
    for (let i = 0; i < washers; i++) {
      mapCtx.strokeStyle = "#cfd8dc";
      mapCtx.beginPath();
      mapCtx.arc(px - 44 + i * 7, py + 32, 2.6, 0, 7);
      mapCtx.stroke();
    }
    if (state.fastenerAnim >= 1) {
      mapCtx.fillStyle = "#78ffa0";
      mapCtx.fillText("合装完成（含紧固件 · 项目一）", px - 60, py - 34);
    }
  }

  // ---------- 齿轮箱小图（项目二） ----------
  function miniCircle(ctx, x, y, r, color) {
    ctx.strokeStyle = color;
    ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.stroke();
  }
  function miniLine(ctx, x1, y1, x2, y2, color) {
    ctx.strokeStyle = color;
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
  }
  function drawGearMini(ctx, x, y, gear, color, scale, theta) {
    theta = theta || 0;
    miniCircle(ctx, x, y, gear.d / 2 * scale, color);
    miniCircle(ctx, x, y, gear.da / 2 * scale, color);
    const n = Math.min(gear.z, 16);
    for (let k = 0; k < n; k++) {
      const ang = (2 * Math.PI * k) / n + theta;
      miniLine(ctx, x + gear.df / 2 * scale * Math.cos(ang), y - gear.df / 2 * scale * Math.sin(ang),
               x + gear.da / 2 * scale * Math.cos(ang), y - gear.da / 2 * scale * Math.sin(ang), color);
    }
    const mx = x + gear.d / 2 * scale * Math.cos(theta);
    const my = y - gear.d / 2 * scale * Math.sin(theta);
    ctx.fillStyle = color;
    ctx.beginPath(); ctx.arc(mx, my, 2.5, 0, 7); ctx.fill();
  }
  function drawGearbox() {
    const c = state.calc, o = state.order;
    if (!c || !o) return;
    const W = gearCanvas.width, H = gearCanvas.height;
    gearCtx.clearRect(0, 0, W, H);
    gearCtx.fillStyle = "#0d1420";
    gearCtx.fillRect(0, 0, W, H);
    const a = c.centerDistance;
    const spanY = a + (c.gear.da + c.pinion.da) / 2;
    const scale = Math.min((W - 60) / (o.housing.L + 80), (H - 50) / spanY);
    const cx = W / 2, cy = H / 2 + 8;
    const X = function (x) { return cx + x * scale; };
    const Y = function (y) { return cy - y * scale; };
    gearCtx.strokeStyle = "#4aa3ff";
    gearCtx.lineWidth = 1.5;
    gearCtx.strokeRect(X(-o.housing.L / 2), Y(o.housing.W / 2), o.housing.L * scale, o.housing.W * scale);
    miniCircle(gearCtx, X(0), Y(0), o.housing.centerHole / 2 * scale, "#4aa3ff");
    const shaftLen = o.housing.L + 60;
    [a / 2, -a / 2].forEach(function (sy) {
      miniLine(gearCtx, X(-shaftLen / 2), Y(sy + o.bore / 2), X(shaftLen / 2), Y(sy + o.bore / 2), "#9fb3c8");
      miniLine(gearCtx, X(-shaftLen / 2), Y(sy - o.bore / 2), X(shaftLen / 2), Y(sy - o.bore / 2), "#9fb3c8");
    });
    drawGearMini(gearCtx, X(-30), Y(a / 2), c.pinion, "#ffb43c", scale, state.gearAngle);
    drawGearMini(gearCtx, X(-30), Y(-a / 2), c.gear, "#78ffa0", scale, -state.gearAngle / (c.ratio || 3));
    if (state.running && state.phase === "process") {
      const mxp = X(-30), myp = Y(a / 2 - c.pinion.d / 2);
      const glow = gearCtx.createRadialGradient(mxp, myp, 0, mxp, myp, 13);
      glow.addColorStop(0, "rgba(255,190,70,0.85)");
      glow.addColorStop(1, "rgba(255,190,70,0)");
      gearCtx.fillStyle = glow;
      gearCtx.beginPath(); gearCtx.arc(mxp, myp, 13, 0, 7); gearCtx.fill();
      gearCtx.fillStyle = "#ffd166";
      for (let s = 0; s < 5; s++) {
        const sa = state.gearAngle * 2.5 + s * 1.256;
        const sr = 4 + 5 * Math.abs(Math.sin(sa * 1.7));
        gearCtx.beginPath();
        gearCtx.arc(mxp + sr * Math.cos(sa), myp + sr * Math.sin(sa), 1.4, 0, 7);
        gearCtx.fill();
      }
    }
    const bcol = state.bearingRed ? "#ff3b30" : "#4aa3ff";
    [-1, 1].forEach(function (sx) {
      [-1, 1].forEach(function (sy) {
        const bx = X(sx * 110), by = Y(sy * a / 2);
        miniCircle(gearCtx, bx, by, o.bearing.outerD / 2 * scale, bcol);
        miniCircle(gearCtx, bx, by, o.bearing.innerD / 2 * scale, bcol);
        const shaftAng = sy > 0 ? state.gearAngle : -state.gearAngle / (c.ratio || 3);
        const ir = o.bearing.innerD / 2 * scale;
        miniLine(gearCtx, bx, by, bx + ir * Math.cos(shaftAng), by - ir * Math.sin(shaftAng), bcol);
      });
    });
    gearCtx.fillStyle = "#ffd166";
    [45, 135, 225, 315].forEach(function (deg) {
      const ang = (deg * Math.PI) / 180;
      gearCtx.beginPath();
      gearCtx.arc(X(32 * Math.cos(ang)), Y(32 * Math.sin(ang)), 3, 0, 7);
      gearCtx.fill();
    });
    gearCtx.fillStyle = "#cfe3ff";
    gearCtx.font = "12px sans-serif";
    gearCtx.fillText("m" + o.module + "  z" + o.z1 + "/z" + o.z2 + "  i=" + c.ratio.toFixed(1) + "  a=" + a.toFixed(0), 10, 18);
    if (state.bearingRed) {
      gearCtx.fillStyle = "#ff3b30";
      gearCtx.fillText("轴承超温报警（>" + TEMP_THRESHOLD + "°C）", W - 170, 18);
    }
  }

  // ---------- 面板渲染 ----------
  function renderOrderCard() {
    const o = state.order, c = state.calc;
    $("orderCard").innerHTML =
      "订单 <b>" + o.orderId + "</b> · 数量 <b>" + o.quantity + "</b><br>" +
      "m=" + o.module + "  z1=" + o.z1 + "  z2=" + o.z2 + " → 减速比 i=<b>" + c.ratio.toFixed(1) + "</b>  中心距 a=<b>" + c.centerDistance.toFixed(1) + "</b><br>" +
      "小齿轮 d" + c.pinion.d + " / da" + c.pinion.da + " / df" + c.pinion.df + "<br>" +
      "大齿轮 d" + c.gear.d + " / da" + c.gear.da + " / df" + c.gear.df + "<br>" +
      "箱体 " + o.housing.L + "×" + o.housing.W + "×" + o.housing.H + " 壁厚" + o.housing.wall + "<br>" +
      "紧固件（项目一）：螺栓×" + o.fasteners.qty.bolt + " 螺母×" + o.fasteners.qty.nut + " 垫圈×" + o.fasteners.qty.washer + "<br>" +
      "BOM <b>" + c.bomRows + "</b> 行";
  }

  function renderSchedule() {
    const py = state.schedule, live = state.liveResult;
    const match = live && py.makespan === live.makespan;
    $("schedSummary").innerHTML =
      "Python 基准：makespan=<b>" + py.makespan + "</b>，搜索状态 " + py.statesExplored + "<br>" +
      "JS 实时重算：makespan=<b>" + (live ? live.makespan : "—") + "</b>，状态 " + (live ? live.statesExplored : "—") +
      " " + (match ? "✓ 一致" : "✗ 不一致");
    const list = $("schedList");
    list.innerHTML = "";
    py.steps.forEach(function (st, i) {
      const li = document.createElement("li");
      li.textContent = st.seq + ". " + st.partName + " · " + st.op + "（" + st.machine + "，" + st.time + "u" +
        (st.switch ? " +换型" + st.switch : "") + "）";
      if (i < state.stepIdx) li.className = "done";
      else if (i === state.stepIdx && (state.running || state.phase === "process")) li.className = "current";
      list.appendChild(li);
    });
    const cur = list.querySelector(".current");
    if (cur) cur.scrollIntoView({ block: "nearest" });
  }

  function updateTempCard() {
    const hot = state.temp > TEMP_THRESHOLD;
    $("tempCard").innerHTML = "轴承温度：<b style='color:" + (hot ? "#ff3b30" : "#34d399") + "'>" +
      state.temp.toFixed(1) + "°C</b>（阈值 " + TEMP_THRESHOLD + "°C，超过→轴承变红+报警）";
  }

  function pushAlarm(text, level) {
    state.alarms.unshift({ text: text, level: level || "warn" });
    if (state.alarms.length > 12) state.alarms.pop();
    const ul = $("alarmList");
    ul.innerHTML = "";
    state.alarms.forEach(function (al) {
      const li = document.createElement("li");
      li.className = al.level;
      li.textContent = al.text;
      ul.appendChild(li);
    });
  }

  function pushTelemetry(payload) {
    state.telemetry.unshift(payload);
    if (state.telemetry.length > 20) state.telemetry.pop();
    const ul = $("telemetryList");
    ul.innerHTML = "";
    state.telemetry.forEach(function (t) {
      const li = document.createElement("li");
      li.textContent = t.state + " · " + (t.task || "") + " · (" + (t.pos ? t.pos.map(Math.round).join(",") : "") + ")";
      ul.appendChild(li);
    });
  }

  // ---------- MQTT ----------
  twin.setStatus(function (st) {
    $("mqttBadge").textContent = st.text;
    $("mqttBadge").className = "badge " + (st.mode === "mqtt" ? "badge-ok" : "badge-warn");
    $("modeBadge").textContent = "模式：" + (st.mode === "mqtt" ? "在线 MQTT" : "本地模拟");
  });
  twin.onMessage(function (topic, data) {
    if (topic === "factory/gearbox/temp" && twin.mode === "mqtt" && typeof data === "number") {
      state.temp = data;
      updateTempCard();
      if (data > TEMP_THRESHOLD && !state.bearingRed) {
        state.bearingRed = true;
        pushAlarm("外部传感器：" + data + "°C 超过阈值，轴承变红", "warn");
        setTimeout(function () { state.bearingRed = false; }, 4000);
      }
    }
    if (topic === "factory/alarm" && data && !data._local) {
      pushAlarm(data.message || JSON.stringify(data), data.level || "warn");
    }
    if (topic === "factory/workshop/cmd" && data && data.cmd) {
      if (data.cmd === "pause") { state.running = false; }
      else if (data.cmd === "start") { state.running = true; }
      else if (data.cmd === "stop") { resetRun(); }
    }
  });

  function publishTelemetry(st) {
    const payload = {
      agent: "AGV-01", state: st, task: state.currentTask,
      pos: state.agv ? [Math.round(state.agv[0]), Math.round(state.agv[1])] : null,
      step: state.stepIdx + 1,
    };
    twin.publish(MQTT_TOPICS.telemetry, payload);
    pushTelemetry(payload);
  }
  function publishTemp() {
    twin.publish(MQTT_TOPICS.temp, Math.round(state.temp * 10) / 10);
  }
  function triggerAlarm(message) {
    pushAlarm(message, "warn");
    state.bearingRed = true;
    twin.publish(MQTT_TOPICS.alarm, { level: "warn", code: "TEMP_HIGH", message: message, _local: true });
    setTimeout(function () { state.bearingRed = false; }, 4000);
  }

  // ---------- 模拟执行 ----------
  function buildQueue() {
    const q = [{ type: "move", wp: "warehouse_pick", task: "取料" }];
    state.schedule.steps.forEach(function (st, i) {
      if (st.machine !== "原料库") q.push({ type: "move", wp: "cnc_load", task: "上料:" + st.op });
      q.push({ type: "process", stepIdx: i });
    });
    q.push({ type: "move", wp: "assembly", task: "合装" });
    q.push({ type: "assembly" });
    q.push({ type: "move", wp: "finished_store", task: "成品入库" });
    q.push({ type: "store" });
    q.push({ type: "move", wp: "charging", task: "充电" });
    q.push({ type: "charge" });
    return q;
  }

  function startMove(wpName, task) {
    const path = AStar.astarGridPath(state.layout, state.agvCell, wpCell(wpName)) || [state.agvCell, wpCell(wpName)];
    state.path = path;
    state.pathIdx = 0;
    state.moveProgress = 0;
    state.phase = "move";
    state.currentTask = task;
    $("phaseLabel").textContent = "移动 → " + task;
  }

  function nextJob() {
    const job = state.queue[0];
    if (!job) { finishRun(); return; }
    if (job.type === "move") startMove(job.wp, job.task);
    else onArrive();
  }

  function onArrive() {
    const job = state.queue[0];
    if (!job) { finishRun(); return; }
    if (job.type === "process") {
      state.phase = "process";
      state.dwell = 0;
      state.phaseNeed = state.schedule.steps[job.stepIdx].time * 0.4;
      $("phaseLabel").textContent = "加工：" + state.schedule.steps[job.stepIdx].op;
    } else if (job.type === "assembly") {
      state.phase = "assembly";
      state.dwell = 0;
      state.phaseNeed = 2.5;
      state.fastenerAnim = 0;
      $("phaseLabel").textContent = "合装（含紧固件）";
    } else if (job.type === "store") {
      state.phase = "store";
      state.dwell = 0;
      state.phaseNeed = 1;
      $("phaseLabel").textContent = "成品入库";
    } else if (job.type === "charge") {
      state.phase = "charge";
      state.dwell = 0;
      state.phaseNeed = 1;
      $("phaseLabel").textContent = "AGV 充电";
    }
  }

  function finishRun() {
    state.finished = true;
    state.running = false;
    state.phase = "idle";
    state.path = null;
    $("phaseLabel").textContent = "全流程完成（取料→加工→合装→入库→充电）";
    twin.publish(MQTT_TOPICS.alarm, { level: "info", code: "RUN_DONE", message: "全流程模拟完成", _local: true });
    renderSchedule();
  }

  function resetRun() {
    state.running = false;
    state.finished = false;
    state.queue = [];
    state.phase = "idle";
    state.stepIdx = 0;
    state.temp = 42;
    state.alarmFired = false;
    state.bearingRed = false;
    state.fastenerAnim = 0;
    state.gearAngle = 0;
    state.path = null;
    state.alarms = [];
    state.telemetry = [];
    state.agv = state.layout.waypoints.home.slice();
    state.agvCell = cellOf(state.agv[0], state.agv[1]);
    $("phaseLabel").textContent = "待机";
    $("alarmList").innerHTML = "";
    $("telemetryList").innerHTML = "";
    updateTempCard();
    renderSchedule();
  }

  let lastTs = 0, lastPublish = 0, lastTempPublish = 0;
  function tick(ts) {
    requestAnimationFrame(tick);
    const dt = Math.min((ts - lastTs) / 1000, 0.1);
    lastTs = ts;
    if (state.running && !state.finished && state.queue.length) {
      const spd = state.speed;
      if (state.phase === "move") {
        state.moveProgress += 6 * spd * dt;
        while (state.moveProgress >= 1 && state.pathIdx < state.path.length - 1) {
          state.pathIdx++;
          state.moveProgress -= 1;
        }
        const p = centerOf(state.path[state.pathIdx][0], state.path[state.pathIdx][1]);
        state.agv = [p[0], p[1]];
        if (state.pathIdx >= state.path.length - 1) {
          state.agvCell = state.path[state.path.length - 1];
          state.queue.shift();
          onArrive();
        }
        if (ts - lastPublish > 300) { publishTelemetry("moving"); lastPublish = ts; }
      } else if (state.phase === "process") {
        state.dwell += dt * spd;
        const step = state.schedule.steps[state.queue[0].stepIdx];
        state.temp = 42 + 3.4 * (state.stepIdx + state.dwell / state.phaseNeed);
        if (state.stepIdx === 9 && !state.alarmFired) {
          state.alarmFired = true;
          state.temp = 85;
          triggerAlarm("轴承温度 85.0°C 超过 " + TEMP_THRESHOLD + "°C 阈值");
        }
        if (ts - lastTempPublish > 500) { publishTemp(); lastTempPublish = ts; updateTempCard(); }
        if (state.dwell >= state.phaseNeed) {
          state.stepIdx++;
          state.queue.shift();
          publishTelemetry("processed:" + step.op);
          renderSchedule();
          nextJob();
        }
      } else if (state.phase === "assembly") {
        state.dwell += dt * spd;
        state.fastenerAnim = Math.min(state.dwell / state.phaseNeed, 1);
        if (state.dwell >= state.phaseNeed) {
          state.queue.shift();
          publishTelemetry("assembled");
          nextJob();
        }
      } else if (state.phase === "store" || state.phase === "charge") {
        state.dwell += dt * spd;
        if (state.dwell >= state.phaseNeed) {
          state.queue.shift();
          publishTelemetry(state.phase === "store" ? "stored" : "charging");
          nextJob();
        }
      }
    }
    if (state.running && !state.finished) {
      state.gearAngle += 2.2 * state.speed * dt;
    }
    drawMap();
    drawGearbox();
  }

  // ---------- 控件 ----------
  $("btnStart").addEventListener("click", function () {
    if (state.finished) resetRun();
    if (!state.queue.length) {
      state.queue = buildQueue();
      startMove(state.queue[0].wp, state.queue[0].task);
    }
    state.running = true;
    twin.publish(MQTT_TOPICS.cmd, { cmd: "start", _local: true });
  });
  $("btnPause").addEventListener("click", function () {
    state.running = false;
    $("phaseLabel").textContent = "已暂停";
  });
  $("btnReset").addEventListener("click", resetRun);
  $("speedRange").addEventListener("input", function (e) { state.speed = Number(e.target.value); });

  // ---------- 初始化 ----------
  async function init() {
    try {
      await loadAll();
    } catch (err) {
      $("orderCard").innerHTML = '<b style="color:#ff3b30">⚠ 数据加载失败：' + err.message + "</b><br>你很可能<b>直接双击</b>打开了 index.html（地址栏是 file:///…），浏览器会拦截 fetch。<br><br>正确打开方式：<br>① <b>http://localhost:8001/</b>（本地服务器已在运行）<br>② 或先运行 <b>python -m http.server 8001</b> 再访问该地址<br>③ 部署后为 GitHub Pages 链接";
      $("phaseLabel").textContent = "加载失败（需 HTTP 服务）";
      $("schedSummary").innerHTML = '<span style="color:#ff3b30">数据未加载，说明见「MES 订单」卡片</span>';
      return;
    }
    state.agv = state.layout.waypoints.home.slice();
    state.agvCell = cellOf(state.agv[0], state.agv[1]);
    state.liveResult = AStar.astarSchedule(state.routes.parts, state.routes.switchCost);
    renderOrderCard();
    renderSchedule();
    updateTempCard();
    drawMap();
    drawGearbox();
    await twin.connect();
    twin.publish(MQTT_TOPICS.order, state.order);
    requestAnimationFrame(tick);
  }
  init();
})();