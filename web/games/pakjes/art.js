const svg = (view, body, cls = '') => `<svg class="${cls}" viewBox="${view}" aria-hidden="true">${body}</svg>`;
const at = (x, y, body, cls = '') => `<g class="${cls}" transform="translate(${x} ${y})">${body}</g>`;
const check = 'M0 4l4 4 7-8';
const arrow = 'M12 19V5m-6 6 6-6 6 6';
const direction = (dir) => `<path d="${arrow}" transform="rotate(${90 * dir} 12 12)" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>`;
export const arrowSvg = (dir) => svg('0 0 24 24', direction(dir));

const wall = `<rect x="1" y="1" width="38" height="38" rx="4" fill="#435467"/><rect x="2" y="2" width="36" height="30" rx="4" fill="#708398"/><path d="M8 8h24m-24 7h24m-15-7v7m9 0v7" fill="none" stroke="#9fabb8" stroke-width="1.5" stroke-linecap="round"/>`;
const goal = `<rect x="3" y="3" width="34" height="34" rx="6" fill="#fffdf5" stroke="var(--bz-puzzles-ink)" stroke-width="2" stroke-dasharray="4 2"/><path d="M20 13l7 7-7 7-7-7Z" fill="none" stroke="var(--bz-puzzles-ink)" stroke-width="1.8"/>`;
const parcel = '<rect x="7" y="8" width="26" height="26" rx="4" fill="#a66332"/><rect x="7" y="6" width="26" height="24" rx="4" fill="#eeb778" stroke="#824d29" stroke-width="1.6"/><path d="M17 7h6v22h-6Z" fill="#ffdfaa"/><path d="M10 24h6m-6 2.5h4" stroke="#824d29" stroke-width="1.2" stroke-linecap="round"/>';
const cart = '<rect x="5" y="8" width="7" height="8" rx="2" fill="#263647"/><rect x="28" y="8" width="7" height="8" rx="2" fill="#263647"/><rect x="5" y="25" width="7" height="8" rx="2" fill="#263647"/><rect x="28" y="25" width="7" height="8" rx="2" fill="#263647"/><rect x="8" y="6" width="24" height="29" rx="6" fill="var(--bz-puzzles-ink)"/><rect x="11" y="9" width="18" height="19" rx="3" fill="#b9ded8"/><path d="M10 29h20M16 5h8" stroke="#263647" stroke-width="3" stroke-linecap="round"/>';
const filled = `<circle cx="30" cy="30" r="8" fill="var(--bz-puzzles-ink)" stroke="#fffdf5" stroke-width="1.5"/><path d="${check}" transform="translate(25 26) scale(.9)" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>`;

export function boardSvg(board, state, hint, path) {
  const xy = (i) => [i % board.width * 40, Math.floor(i / board.width) * 40];
  const cells = Array.from({ length: board.size }, (_, i) => {
    const isWall = board.walls.includes(i);
    const isGoal = board.goals.includes(i);
    const hasParcel = state.parcels.includes(i);
    const floor = `<rect class="pp-cell" width="40" height="40" fill="${i % 2 === Math.floor(i / board.width) % 2 ? '#f5ebd8' : '#f1e4ce'}" stroke="#d7c9b0" stroke-width=".6"/>`;
    return at(...xy(i), floor + (isWall ? wall : (isGoal ? goal : '') + (hasParcel ? parcel : '') + (isGoal && hasParcel ? filled : '')));
  }).join('');
  let markers = '';
  if (hint) {
    const points = [state.cart, ...path.map(({ to }) => to)].map((i) => xy(i).map((n) => n + 20).join(',')).join(' ');
    markers = `<polyline class="pp-hint-path" points="${points}" fill="none" stroke="#423575" stroke-width="2.8" stroke-dasharray="1 5" stroke-linecap="round"/>` +
      at(...xy(hint.stand), '<rect x="4" y="4" width="32" height="32" rx="6" fill="none" stroke="#423575" stroke-width="2.5" stroke-dasharray="5 2"/>', 'pp-hint-stand') +
      at(...xy(hint.from), `<rect x="3" y="3" width="34" height="34" rx="6" fill="none" stroke="#423575" stroke-width="2.5"/><circle cx="30" cy="10" r="8" fill="#423575"/><g transform="translate(22.5 2.5) scale(.625)" color="white">${direction(hint.dir)}</g>`, 'pp-hint-parcel');
  }
  return svg(`0 0 ${board.width * 40} ${board.height * 40}`, cells + at(...xy(state.cart), cart, 'pp-cart') + markers, 'pp-board-art');
}

export function tileSvg() {
  return svg('0 0 100 80', `<rect x="7" y="10" width="86" height="60" rx="12" fill="#f1e4ce" stroke="#b3a68e" stroke-width="2"/>
    <path d="M23 15v50m26-50v50m24-50v50M12 41h76" stroke="#d7c9b0" stroke-width="1.5"/>
    ${at(13, 30, cart)}${at(48, 17, goal + parcel + filled)}`);
}

export function howSvg() {
  return svg('0 0 182 48', `<rect x="1" y="3" width="73" height="42" rx="8" fill="#f1e4ce"/>
    <rect x="108" y="3" width="73" height="42" rx="8" fill="#f1e4ce"/>
    ${at(0, 9, `<g transform="scale(.72)">${cart}</g>`)}${at(25, 9, `<g transform="scale(.72)">${parcel}</g>`)}
    ${at(49, 9, `<g transform="scale(.63)">${goal}</g>`)}<g transform="translate(79 12)" color="var(--bz-puzzles-ink)">${direction(1)}</g>
    ${at(132, 9, `<g transform="scale(.72)">${cart}</g>`)}${at(156, 9, `<g transform="scale(.63)">${goal + parcel + filled}</g>`)}`, 'pp-card-art');
}

export const winSvg = () => svg('0 0 40 40', goal + parcel + filled, 'pp-win-art');
