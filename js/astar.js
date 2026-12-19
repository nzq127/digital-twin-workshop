// ============================================================
// astar.js —— A* 状态搜索算法（数字孪生车间 决策路径）
// 在网格上从 start 走到 goal，避开 blocked 障碍格。
// 支持 8 方向移动（斜走代价 √2），且不允许"穿墙角"。
// ============================================================

/**
 * @param {object} opt
 *  opt.cols, opt.rows      网格尺寸
 *  opt.isBlocked(x,y)      返回 true 表示该格不可走
 *  opt.start {x,y}         起点格
 *  opt.goal  {x,y}         终点格
 * @returns {Array<{x,y}>|null}  路径（含起终点），无解返回 null
 */
function astar(opt) {
  const { cols, rows, isBlocked, start, goal } = opt;
  const key = (x, y) => x + "," + y;
  const H = (x, y) => Math.abs(x - goal.x) + Math.abs(y - goal.y); // 启发：曼哈顿

  // gScore / fScore / parent / closed
  const g = new Map([[key(start.x, start.y), 0]]);
  const f = new Map([[key(start.x, start.y), H(start.x, start.y)]]);
  const parent = new Map();
  const closed = new Set();
  // 开放列表（网格小，直接用数组线性取最小 f）
  const open = [start];

  const DIRS = [
    [1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1],
    [1, 1, Math.SQRT2], [1, -1, Math.SQRT2], [-1, 1, Math.SQRT2], [-1, -1, Math.SQRT2],
  ];

  while (open.length) {
    // 取 f 最小
    let bi = 0;
    for (let i = 1; i < open.length; i++) {
      if ((f.get(key(open[i].x, open[i].y)) ?? 1e9) < (f.get(key(open[bi].x, open[bi].y)) ?? 1e9)) bi = i;
    }
    const cur = open.splice(bi, 1)[0];
    const ck = key(cur.x, cur.y);

    if (cur.x === goal.x && cur.y === goal.y) {
      // 回溯路径：把 "x,y" 字符串还原成坐标对象
      const path = [];
      let k = ck;
      while (k) { const [x, y] = k.split(",").map(Number); path.push({ x, y }); k = parent.get(k); }
      return path.reverse();
    }
    closed.add(ck);

    for (const [dx, dy, cost] of DIRS) {
      const nx = cur.x + dx, ny = cur.y + dy;
      if (nx < 0 || ny < 0 || nx >= cols || ny >= rows) continue;
      if (isBlocked(nx, ny)) continue;
      // 斜走时禁止穿过两个障碍之间的墙角
      if (dx !== 0 && dy !== 0) {
        if (isBlocked(cur.x + dx, cur.y) && isBlocked(cur.x, cur.y + dy)) continue;
      }
      const nk = key(nx, ny);
      if (closed.has(nk)) continue;
      const ng = (g.get(ck) ?? 1e9) + cost;
      if (ng < (g.get(nk) ?? 1e9)) {
        parent.set(nk, ck);
        g.set(nk, ng);
        f.set(nk, ng + H(nx, ny));
        if (!open.some((o) => o.x === nx && o.y === ny)) open.push({ x: nx, y: ny });
      }
    }
  }
  return null; // 无解
}