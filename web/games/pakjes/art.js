const svg = (view, body, cls = '') => `<svg class="${cls}" viewBox="${view}" aria-hidden="true">${body}</svg>`;
const at = (x, y, body, cls = '') => `<g class="${cls}" transform="translate(${x} ${y})">${body}</g>`;
const check = 'M0 4l4 4 7-8';
const arrow = 'M12 19V5m-6 6 6-6 6 6';
const direction = (dir) => `<path d="${arrow}" transform="rotate(${90 * dir} 12 12)" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>`;
export const arrowSvg = (dir) => svg('0 0 24 24', direction(dir));

const wall = `<rect x="1" y="1" width="38" height="38" rx="4" fill="#435467"/><rect x="2" y="2" width="36" height="30" rx="4" fill="#708398"/><path d="M8 8h24m-24 7h24m-15-7v7m9 0v7" fill="none" stroke="#9fabb8" stroke-width="1.5" stroke-linecap="round"/>`;
const goal = `<rect x="3" y="3" width="34" height="34" rx="6" fill="#fffdf5" stroke="var(--bz-puzzles-ink)" stroke-width="2" stroke-dasharray="4 2"/><path d="M20 13l7 7-7 7-7-7Z" fill="none" stroke="var(--bz-puzzles-ink)" stroke-width="1.8"/>`;
const parcel = '<rect x="7" y="8" width="26" height="26" rx="4" fill="#a66332"/><rect x="7" y="6" width="26" height="24" rx="4" fill="#eeb778" stroke="#824d29" stroke-width="1.6"/><path d="M17 7h6v22h-6Z" fill="#ffdfaa"/><path d="M10 24h6m-6 2.5h4" stroke="#824d29" stroke-width="1.2" stroke-linecap="round"/>';
const filled = `<circle cx="30" cy="30" r="8" fill="var(--bz-puzzles-ink)" stroke="#fffdf5" stroke-width="1.5"/><path d="${check}" transform="translate(25 26) scale(.9)" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>`;
const postSide = `<path d="M12 30v3.2m5.5-3v3" stroke="#3a2c63" stroke-width="4.2" stroke-linecap="round"/>
  <path d="M11 18c-4 3-4.4 10 .2 12.8 3.5 2 8.9 1.3 11.3-1.9 1.9-2.7.8-7-2.9-10.2Z" fill="#8272c9" stroke="#403173" stroke-width="1.5"/>
  <path d="M10 22.5h8v6.2h-6.2Z" fill="#cfc3f1"/>
  <path d="M19.5 23.8c3.4 3 6.3 2.1 10.2-.5" fill="none" stroke="#403173" stroke-width="5.1" stroke-linecap="round"/>
  <path d="M19.5 23.8c3.4 3 6.3 2.1 10.2-.5" fill="none" stroke="#a090de" stroke-width="3" stroke-linecap="round"/>
  <rect x="28.3" y="20.5" width="6.5" height="5" rx="2.4" transform="rotate(-20 31 23)" fill="#af7252" stroke="#5d3b3e" stroke-width="1.1"/>
  <path d="M15 12c.5-4 5.2-6 10-4.8 4 1 6.2 4.8 6 8.8l1.5 1.3c.4.5-.3 1.9-2.1 2.2-1.3 3.3-5.8 4.7-9.5 3.4-3-.9-5.2-2.8-6-5.8-1.9.4-3.2-1.2-2.7-2.7.3-1 1.5-1.9 2.8-1.4Z" fill="#b77956" stroke="#603d48" stroke-width="1.4"/>
  <path d="M13.5 12.8C12 8.8 13.9 5 18.5 4c4.1-1.2 8.6.1 10.5 4.4 2.2.2 4.4.9 4.4 2 0 1.4-4.9 2.2-8.5 1.4-3 .1-5 1.8-7.8 2.4Z" fill="#6951a9" stroke="#3e2e68" stroke-width="1.3"/>
  <path d="M17 8.2c1.8-2 5.8-2.5 8-.4" fill="none" stroke="#cabbef" stroke-width="1.5" stroke-linecap="round"/>
  <rect x="19.2" y="9" width="5" height="3.5" rx=".7" fill="#efe5cc" transform="rotate(-12 21.5 11)"/>
  <circle cx="27" cy="15.3" r="1.45" fill="#332139"/>`;
