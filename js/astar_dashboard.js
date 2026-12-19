// A* 双算法模块（仪表板专用，文件名 astar_dashboard.js 以避开团队 g3 页面的 js/astar.js）
// 1) astarGridPath：车间网格路径规划（地理路径，4 邻域，绕开 blocked 单元）
// 2) astarSchedule：排产决策搜索（节点=排产状态，转移=工序分配，与 scripts/schedule_astar.py 同构）
(function (global) {
  function astarGridPath(layout, start, goal) {
    const cols = layout.grid.cols, rows = layout.grid.rows;
    const blocked = new Set(layout.blocked.map(function (b) { return b[0] + "," + b[1]; }));
    const key = function (c, r) { return c + "," + r; };
    if (blocked.has(key(start[0], start[1])) || blocked.has(key(goal[0], goal[1]))) return null;
    if (start[0] === goal[0] && start[1] === goal[1]) return [start];
    const h = function (c, r) { return Math.abs(c - goal[0]) + Math.abs(r - goal[1]); };
    const open = [{ c: start[0], r: start[1], g: 0, f: h(start[0], start[1]), parent: null }];
    const best = new Map();
    best.set(key(start[0], start[1]), 0);
    const dirs = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    while (open.length) {
      let bi = 0;
      for (let i = 1; i < open.length; i++) if (open[i].f < open[bi].f) bi = i;
      const cur = open.splice(bi, 1)[0];
      if (cur.c === goal[0] && cur.r === goal[1]) {
        const path = [];
        let n = cur;
        while (n) { path.push([n.c, n.r]); n = n.parent; }
        return path.reverse();
      }
      for (let d = 0; d < 4; d++) {
        const nc = cur.c + dirs[d][0], nr = cur.r + dirs[d][1];
        if (nc < 0 || nr < 0 || nc >= cols || nr >= rows) continue;
        if (blocked.has(key(nc, nr))) continue;
        const ng = cur.g + 1, nk = key(nc, nr);
        if (best.has(nk) && best.get(nk) <= ng) continue;
        best.set(nk, ng);
        open.push({ c: nc, r: nr, g: ng, f: ng + h(nc, nr), parent: cur });
      }
    }
    return null;
  }

  function astarSchedule(parts, switchCost) {
    if (switchCost === undefined) switchCost = 2;
    const routes = parts.map(function (p) { return p.route; });
    const n = parts.length;
    const goal = routes.map(function (r) { return r.length; });
    const remainSum = function (prog) {
      let s = 0;
      for (let j = 0; j < n; j++) {
        for (let k = prog[j]; k < routes[j].length; k++) s += routes[j][k].time;
      }
      return s;
    };
    const skey = function (st) { return st.prog.join(",") + "|" + (st.last || "-"); };
    let counter = 0;
    const startState = { prog: new Array(n).fill(0), last: null };
    const open = [{ f: remainSum(startState.prog), tie: counter++, g: 0, state: startState, path: [] }];
    const best = new Map();
    let explored = 0;
    while (open.length) {
      let bi = 0;
      for (let i = 1; i < open.length; i++) {
        const a = open[i], b = open[bi];
        if (a.f < b.f || (a.f === b.f && a.g < b.g)) bi = i;
      }
      const cur = open.splice(bi, 1)[0];
      const sk = skey(cur.state);
      if (best.has(sk)) continue;
      best.set(sk, cur.g);
      explored++;
      let done = true;
      for (let i = 0; i < n; i++) if (cur.state.prog[i] !== goal[i]) { done = false; break; }
      if (done) {
        return { makespan: cur.g, steps: cur.path, statesExplored: explored };
      }
      for (let i = 0; i < n; i++) {
        const prog = cur.state.prog[i];
        if (prog >= routes[i].length) continue;
        const op = routes[i][prog];
        const sw = (cur.state.last !== null && op.machine !== cur.state.last) ? switchCost : 0;
        const add = op.time + sw;
        const newProg = cur.state.prog.slice();
        newProg[i] = prog + 1;
        const newState = { prog: newProg, last: op.machine };
        const nsk = skey(newState);
        if (best.has(nsk)) continue;
        const step = { partId: parts[i].id, partName: parts[i].name, op: op.op, machine: op.machine, time: op.time, switch: sw };
        cur.path.push(step);
        open.push({ f: cur.g + add + remainSum(newProg), tie: counter++, g: cur.g + add, state: newState, path: cur.path.slice() });
        cur.path.pop();
      }
    }
    return null;
  }

  global.AStar = { astarGridPath: astarGridPath, astarSchedule: astarSchedule };
})(window);