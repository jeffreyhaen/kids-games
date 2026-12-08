export const DIRECTIONS = ['up', 'right', 'down', 'left'];
const DELTAS = [[0, -1], [1, 0], [0, 1], [-1, 0]];
const opposite = (dir) => (dir + 2) % 4;

export function parseBoard(board) {
  const rows = board.split('/');
  const width = rows[0].length;
  const height = rows.length;
  const cells = rows.join('');
  if (!width || rows.some((row) => row.length !== width) || cells.length > 48 || /[^#.@$+*-]/.test(cells)) {
    throw new Error('Invalid parcel board');
  }
  const walls = [];
  const goals = [];
  const parcels = [];
  const carts = [];
  [...cells].forEach((cell, i) => {
    if (cell === '#') walls.push(i);
    if ('.+*'.includes(cell)) goals.push(i);
    if ('$*'.includes(cell)) parcels.push(i);
    if ('@+'.includes(cell)) carts.push(i);
  });
  if (carts.length !== 1 || !parcels.length || parcels.length > 4 || parcels.length !== goals.length) {
    throw new Error('Invalid parcel board pieces');
  }
  const neighbors = [...cells].map((cell, i) => DELTAS.map(([dx, dy]) => {
    const x = i % width + dx;
    const y = Math.floor(i / width) + dy;
    const to = y * width + x;
    return cell === '#' || x < 0 || x >= width || y < 0 || y >= height || cells[to] === '#' ? -1 : to;
  }));
  return { width, height, size: cells.length, walls, goals, neighbors, start: { cart: carts[0], parcels } };
}

export const delivered = (board, state) => state.parcels.filter((pos) => board.goals.includes(pos)).length;
export const isSolved = (board, state) => delivered(board, state) === board.goals.length;

export function neighborKind(board, state, dir) {
  const to = board.neighbors[state.cart][dir];
  if (to < 0 || to === undefined) return 'wall';
  if (!state.parcels.includes(to)) return 'free';
  const beyond = board.neighbors[to][dir];
  return beyond < 0 || state.parcels.includes(beyond) ? 'blocked' : 'parcel';
}

export function step(board, state, dir) {
  const kind = neighborKind(board, state, dir);
  if (kind === 'wall' || kind === 'blocked') return null;
  const cart = board.neighbors[state.cart][dir];
  if (kind === 'free') return { state: { cart, parcels: state.parcels }, pushed: false };
  const to = board.neighbors[cart][dir];
  const parcels = state.parcels.map((pos) => pos === cart ? to : pos).sort((a, b) => a - b);
  return { state: { cart, parcels }, pushed: true };
}

export function reach(board, state) {
  const distance = new Int8Array(board.size).fill(-1);
  const via = new Int8Array(board.size).fill(-1);
  const cells = [state.cart];
  let first = state.cart;
  distance[state.cart] = 0;
  for (let i = 0; i < cells.length; i++) {
    const from = cells[i];
    board.neighbors[from].forEach((to, dir) => {
      if (to < 0 || distance[to] >= 0 || state.parcels.includes(to)) return;
      distance[to] = distance[from] + 1;
      via[to] = dir;
      cells.push(to);
      first = Math.min(first, to);
    });
  }
  return { distance, via, first };
}

export function stateKey(board, state, area = reach(board, state)) {
  return state.parcels.reduce((key, pos) => key * board.size + pos, area.first);
}

export function walkPath(board, area, to) {
  const path = [];
  while (area.distance[to] > 0) {
    const dir = area.via[to];
    path.push({ to, dir });
    to = board.neighbors[to][opposite(dir)];
  }
  return path.reverse();
}

export function* pushes(board, state, area = reach(board, state)) {
  for (const from of state.parcels) {
    for (let dir = 0; dir < DIRECTIONS.length; dir++) {
      const stand = board.neighbors[from][opposite(dir)];
      if (stand < 0 || area.distance[stand] < 0) continue;
      const move = step(board, { ...state, cart: stand }, dir);
      if (move?.pushed) yield { from, stand, dir, state: move.state };
    }
  }
}

export function chooseHint(board, state, lookup) {
  const area = reach(board, state);
  const remaining = lookup(stateKey(board, state, area));
  if (!remaining) return null;
  let hint = null;
  for (const move of pushes(board, state, area)) {
    if (hint && area.distance[hint.stand] <= area.distance[move.stand]) continue;
    if (lookup(stateKey(board, move.state)) !== remaining - 1) continue;
    hint = { from: move.from, stand: move.stand, dir: move.dir };
  }
  return hint;
}

export function stepsBack(board, state, history, lookup) {
  if (lookup(stateKey(board, state)) !== undefined) return 0;
  for (let i = history.length - 1; i >= 0; i--) {
    if (lookup(stateKey(board, history[i])) !== undefined) return history.length - i;
  }
  return null;
}

export function readDistances(encoded) {
  const bytes = Uint8Array.from(atob(encoded), (char) => char.charCodeAt(0));
  const records = bytes.length / 6;
  if (!records || !Number.isInteger(records)) throw new Error('Invalid parcel distance table');
  const view = new DataView(bytes.buffer);
  let previous = -1;
  for (let i = 0; i < records; i++) {
    const key = view.getUint32(i * 6, true);
    if (key <= previous) throw new Error('Unsorted parcel distance table');
    previous = key;
  }
  return (key) => {
    let lo = 0;
    let hi = records - 1;
    while (lo <= hi) {
      const mid = (lo + hi) >>> 1;
      const found = view.getUint32(mid * 6, true);
      if (found === key) return view.getUint16(mid * 6 + 4, true);
      if (found < key) lo = mid + 1;
      else hi = mid - 1;
    }
    return undefined;
  };
}
