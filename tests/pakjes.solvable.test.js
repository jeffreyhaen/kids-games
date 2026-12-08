import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { LEVELS } from '../web/games/pakjes/levels.js';
import { HINTS } from '../web/games/pakjes/hints.js';
import { chooseHint, delivered, isSolved, parseBoard, pushes, reach, readDistances, stateKey, step, stepsBack, walkPath } from '../web/games/pakjes/rules.js';
import { generateHints } from '../tools/gen-pakjes.mjs';

const minima = [1, 2, 3, 4, 5, 7, 8, 8, 10, 12, 15, 15, 18, 21, 22, 24, 25, 29];
const levelFor = (id) => LEVELS.find((level) => level.id === id);
const lookupFor = (level) => readDistances(HINTS[level.id]);

function shortest(level, mayPush = () => true) {
  const queue = [{ state: level.start, depth: 0 }];
  const seen = new Set([stateKey(level, level.start)]);
  for (let i = 0; i < queue.length; i++) {
    const { state, depth } = queue[i];
    if (isSolved(level, state)) return depth;
    for (const move of pushes(level, state)) {
      if (!mayPush(move)) continue;
      const key = stateKey(level, move.state);
      if (seen.has(key)) continue;
      seen.add(key);
      queue.push({ state: move.state, depth: depth + 1 });
    }
  }
  return undefined;
}

test('all 18 fixed boards have reproducible six-byte distance records within 96 KiB', () => {
  assert.equal(LEVELS.length, minima.length);
  const file = readFileSync(new URL('../web/games/pakjes/hints.js', import.meta.url));
  assert.ok(file.length <= 96 * 1024);
  assert.equal(file.toString(), generateHints());
});

for (const [i, level] of LEVELS.entries()) {
  test(`${level.id} wins in exactly ${minima[i]} pushes, played as steps`, () => {
    const lookup = lookupFor(level);
    const minimum = minima[i];
    assert.equal(shortest(level), minimum);
    let state = level.start;
    for (let remaining = minimum; remaining > 0; remaining--) {
      assert.equal(lookup(stateKey(level, state)), remaining);
      const hint = chooseHint(level, state, lookup);
      assert.ok(hint);
      const area = reach(level, state);
      const shortestMoves = [...pushes(level, state, area)]
        .filter((move) => lookup(stateKey(level, move.state)) === remaining - 1)
        .sort((a, b) => area.distance[a.stand] - area.distance[b.stand] || a.from - b.from || a.dir - b.dir);
      assert.deepEqual(hint, { from: shortestMoves[0].from, stand: shortestMoves[0].stand, dir: shortestMoves[0].dir });
      for (const walk of walkPath(level, area, hint.stand)) {
        const move = step(level, state, walk.dir);
        assert.equal(move?.pushed, false);
        assert.equal(move.state.cart, walk.to);
        state = move.state;
      }
      assert.equal(state.cart, hint.stand);
      assert.equal(lookup(stateKey(level, state)), remaining);
      const move = step(level, state, hint.dir);
      assert.equal(move?.pushed, true);
      assert.equal(move.state.cart, hint.from);
      state = move.state;
      assert.equal(lookup(stateKey(level, state)), remaining - 1);
    }
    assert.ok(isSolved(level, state));
  });
}

function play(level, route, state = level.start, history = []) {
  for (const char of route) {
    const move = step(level, state, 'URDL'.indexOf(char));
    assert.ok(move, `illegal ${char} from cart ${state.cart}, parcels ${state.parcels}`);
    if (move.pushed) history.push(state);
    state = move.state;
  }
  return state;
}

test('walls, an open row edge and a second parcel stop a step or push', () => {
  for (const board of ['@$$-..', '@$#.', '-@/$./--', '@$/.#']) {
    const level = parseBoard(board);
    assert.equal(step(level, level.start, 1), null);
  }
});

test('a cart does not fill a goal, and a delivered parcel may have to leave its goal', () => {
  const t15 = levelFor('t1-5');
  assert.equal(delivered(t15, t15.start), 0);
  assert.equal(delivered(t15, play(t15, 'L')), 0);
  for (const id of ['t2-2', 't3-3']) {
    const level = levelFor(id);
    assert.equal(delivered(level, level.start), 1);
    const filled = level.start.parcels.find((pos) => level.goals.includes(pos));
    assert.equal(shortest(level, (move) => move.from !== filled), undefined, id);
  }
});

test('either t1-2 solution wins; walking and further legal pushes do not erase exact recovery', () => {
  const level = levelFor('t1-2');
  for (const route of ['ULUR', 'LURDRU']) {
    const history = [];
    assert.ok(isSolved(level, play(level, route, level.start, history)));
    assert.equal(history.length, 2);
  }
  const lookup = lookupFor(level);
  const history = [];
  const stuck = play(level, 'LUURD', level.start, history);
  assert.equal(stepsBack(level, stuck, history, lookup), 1);
  assert.equal(chooseHint(level, stuck, lookup), null);
  assert.equal(stepsBack(level, play(level, 'L', stuck), history, lookup), 1);
  const further = play(level, 'LDR', stuck, history);
  assert.deepEqual(further.parcels, [18]);
  assert.equal(stepsBack(level, further, history, lookup), 2);
  const once = history.pop();
  assert.deepEqual(once, { cart: 16, parcels: [17] });
  assert.equal(stepsBack(level, once, history, lookup), 1);
  const twice = history.pop();
  assert.deepEqual(twice, { cart: 7, parcels: [12] });
  assert.equal(stepsBack(level, twice, history, lookup), 0);
  assert.ok(isSolved(level, play(level, 'LDDRULUR', twice)));
});
