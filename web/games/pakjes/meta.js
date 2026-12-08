export const meta = Object.freeze({
  id: 'pakjes',
  titleKey: 'games.pakjes',
  group: 'puzzles',
  freeTiers: Object.freeze(['t1']),
  isLocked({ tier }, owned) {
    return !owned && !this.freeTiers.includes(tier);
  },
});
