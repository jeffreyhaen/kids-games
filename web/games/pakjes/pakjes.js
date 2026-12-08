import { meta } from './meta.js';
import { LEVELS, TIERS } from './levels.js';
import { DIRECTIONS, chooseHint, delivered, isSolved, neighborKind, reach, readDistances, stateKey, step, stepsBack, walkPath } from './rules.js';
import { arrowSvg, boardSvg, howSvg, slideStep, tileSvg, winSvg } from './art.js';
import * as store from '../../js/storage.js';
import { foldLocked } from '../../js/fold.js';
import { isFreeOnly } from '../../js/free-only.js';
import { levelCell, menuHead, menuLine, optionCard } from '../../js/menu.js';
import { generate, newSeed, randomCard } from '../../js/random.js';

const randomTier = { tier: meta.randomTier };
const $ = (sel) => document.querySelector(sel);
const focus = (el) => el?.focus({ preventScroll: true });
const setText = (el, text) => { if (el.textContent !== text) el.textContent = text; };
const MIN_SWIPE = 20;

export function createPakjes(shell) {
  const { t, tap } = shell;
  const menu = $('#pakjes-menu');
  const playScreen = $('#screen-pakjes');
  const menuScreen = $('#screen-pakjes-menu');
  const board = $('#pp-board');
  const art = $('#pp-art');
  const overlay = $('#overlay');
  const on = (el) => el.classList.contains('active');
  const locked = (level) => meta.isLocked(level, shell.unlock.owned);
  const seenHow = () => store.loadGameOption(meta.id, 'howSeen', {}) || {};
  const tierTitle = (tier) => t(`pakjes.tier.${tier}`);
  const levelTitle = (level) => t(level.random ? 'pakjes.randomLevel' : 'pakjes.level', { tier: tierTitle(level.tier), n: level.n });
  const direction = (dir) => t(`pakjes.${DIRECTIONS[dir]}`);
  const arrowKeys = DIRECTIONS.map((dir) => `Arrow${dir[0].toUpperCase()}${dir.slice(1)}`);
  let game = null;
  let card = null;
  let swipe = null;
  let arrowTap = null;
  let request = 0;
  let loadError = false;
  let importAttempts = 0;
  let lastLayout;
  let nextRandom;
  const distances = new Map();
  const playing = () => game && !game.done && !document.hidden && on(playScreen) && overlay.hidden;

  function renderMenu() {
    menu.replaceChildren();
    const how = optionCard({ art: howSvg(), title: t('pakjes.howTitle'), sub: t('pakjes.controls') });
    how.id = 'pakjes-how';
    how.addEventListener('click', () => {
      tap();
      request++;
      showHow(false, how);
    });
    if (game && !game.done && !locked(game.level)) {
      const cont = optionCard({ art: tileSvg(), title: t('pakjes.continue'), sub: levelTitle(game.level) });
      cont.id = 'pakjes-continue';
      cont.addEventListener('click', () => {
        tap();
        resume();
      });
      menu.append(cont);
    }
    menu.append(how);
    const line = menuLine(loadError ? t('pakjes.loadError') : '');
    line.id = 'pp-load-error';
    line.setAttribute('role', 'status');
    menu.append(line);
    const stars = store.loadProgress(meta.id).stars;
    let nextFound = false;
    for (const tier of TIERS) {
      const title = tierTitle(tier);
      menu.append(menuHead(title));
      const grid = document.createElement('div');
      grid.className = 'level-grid pp-levels';
      for (const level of LEVELS.filter((entry) => entry.tier === tier)) {
        const unavailable = locked(level);
        const earned = unavailable ? 0 : stars[level.id] || 0;
        const next = !unavailable && !earned && !nextFound;
        nextFound ||= next;
        const b = levelCell({ num: level.n, stars: earned, locked: unavailable, next });
        b.dataset.level = level.id;
        const label = levelTitle(level);
        b.setAttribute('aria-label', unavailable ? t('pakjes.levelLocked', { level: label }) : earned ? t('pakjes.levelDone', { level: label }) : label);
        b.addEventListener('click', () => {
          tap();
          start(level);
        });
        grid.append(b);
      }
      if (tier === meta.randomTier) {
        grid.append(randomCard({
          t, tap, locked: locked(randomTier), solved: store.loadRandomSolved(meta.id)[tier],
          onPlay: startRandom, onLocked: offer,
        }));
      }
      menu.append(grid);
    }
    foldLocked(menu);
  }

  function loadingFailed(failed) {
    loadError = failed;
    const line = $('#pp-load-error');
    if (!line) return;
    setText(line, failed ? t('pakjes.loadError') : '');
  }

  function offer() {
    shell.offerUnlock(t('pakjes.lockedLead'));
  }

  async function lookupFor(level) {
    if (!distances.has(level.id)) {
      const path = importAttempts ? `./hints.js?retry=${importAttempts}` : './hints.js';
      try {
        const { HINTS } = await import(path);
        const lookup = readDistances(HINTS[level.id]);
        if (lookup(stateKey(level, level.start)) !== level.minimum) throw new Error('Invalid parcel start distance');
        distances.set(level.id, lookup);
      } catch (error) {
        importAttempts++;
        throw error;
      }
    }
    return distances.get(level.id);
  }

  async function start(level) {
    const attempt = ++request;
    loadingFailed(false);
    if (locked(level)) {
      offer();
      return;
    }
    let lookup;
    try {
      lookup = await lookupFor(level);
    } catch {
      if (attempt === request && on(menuScreen) && overlay.hidden) loadingFailed(true);
      return;
    }
    if (attempt !== request || !on(menuScreen) || !overlay.hidden) return;
    if (locked(level)) {
      offer();
      return;
    }
    begin(level, lookup);
  }

  function prepareRandom() {
    const job = generate(meta.id, 'randomPuzzle', [newSeed(), lastLayout]).catch(() => {
      if (nextRandom === job) nextRandom = null;
      return null;
    });
    nextRandom = job;
    return job;
  }

  async function startRandom() {
    if (locked(randomTier)) {
      offer();
      return;
    }
    const attempt = ++request;
    loadingFailed(false);
    showCard('random', {
      title: t('random.title'), text: t('random.busy'), buttons: [[t('common.cancel'), 'big secondary', closeCard]],
    }, menu.querySelector('[data-random]'));
    const puzzle = await (nextRandom || prepareRandom());
    if (attempt !== request || !on(menuScreen) || card?.kind !== 'random') return;
    closeCard();
    if (locked(randomTier)) {
      offer();
      return;
    }
    if (!puzzle) {
      loadingFailed(true);
      return;
    }
    lastLayout = puzzle.layout;
    begin(puzzle.level, (key) => puzzle.distances.get(key));
    prepareRandom();
  }

  function begin(level, lookup) {
    game = { level, lookup, state: level.start, history: [], hint: null, back: 0, done: false };
    resume();
  }

  function resume() {
    request++;
    if (!game || game.done) return;
    if (locked(game.level)) {
      offer();
      return;
    }
    settle();
    const { level } = game;
    board.style.setProperty('--pp-w', level.width);
    board.style.setProperty('--pp-h', level.height);
    shell.show('pakjes');
    render();
    if (!seenHow().how) showHow(true, board);
    else focus(board);
  }

  function showCard(kind, options, returnTo) {
    cancelInput();
    const screen = on(playScreen) ? playScreen : menuScreen;
    screen.inert = true;
    card = { kind, screen, returnTo };
    overlay.dataset.pakjesCard = kind;
    if (kind === 'overview') {
      $('#ov-steps').tabIndex = 0;
      $('#ov-steps').setAttribute('role', 'list');
    }
    shell.showOverlay(options);
  }

  function clearCard() {
    if (!card) return;
    card.screen.inert = false;
    if (card.kind === 'overview') {
      $('#ov-steps').removeAttribute('tabindex');
      $('#ov-steps').removeAttribute('role');
    }
    card = null;
    delete overlay.dataset.pakjesCard;
  }

  function closeCard() {
    const returnTo = card?.returnTo;
    clearCard();
    shell.hideOverlay();
    focus(returnTo);
  }

  function showHow(inLevel, returnTo) {
    showCard(inLevel ? 'intro' : 'how', {
      art: howSvg(), title: t('pakjes.howTitle'), text: t('pakjes.how'), note: t('pakjes.controls'),
      buttons: [[t('common.ok'), 'big primary', () => {
        if (inLevel) store.saveGameOption(meta.id, 'howSeen', { ...seenHow(), how: true });
        closeCard();
      }]],
    }, returnTo);
  }

  function leave() {
    const level = game?.level;
    if (game?.done) game = null;
    shell.show('pakjes-menu');
    const choice = level?.random ? '[data-random]' : `[data-level="${level?.id}"]`;
    focus($('#pakjes-continue') || menu.querySelector(choice) || $('#pakjes-how'));
  }

  function back() {
    if (card?.kind === 'overview' || card?.kind === 'restart') closeCard();
    else leave();
  }

  function backMenu() {
    if (!overlay.hidden) closeCard();
    else shell.show('home');
  }

  function finish() {
    const level = game.level;
    game.done = true;
    if (level.random) store.recordRandomSolved(meta.id, level.tier);
    else store.recordStars(meta.id, level.id, 3);
    render();
    showWin(level);
  }

  function showWin(level) {
    if (level.random) {
      const buttons = [
        [t('random.new'), 'big primary', () => { leave(); startRandom(); }],
        [t('pakjes.levels'), 'big secondary', leave],
      ];
      showCard('win', { title: t('pakjes.win'), art: winSvg(), buttons });
      return;
    }
    const next = LEVELS[LEVELS.indexOf(level) + 1];
    const more = next && locked(next);
    const again = (entry) => {
      leave();
      start(entry);
    };
    const buttons = [];
    if (next && !(more && isFreeOnly())) buttons.push([
      t(more ? 'pakjes.more' : 'pakjes.next'), 'big primary',
      more ? () => { leave(); offer(); } : () => again(next),
    ]);
    buttons.push([t('pakjes.again'), buttons.length ? 'big secondary' : 'big primary', () => again(level)]);
    buttons.push([t('pakjes.levels'), 'big secondary', leave]);
    showCard('win', { title: t('pakjes.win'), art: winSvg(), buttons });
  }

  function settle() {
    game.back = stepsBack(game.level, game.state, game.history, game.lookup);
  }

  function move(dir) {
    if (!playing()) return;
    const before = game.state;
    const moved = step(game.level, before, dir);
    if (!moved) return;
    game.state = { ...moved.state, facing: dir };
    if (!moved.pushed) {
      render();
      slideStep(art, game.level, before, game.state, false);
      return;
    }
    const { level } = game;
    game.history.push(before);
    game.hint = null;
    if (isSolved(level, game.state)) {
      finish();
      return;
    }
    settle();
    render(delivered(level, game.state) > delivered(level, before) ? 'delivered' : 'pushed');
    slideStep(art, level, before, game.state, true);
  }

  function undo() {
    if (!playing() || !game.history.length) return;
    const stuck = game.back > 0;
    game.state = game.history.pop();
    game.hint = null;
    settle();
    render(stuck && !game.back ? 'recovered' : '');
  }

  function restart() {
    if (!playing()) return;
    const button = $('#pp-restart');
    function reset() {
      game.state = game.level.start;
      game.history = [];
      game.hint = null;
      game.back = 0;
      render();
    }
    if (!game.history.length) {
      reset();
      return;
    }
    showCard('restart', {
      title: t('pakjes.restartAsk'), text: t('pakjes.restartBody'),
      buttons: [[t('common.cancel'), 'big secondary', closeCard], [t('pakjes.restart'), 'big primary', () => {
        reset();
        closeCard();
      }]],
    }, button);
  }

  function hint() {
    if (!playing()) return;
    if (!game.back) game.hint = chooseHint(game.level, game.state, game.lookup);
    render();
  }

  function postmanWhere(level, state) {
    return t('pakjes.position', { row: Math.floor(state.cart / level.width) + 1, col: state.cart % level.width + 1 });
  }

  function overview() {
    if (!playing()) return;
    const { level, state } = game;
    const steps = Array.from({ length: level.height }, (_, row) => {
      function cols(indices, label = String) {
        return indices.filter((i) => Math.floor(i / level.width) === row)
          .map((i) => label(i % level.width + 1, i)).join(', ') || t('pakjes.none');
      }
      return t('pakjes.row', {
        row: row + 1, walls: cols(level.walls), parcels: cols(state.parcels),
        goals: cols(level.goals, (col, i) => t('pakjes.spot', { col, state: t(state.parcels.includes(i) ? 'pakjes.filled' : 'pakjes.empty') })),
      });
    });
    showCard('overview', {
      title: t('pakjes.overview'), text: postmanWhere(level, state), steps,
      buttons: [[t('common.ok'), 'big primary', closeCard]],
    }, $('#pp-overview'));
  }

  function render(feedback = '') {
    const { level, state, hint, back, done } = game;
    const count = t('pakjes.count', { n: delivered(level, state), total: level.goals.length });
    const path = hint ? walkPath(level, reach(level, state), hint.stand) : [];
    const neighbors = DIRECTIONS.map((_, dir) => t('pakjes.neighbor', { dir: direction(dir), kind: t(`pakjes.${neighborKind(level, state, dir)}`) }));
    setText($('#pp-level'), levelTitle(level));
    setText($('#pp-description'), t('pakjes.describe', { position: postmanWhere(level, state), count, neighbors: neighbors.join(' ') }));
    art.innerHTML = boardSvg(level, state, hint, path);
    const undoButton = $('#pp-undo');
    undoButton.setAttribute('aria-disabled', String(!game.history.length || done));
    undoButton.classList.toggle('pp-recover', back > 0);
    const message = done ? t('pakjes.win') : back ? t(back === 1 ? 'pakjes.stuckOne' : 'pakjes.stuckMany', { n: back }) :
      hint ? path.length ? t('pakjes.walk', { dir: direction(path[0].dir) }) : t('pakjes.push', { dir: direction(hint.dir) }) :
      feedback ? t(`pakjes.${feedback}`) : '';
    setText($('#pp-count'), count);
    setText($('#pp-message'), message);
  }

  function cancelInput() {
    const id = swipe?.id;
    swipe = null;
    arrowTap = null;
    art.getAnimations?.({ subtree: true }).forEach((animation) => animation.cancel());
    if (id !== undefined && board.hasPointerCapture(id)) board.releasePointerCapture(id);
  }

  board.addEventListener('pointerdown', (event) => {
    if (!playing() || swipe || !event.isPrimary || event.button !== 0) return;
    swipe = { id: event.pointerId, x: event.clientX, y: event.clientY };
    board.setPointerCapture(event.pointerId);
    event.preventDefault();
    focus(board);
  });
  board.addEventListener('pointerup', (event) => {
    if (swipe?.id !== event.pointerId) return;
    const dx = event.clientX - swipe.x;
    const dy = event.clientY - swipe.y;
    swipe = null;
    const horizontal = Math.abs(dx) >= Math.abs(dy);
    if (Math.abs(horizontal ? dx : dy) >= MIN_SWIPE) move(horizontal ? dx > 0 ? 1 : 3 : dy > 0 ? 2 : 0);
  });
  for (const type of ['pointercancel', 'lostpointercapture']) {
    board.addEventListener(type, (event) => { if (swipe?.id === event.pointerId) cancelInput(); });
  }

  const pad = $('#pp-directions');
  DIRECTIONS.forEach((dir, i) => {
    const button = pad.querySelector(`[data-dir="${dir}"]`);
    button.innerHTML = arrowSvg(i);
    button.addEventListener('pointerdown', (event) => {
      if (playing() && event.isPrimary && event.button === 0) arrowTap = { button, id: event.pointerId };
    });
    button.addEventListener('pointerup', (event) => {
      if (arrowTap?.id !== event.pointerId || arrowTap.button !== button) return;
      arrowTap = null;
      if (!button.contains(document.elementFromPoint(event.clientX, event.clientY))) return;
      focus(button);
      move(i);
    });
    button.addEventListener('click', (event) => { if (event.detail === 0) move(i); });
  });
  document.addEventListener('pointerup', () => { arrowTap = null; });
  document.addEventListener('pointercancel', () => { arrowTap = null; });
  playScreen.addEventListener('keydown', (event) => {
    const dir = arrowKeys.indexOf(event.key);
    if (dir < 0 || !playing() || (event.target !== board && !pad.contains(event.target))) return;
    event.preventDefault();
    if (!event.repeat) move(dir);
  });
  document.addEventListener('keydown', (event) => {
    if (event.repeat && (event.key === 'Enter' || event.key === ' ') &&
        (playScreen.contains(event.target) || (card && overlay.contains(event.target)))) {
      event.preventDefault();
      return;
    }
    if (event.key !== 'Escape' || !card || overlay.hidden) return;
    event.preventDefault();
    if (on(playScreen)) back();
    else if (on(menuScreen)) backMenu();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) cancelInput();
  });
  $('#pakjes-menu-back').addEventListener('click', () => { tap(); backMenu(); });
  $('#pakjes-back').addEventListener('click', () => { tap(); back(); });
  for (const [id, action] of [['undo', undo], ['restart', restart], ['hint', hint], ['overview', overview]]) {
    $(`#pp-${id}`).addEventListener('click', () => {
      if (!playing() || (id === 'undo' && !game.history.length)) return;
      tap();
      action();
    });
  }
  shell.onShow((name) => {
    clearCard();
    cancelInput();
    if (name !== 'pakjes') {
      request++;
      if (game) game.hint = null;
    }
    if (name === 'pakjes-menu') renderMenu();
  });
  shell.unlock.onChange(() => {
    if (on(menuScreen)) {
      if (card?.kind === 'random' && locked(randomTier)) closeCard();
      renderMenu();
    } else if (game && !game.done && on(playScreen) && locked(game.level)) leave();
  });
  shell.onLangChange(() => {
    if (on(menuScreen)) renderMenu();
    else if (game && on(playScreen)) render();
  });
  return { init: () => true, open: () => shell.show('pakjes-menu'), back, backMenu };
}