const postFront = `<path d="M15.5 29v4m9-4v4" stroke="#3a2c63" stroke-width="4.2" stroke-linecap="round"/>
  <path d="M12 21q8-5 16 0l1 7q0 4-9 4t-9-4Z" fill="#8272c9" stroke="#403173" stroke-width="1.5"/>
  <path d="M17 24h6v5h-6Z" fill="#cfc3f1"/>
  <path d="M10.5 22q-2.5 2.5-2 6.5m21-6.5q2.5 2.5 2 6.5" fill="none" stroke="#403173" stroke-width="5" stroke-linecap="round"/>
  <path d="M10.5 22q-2.5 2.5-2 6.5m21-6.5q2.5 2.5 2 6.5" fill="none" stroke="#a090de" stroke-width="2.8" stroke-linecap="round"/>
  <path d="M8.5 29v1.5m23-1.5v1.5" stroke="#af7252" stroke-width="4.2" stroke-linecap="round"/>
  <path d="M12 12a8 8 0 0 1 16 0v5a8 8 0 0 1-16 0Z" fill="#b77956" stroke="#603d48" stroke-width="1.4"/>
  <circle cx="16.9" cy="16.3" r="1.35" fill="#332139"/><circle cx="23.1" cy="16.3" r="1.35" fill="#332139"/>
  <path d="M18.5 20q1.5 1.3 3 0" fill="none" stroke="#603d48" stroke-width="1.25" stroke-linecap="round"/>
  <path d="M11.5 12.5c-1-5.1 2.3-9 8.5-9s9.5 3.9 8.5 9c-2.7 2.3-14.3 2.3-17 0Z" fill="#6951a9" stroke="#3e2e68" stroke-width="1.3"/>
  <path d="M14 12q6 1.7 12 0" stroke="#cabbef" stroke-width="1.2" fill="none" stroke-linecap="round"/>
  <rect x="17.5" y="7" width="5" height="3.5" rx=".7" fill="#efe5cc"/>`;
const postBack = `<path d="M15.5 28.5v4m9-4v4" stroke="#3a2c63" stroke-width="4.2" stroke-linecap="round"/>
  <path d="M12 18q-4 1-4-4m20 4q4 1 4-4" fill="none" stroke="#af7252" stroke-width="4.6" stroke-linecap="round"/>
  <path d="M12 19q8-5 16 0l1 8q0 4-9 4t-9-4Z" fill="#8272c9" stroke="#403173" stroke-width="1.5"/>
  <path d="M13.5 25q6.5 1.8 13 0" fill="none" stroke="#cfc3f1" stroke-width="1.2" stroke-linecap="round"/>
  <path d="M12 12a8 8 0 0 1 16 0v5a8 8 0 0 1-16 0Z" fill="#b77956" stroke="#603d48" stroke-width="1.4"/>
  <path d="M14 16a6.5 6.5 0 0 0 12 0Z" fill="#4e3348"/>
  <path d="M11.5 13.5c-1-5.3 2.2-9.2 8.5-9.2s9.5 3.9 8.5 9.2c-2.7 2.3-14.3 2.3-17 0Z" fill="#6951a9" stroke="#3e2e68" stroke-width="1.3"/>
  <path d="M18 14a2 2 0 1 1 4 0" fill="none" stroke="#afa0e1" stroke-width="1.4"/>`;
const postViews = [postBack, postSide, postFront, `<g transform="translate(40 0) scale(-1 1)">${postSide}</g>`];
const postman = (dir = 1) => `<ellipse cx="20" cy="33" rx="14" ry="3.5" fill="#47345c" opacity=".15"/>${postViews[dir]}`;
const CELL = 40;
const xyOf = (board, i) => [i % board.width * CELL, Math.floor(i / board.width) * CELL];

