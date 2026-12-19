// ============================================================
// scheduler.js —— 工艺路径排产状态 A*（数字孪生车间 排产层）
// 上层：节点 = 排产状态（各零件工艺路线进度 + 机台可用时间 + 已产生延误）
//       转移 = 「把零件 i 的下一道工序分配到某台候选机台」
//       g = 已发生成本（加工 + 换型 + 运输 + 已产生延误）
//       h = 剩余成本可采纳下界（理想并行 / 零换型 / 零延误，宁低估）
//       f = g + W·h（W=1 最优，W>1 快近优）
// 下层：网格地理 A*（astar.js）仅用于把机台间距离换算成运输时间
// ============================================================

/** 机台 = 带 caps 能力字段的障碍/站点 */
function schedMachines(layout) {
  return layout.obstacles.filter((o) => Array.isArray(o.caps) && o.caps.length);
}

/** 机台装卸口：矩形左侧空闲格优先，其次右/上/下，保证确定性 */
function schedPort(ob, blocked, cols, rows) {
  const free = (x, y) => x >= 0 && y >= 0 && x < cols && y < rows && !blocked.has(x + "," + y);
  for (let y = ob.y; y < ob.y + ob.h; y++) if (free(ob.x - 1, y)) return { x: ob.x - 1, y };
  for (let y = ob.y; y < ob.y + ob.h; y++) if (free(ob.x + ob.w, y)) return { x: ob.x + ob.w, y };
  for (let x = ob.x; x < ob.x + ob.w; x++) if (free(x, ob.y - 1)) return { x, y: ob.y - 1 };
  for (let x = ob.x; x < ob.x + ob.w; x++) if (free(x, ob.y + ob.h)) return { x, y: ob.y + ob.h };
  return { x: ob.x, y: ob.y };
}

/** 机台间（及原料库→机台）运输时间矩阵（分钟）：网格 A* 距离 / AGV 速度 */
function schedTransport(layout) {
  const blocked = new Set(layout.blocked);
  const { cols, rows } = layout.grid;
  const perMin = (layout.agv && layout.agv.cellsPerMin) || 10;
  const machines = schedMachines(layout);
  const ports = machines.map((m) => schedPort(m, blocked, cols, rows));
  const raw = layout.waypoints.find((w) => w.id === "wp_raw") || { x: 9, y: 4 };
  const dist = (a, b) => {
    const p = astar({ cols, rows, isBlocked: (x, y) => blocked.has(x + "," + y), start: a, goal: b });
    if (!p) return Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
    let d = 0;
    for (let i = 0; i < p.length - 1; i++) d += Math.hypot(p[i + 1].x - p[i].x, p[i + 1].y - p[i].y);
    return d;
  };
  const T = machines.map((_, i) => machines.map((_, j) => Math.round(dist(ports[i], ports[j]) / perMin)));
  const Traw = ports.map((p) => Math.round(dist(raw, p) / perMin));
  return { machines, ports, T, Traw };
}

/** 优先级分数（Slack + SPT 类）：仅用于候选动作排序，不替代 h */
function schedPriority(part, remaining, now) {
  const slack = part.due - (now + remaining);
  return 1 / (Math.max(slack, 0) + 1) + 1 / (remaining + 1);
}

function schedRemaining(part, prog) {
  let s = 0;
  for (let k = prog; k < part.route.length; k++) s += part.route[k].proc + part.route[k].setup;
  return s;
}

function schedKey(st) {
  return st.prog.join("") + "|" + st.free.join(",") + "|" + st.lastM.join(",") + "|" + st.lastE.join(",") + "|" + st.tard;
}

