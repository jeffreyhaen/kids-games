export const meta = Object.freeze({
  id: 'pakjes',
  titleKey: 'games.pakjes',
  group: 'puzzles',
  freeTiers: Object.freeze(['t1']),
  randomTier: 't3',
  isLocked({ tier }, owned) {
    return !owned && !this.freeTiers.includes(tier);
  },
});
