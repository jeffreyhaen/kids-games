import { writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { LEVELS } from '../web/games/pakjes/levels.js';
import { isSolved, pushes, stateKey } from '../web/games/pakjes/rules.js';

export function distancesFor(level) {
  const start = stateKey(level, level.start);
  const queue = [{ key: start, state: level.start }];
  const incoming = new Map([[start, []]]);
  const distances = new Map();
  const solved = [];
  for (let i = 0; i < queue.length; i++) {
    const { key, state } = queue[i];
    if (isSolved(level, state)) {
      distances.set(key, 0);
      solved.push(key);
      continue;
    }
    for (const move of pushes(level, state)) {
      const next = stateKey(level, move.state);
      if (!incoming.has(next)) {
        incoming.set(next, []);
        queue.push({ key: next, state: move.state });
      }
      incoming.get(next).push(key);
    }
  }
  for (let i = 0; i < solved.length; i++) {
    const key = solved[i];
    for (const from of incoming.get(key)) {
      if (distances.has(from)) continue;
      distances.set(from, distances.get(key) + 1);
      solved.push(from);
    }
  }
  if (distances.get(start) !== level.minimum) {
    throw new Error(`${level.id}: expected ${level.minimum} pushes, got ${distances.get(start)}`);
  }
  return distances;
}

export function generateHints() {
  const lines = LEVELS.map((level) => {
    const entries = [...distancesFor(level)].sort(([a], [b]) => a - b);
    const bytes = Buffer.alloc(entries.length * 6);
    entries.forEach(([key, distance], i) => {
      bytes.writeUInt32LE(key, i * 6);
      bytes.writeUInt16LE(distance, i * 6 + 4);
    });
    return `  '${level.id}': '${bytes.toString('base64')}',`;
  });
  const text = `export const HINTS = Object.freeze({\n${lines.join('\n')}\n});\n`;
  if (Buffer.byteLength(text) > 96 * 1024) throw new Error('Parcel distance tables exceed 96 KiB');
  return text;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  writeFileSync(new URL('../web/games/pakjes/hints.js', import.meta.url), generateHints());
}