/** 排产状态 A*。返回 {schedule, metrics, expansions, peakOpen, optimal, capped, W} */
function scheduleAStar(layout, opts) {
  opts = opts || {};
  const W = Math.max(1, Math.round(opts.W || 1));
  const hf = opts.hFactor == null ? 1 : opts.hFactor;
  const maxExpand = opts.maxExpand || 20000;
  const tr = schedTransport(layout);
  const machines = tr.machines;
  const parts = layout.parts;
  const nM = machines.length;

  const init = {
    prog: parts.map(() => 0),
    free: new Array(nM).fill(0),
    lastM: new Array(parts.length).fill(-1),
    lastE: new Array(parts.length).fill(0),
    tard: 0,
  };

  const hOf = (st) => {
    let h = 0;
    for (let i = 0; i < parts.length; i++) h = Math.max(h, schedRemaining(parts[i], st.prog[i]));
    return h;
  };
  const isGoal = (st) => st.prog.every((p, i) => p === parts[i].route.length);

  const gMap = new Map([[schedKey(init), 0]]);
  const parent = new Map();
  const closed = new Set();
  const buckets = [];
  let openSize = 0, minF = 0, peakOpen = 1;
  let expansions = 0, capped = false, goalKey = null;
  const pushNode = (node) => {
    const b = node.f | 0;
    if (!buckets[b]) buckets[b] = [];
    buckets[b].push(node);
    if (b < minF) minF = b;
    openSize++;
    if (openSize > peakOpen) peakOpen = openSize;
  };
  pushNode({ st: init, k: schedKey(init), g: 0, f: W * hf * hOf(init) });

  while (openSize) {
    while (minF < buckets.length && !(buckets[minF] && buckets[minF].length)) minF++;
    if (minF >= buckets.length || !buckets[minF].length) break;
    const cur = buckets[minF].shift();
    openSize--;
    if (cur.g > (gMap.get(cur.k) ?? 1e18) || closed.has(cur.k)) continue;
    if (isGoal(cur.st)) { goalKey = cur.k; break; }
    closed.add(cur.k);
    if (++expansions > maxExpand) { capped = true; break; }

    const cg = gMap.get(cur.k);
    const children = [];
    for (let i = 0; i < parts.length; i++) {
      const k = cur.st.prog[i];
      if (k >= parts[i].route.length) continue;
      const op = parts[i].route[k];
      const pri = schedPriority(parts[i], schedRemaining(parts[i], k), cur.st.lastE[i]);
      for (let mi = 0; mi < nM; mi++) {
        if (machines[mi].caps.indexOf(op.cap) < 0) continue;
        const transport = cur.st.lastM[i] === -1 ? tr.Traw[mi] : tr.T[cur.st.lastM[i]][mi];
        const start = Math.max(cur.st.free[mi], cur.st.lastE[i]);
        const end = start + transport + op.setup + op.proc;
        const tardInc = k + 1 === parts[i].route.length ? Math.max(0, end - parts[i].due) : 0;
        const ng = cg + transport + op.setup + op.proc + tardInc;
        const ns = {
          prog: cur.st.prog.map((v, idx) => (idx === i ? k + 1 : v)),
          free: cur.st.free.map((v, idx) => (idx === mi ? end : v)),
          lastM: cur.st.lastM.map((v, idx) => (idx === i ? mi : v)),
          lastE: cur.st.lastE.map((v, idx) => (idx === i ? end : v)),
          tard: cur.st.tard + tardInc,
        };
        const nk = schedKey(ns);
        if (closed.has(nk)) continue;
        if (ng < (gMap.get(nk) ?? 1e18)) {
          parent.set(nk, { pk: cur.k, i, mi, transport, setup: op.setup, proc: op.proc, start, end, tardInc });
          gMap.set(nk, ng);
          const nf = ng + W * hf * hOf(ns);
          pushNode({ st: ns, k: nk, g: ng, f: nf });
          children.push({ pri, ng, mi, f: nf, i, op: op.op });
        }
      }
    }
    children.sort((a, b) => b.pri - a.pri || a.ng - b.ng);
    if (opts.trace) opts.trace.push({ key: cur.k, st: cur.st, g: cg, h: hOf(cur.st), f: cur.f, children });
  }

  if (!goalKey) {
    const greedy = scheduleGreedy(layout);
    return Object.assign(greedy, { expansions, peakOpen, capped });
  }

  const chain = [];
  let k = goalKey;
  while (parent.has(k)) { const p = parent.get(k); chain.push(p); k = p.pk; }
  chain.reverse();
  const schedule = chain.map((c) => ({
    part: parts[c.i].id,
    machine: machines[c.mi].id, start: c.start, end: c.end,
    setup: c.setup, transport: c.transport, proc: c.proc, tardInc: c.tardInc,
  }));
  // 补 op 名与工序序号：按决策顺序重放
  const prog = parts.map(() => 0);
  schedule.forEach((row) => {
    const pi = parts.findIndex((p) => p.id === row.part);
    row.opIdx = prog[pi];
    row.op = parts[pi].route[prog[pi]].op;
    prog[pi]++;
  });
  const makespan = Math.max(0, ...schedule.map((r) => r.end));
  const totalCost = schedule.reduce((s, r) => s + r.transport + r.setup + r.proc, 0);
  const tardiness = schedule.reduce((s, r) => s + r.tardInc, 0);
  return {
    schedule,
    metrics: { makespan, tardiness, totalCost },
    expansions, peakOpen, optimal: W === 1 && !capped, capped: false, W,
  };
}

/** 贪心兜底：按优先级顺序做列表排产（超限时保证有可行排程） */
function scheduleGreedy(layout) {
  const tr = schedTransport(layout);
  const machines = tr.machines;
  const parts = layout.parts;
  const nM = machines.length;
  const free = new Array(nM).fill(0);
  const lastM = new Array(parts.length).fill(-1);
  const lastE = new Array(parts.length).fill(0);
  let tard = 0;
  const order = parts
    .map((p, i) => ({ i, pri: schedPriority(p, schedRemaining(p, 0), 0) }))
    .sort((a, b) => b.pri - a.pri)
    .map((o) => o.i);
  const schedule = [];
  for (const i of order) {
    const part = parts[i];
    for (let k = 0; k < part.route.length; k++) {
      const op = part.route[k];
      let best = -1, bestEnd = 1e18;
      for (let mi = 0; mi < nM; mi++) {
        if (machines[mi].caps.indexOf(op.cap) < 0) continue;
        const transport = lastM[i] === -1 ? tr.Traw[mi] : tr.T[lastM[i]][mi];
        const end = Math.max(free[mi], lastE[i]) + transport + op.setup + op.proc;
        if (end < bestEnd) { bestEnd = end; best = mi; }
      }
      if (best < 0) return null;
      const transport = lastM[i] === -1 ? tr.Traw[best] : tr.T[lastM[i]][best];
      const start = Math.max(free[best], lastE[i]);
      const end = start + transport + op.setup + op.proc;
      const tardInc = k + 1 === part.route.length ? Math.max(0, end - part.due) : 0;
      tard += tardInc;
      free[best] = end; lastM[i] = best; lastE[i] = end;
      schedule.push({ part: part.id, opIdx: k, op: op.op, machine: machines[best].id, start, end, setup: op.setup, transport, proc: op.proc, tardInc });
    }
  }
  const makespan = Math.max(0, ...schedule.map((r) => r.end));
  return {
    schedule,
    metrics: { makespan, tardiness: tard, totalCost: schedule.reduce((s, r) => s + r.transport + r.setup + r.proc, 0) },
    expansions: 0, peakOpen: 0, optimal: false, capped: false, greedy: true, W: 1,
  };
}