export function boardSvg(board, state, hint, path) {
  const xy = (i) => xyOf(board, i);
  const cells = Array.from({ length: board.size }, (_, i) => {
    const floor = `<rect class="pp-cell" width="40" height="40" fill="${i % 2 === Math.floor(i / board.width) % 2 ? '#f5ebd8' : '#f1e4ce'}" stroke="#d7c9b0" stroke-width=".6"/>`;
    return at(...xy(i), floor + (board.walls.includes(i) ? wall : board.goals.includes(i) ? goal : ''));
  }).join('');
  const parcels = state.parcels.map((i) => at(...xy(i),
    `<g class="pp-parcel" data-cell="${i}">${parcel + (board.goals.includes(i) ? filled : '')}</g>`)).join('');
  const post = at(...xy(state.cart), `<g class="pp-postman">${postman(state.facing)}</g>`);
  let markers = '';
  if (hint) {
    const points = [state.cart, ...path.map(({ to }) => to)].map((i) => xy(i).map((n) => n + 20).join(',')).join(' ');
    markers = `<polyline class="pp-hint-path" points="${points}" fill="none" stroke="#423575" stroke-width="2.8" stroke-dasharray="1 5" stroke-linecap="round"/>` +
      at(...xy(hint.stand), '<rect x="4" y="4" width="32" height="32" rx="6" fill="none" stroke="#423575" stroke-width="2.5" stroke-dasharray="5 2"/>', 'pp-hint-stand') +
      at(...xy(hint.from), `<rect x="3" y="3" width="34" height="34" rx="6" fill="none" stroke="#423575" stroke-width="2.5"/><circle cx="30" cy="10" r="8" fill="#423575"/><g transform="translate(22.5 2.5) scale(.625)" color="white">${direction(hint.dir)}</g>`, 'pp-hint-parcel');
  }
  return svg(`0 0 ${board.width * CELL} ${board.height * CELL}`, cells + parcels + post + markers, 'pp-board-art');
}

export function slideStep(art, board, before, state, pushed) {
  if (globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
  const [x0, y0] = xyOf(board, before.cart);
  const [x1, y1] = xyOf(board, state.cart);
  const frames = [{ transform: `translate(${x0 - x1}px, ${y0 - y1}px)` }, { transform: 'translate(0px, 0px)' }];
  const timing = { duration: 120, easing: 'ease-out' };
  art.querySelector('.pp-postman')?.animate?.(frames, timing);
  if (pushed) {
    const to = board.neighbors[state.cart][state.facing];
    art.querySelector(`.pp-parcel[data-cell="${to}"]`)?.animate?.(frames, timing);
  }
}

export function tileSvg() {
  return svg('0 0 100 80', `<rect x="7" y="8" width="86" height="64" rx="10" fill="#f1e4ce" stroke="#b3a68e" stroke-width="2"/>
    <path d="M23 15v50m26-50v50m24-50v50M12 41h76" stroke="#d7c9b0" stroke-width="1.5"/>
    ${at(13, 30, postman())}${at(48, 17, goal + parcel + filled)}`);
}

export function howSvg() {
  return svg('0 0 182 48', `<rect x="1" y="3" width="73" height="42" rx="8" fill="#f1e4ce"/>
    <rect x="108" y="3" width="73" height="42" rx="8" fill="#f1e4ce"/>
    ${at(0, 9, `<g transform="scale(.72)">${postman()}</g>`)}${at(25, 9, `<g transform="scale(.72)">${parcel}</g>`)}
    ${at(49, 9, `<g transform="scale(.63)">${goal}</g>`)}<g transform="translate(79 12)" color="var(--bz-puzzles-ink)">${direction(1)}</g>
    ${at(132, 9, `<g transform="scale(.72)">${postman()}</g>`)}${at(156, 9, `<g transform="scale(.72)">${goal + parcel + filled}</g>`)}`, 'pp-card-art');
}

export const winSvg = () => svg('0 0 40 40', goal + parcel + filled, 'pp-win-art');
