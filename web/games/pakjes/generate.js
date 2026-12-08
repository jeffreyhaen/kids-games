import { meta } from './meta.js';
import { DIRECTIONS, parseBoard, reach, stateKey } from './rules.js';

const MIN_PUSHES = 18;
const MAX_PUSHES = 29;
const MAX_STATES = 6000;
const ATTEMPTS = 32;
const FALLBACK_SEEDS = [284152133, 2983033001, 2675043838, 4170744100];

function rng(seed) {
  return (n) => {
    seed = (seed + 0x6d2b79f5) | 0;
    let x = Math.imul(seed ^ (seed >>> 15), seed | 1);
    x ^= x + Math.imul(x ^ (x >>> 7), x | 61);
    return ((x ^ (x >>> 14)) >>> 0) % n;
  };
}

function warehouse(pick) {
  const width = 6 + pick(3);
  const height = 6;
  const size = width * height;
  const floor = 23 + pick(6);
  const count = pick(4) === 0 ? 3 : 4;
  const tiles = Array(size).fill('#');
  const frontier = new Set([pick(size)]);
  const cells = [];
  while (cells.length < floor) {
    const cell = [...frontier][pick(frontier.size)];
    frontier.delete(cell);
    cells.push(cell);
    tiles[cell] = '-';
    const adjacent = [cell - width, cell % width === width - 1 ? -1 : cell + 1, cell + width, cell % width ? cell - 1 : -1];
    for (const next of adjacent) {
      if (tiles[next] === '#') frontier.add(next);
    }
  }
  const possible = cells.filter((cell) => [width, -width, 1, -1].some((offset) => {
    const far = cell + 2 * offset;
    if (Math.abs(offset) === 1 && Math.floor(far / width) !== Math.floor(cell / width)) return false;
    return tiles[cell + offset] === '-' && tiles[far] === '-';
  }));
  if (possible.length < count) return null;
  for (let i = 0; i < count; i++) tiles[possible.splice(pick(possible.length), 1)[0]] = '*';
  tiles[cells.find((cell) => tiles[cell] === '-')] = '@';
  const xs = cells.map((cell) => cell % width);
  const ys = cells.map((cell) => Math.floor(cell / width));
  const left = Math.min(...xs);
  const right = Math.max(...xs) + 1;
  const rows = [];
  for (let y = Math.min(...ys); y <= Math.max(...ys); y++) {
    rows.push(tiles.slice(y * width + left, y * width + right).join(''));
  }
  return parseBoard(rows.join('/'));
}

function reverseDistances(level, pick) {
  const distances = new Map();
  const queue = [];
  const candidates = [];
  const add = (state, area, depth) => {
    const key = stateKey(level, state, area);
    if (distances.has(key)) return;
    distances.set(key, depth);
    queue.push({ state, depth });
    if (depth >= MIN_PUSHES && depth <= MAX_PUSHES && state.parcels.filter((pos) => !level.goals.includes(pos)).length >= 3) {
      candidates.push({ state, depth });
    }
  };
  const seen = new Set();
  for (let cart = 0; cart < level.size; cart++) {
    if (seen.has(cart) || level.walls.includes(cart) || level.goals.includes(cart)) continue;
    const state = { cart, parcels: level.goals };
    const area = reach(level, state);
    area.distance.forEach((d, i) => { if (d >= 0) seen.add(i); });
    add(state, area, 0);
  }
  for (let i = 0; i < queue.length; i++) {
    const { state, depth } = queue[i];
    const { distance } = reach(level, state);
    for (const to of state.parcels) {
      for (let dir = 0; dir < DIRECTIONS.length; dir++) {
        const from = level.neighbors[to][dir];
        if (from < 0 || distance[from] < 0) continue;
        const cart = level.neighbors[from][dir];
        if (cart < 0 || state.parcels.includes(cart)) continue;
        const parcels = state.parcels.map((pos) => pos === to ? from : pos).sort((a, b) => a - b);
        const prior = { cart, parcels };
        add(prior, reach(level, prior), depth + 1);
        if (queue.length > MAX_STATES) return null;
      }
    }
  }
  if (!candidates.length) return null;
  const { state, depth } = candidates[pick(candidates.length)];
  const { distance } = reach(level, state);
  const cells = [...distance.keys()].filter((i) => distance[i] >= 0);
  const start = { ...state, cart: cells[pick(cells.length)] };
  return { level: { ...level, start, minimum: depth, tier: meta.randomTier, random: true }, distances };
}

function candidate(seed, previousLayout) {
  const pick = rng(seed);
  const level = warehouse(pick);
  if (!level) return null;
  const layout = `${level.width}x${level.height}:${level.walls.join(',')}`;
  if (layout === previousLayout) return null;
  const puzzle = reverseDistances(level, pick);
  return puzzle && { ...puzzle, layout };
}

export async function randomPuzzle(seed, previousLayout) {
  const pick = rng(seed);
  for (let i = 0; i < ATTEMPTS; i++) {
    const puzzle = candidate(pick(2 ** 32), previousLayout);
    if (puzzle) return puzzle;
    await new Promise((resolve) => setTimeout(resolve, 0));
  }
  const offset = pick(FALLBACK_SEEDS.length);
  for (let i = 0; i < FALLBACK_SEEDS.length; i++) {
    const puzzle = candidate(FALLBACK_SEEDS[(offset + i) % FALLBACK_SEEDS.length], previousLayout);
    if (puzzle) return puzzle;
  }
  throw new Error('No complete Tough parcel puzzle');
}
