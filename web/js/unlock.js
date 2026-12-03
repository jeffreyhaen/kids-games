// The full version, kept apart from the games on purpose.
//
// One non-consumable in-app product (PRODUCT_ID), bought once through Google Play or the App
// Store, opens every game. Each game declares its own free tier in its meta.js (Bubbels: levels
// 1-10). The store talks through a billing adapter (billing-native.js in the Android/iOS app). On
// the website the adapter is the signed code bought through a Stripe Payment Link (unlock-code.js,
// `kind: 'code'`, Mark 27 Nov 2026). The Android app also takes a code a parent already has
// (withCodeEntry, Mark 3 Dec 2026), checked offline, never with a price or a way to buy it. Nothing is ever faked: "owned" only
// comes from the store's answer or from a code whose signature checks out.
//
// Ownership only becomes true when the store reports the product as owned. The last answer is
// cached so a child can keep playing offline; a store answer that says "not owned" (refund,
// restore that finds nothing) clears the cache again.

export const PRODUCT_ID = 'unlock_all';

/** Is item `n` (1-based: a level, a puzzle) locked, for a game whose first `free` items are free? */
export function isLocked(n, free, owned = false) {
  return n > free && !owned;
}

/** Has every free level been won at least once? `stars` maps level id -> best stars. */
export function allFreeDone(levels, stars, free) {
  const inTier = levels.filter((l) => l.id <= free);
  return inTier.length > 0 && inTier.every((l) => (stars[l.id] || 0) > 0);
}

/** No store and no code (an app without its store plugin): nothing to buy. */
export const noBilling = {
  available: false,
  kind: 'none',
  async start() {
    return { ok: false, reason: 'not-available' };
  },
  async buy() {
    return { ok: false, reason: 'not-available' };
  },
  async restore() {
    return { ok: false, reason: 'not-available' };
  },
  price() {
    return '';
  },
  onOwnedChange() {},
};

/**
 * The Android app's adapter: its Google Play purchase plus a Bazibo code a parent already has
 * (Mark, 3 Dec 2026; billing-native.js `appCodeAllowed`). Owned when either says so. `kind` stays
 * 'store' (the app's offer, never the website's payment card); `redeem` is what makes the shell
 * show "Al een code?". The store's answer never relocks a valid code, and a code that no longer
 * verifies never relocks a store purchase.
 *   store: createNativeBilling()      code: createCodeBilling() without activation (offline only)
 */
export function withCodeEntry(store, code) {
  let storeOwned = false;
  let codeOwned = false;
  const listeners = [];
  const emit = () => {
    for (const fn of listeners) fn(storeOwned || codeOwned);
  };
  store.onOwnedChange((o) => {
    storeOwned = !!o;
    emit();
  });
  code.onOwnedChange((o) => {
    codeOwned = !!o;
    emit();
  });
  const fail = () => ({ ok: false, reason: 'error' });
  return {
    available: true,
    kind: 'store',
    codeEntry: true,
    /** The kept code first (offline, a few ms; it opens at once), then the store, which may take
     *  seconds (billing-native.js gives up after START_TIMEOUT_MS). The answer carries the store's
     *  own as `store` and a refused kept code's reason as `code`, for main.js. */
    async start() {
      const c = await code.start().catch(fail);
      if (c.ok) codeOwned = !!c.owned;
      if (codeOwned) emit();
      const s = await store.start().catch(fail);
      const extra = { store: s, ...(c.ok && c.reason ? { code: c.reason } : {}) };
      if (s.ok) {
        storeOwned = !!s.owned;
        return { ok: true, owned: storeOwned || codeOwned, ...extra };
      }
      // no store (no Google Play on this profile, offline): a valid code still opens, and a kept
      // code that was just refused (revoked, tampered) closes, even with a cached "owned"; without
      // either, the cached answer stays (createUnlock keeps it on a failed start)
      if (codeOwned) return { ok: true, owned: true, ...extra };
      if (c.ok && c.reason) return { ok: true, owned: false, ...extra };
      return { ...s, ...extra };
    },
    async buy() {
      const r = await store.buy().catch(fail);
      if (r.ok && r.owned) storeOwned = true;
      return r;
    },
    async restore() {
      const r = await store.restore().catch(fail);
      if (!r.ok) return r;
      storeOwned = !!r.owned;
      return { ...r, owned: storeOwned || codeOwned };
    },
    async redeem(input) {
      const r = await code.redeem(input).catch(fail);
      if (r.ok && r.owned) codeOwned = true;
      return r;
    },
    price: () => store.price(),
    onOwnedChange(fn) {
      listeners.push(fn);
    },
  };
}

/**
 * Purchase state around a billing adapter.
 * adapter: { available, kind, start(), buy(), restore(), price(), onOwnedChange(fn), redeem?(code) }
 *   start/restore resolve { ok, owned?, reason? }; buy resolves { ok, owned?, pending?, reason? };
 *   redeem (the website's code) resolves { ok, owned?, reason? }.
 *   kind: 'store' (the app), 'code' (the website), 'none'.
 * cache: { get() -> boolean, set(boolean) } (the app passes its localStorage wrapper).
 */
export function createUnlock({ billing = noBilling, cache = { get: () => false, set() {} }, alwaysOwned = false } = {}) {
  if (alwaysOwned) billing = noBilling;
  let owned = alwaysOwned || (billing.available && !!cache.get());
  const listeners = new Set();
  const set = (value) => {
    const next = !!value;
    cache.set(next);
    if (next === owned) return;
    owned = next;
    for (const fn of listeners) fn(owned);
  };
  billing.onOwnedChange((value) => set(value));

  return {
    get owned() {
      return owned;
    },
    get available() {
      return billing.available;
    },
    get kind() {
      return billing.kind || (billing.available ? 'store' : 'none');
    },
    /** The Android app takes a code a parent already has, next to its store purchase (withCodeEntry). */
    get codeEntry() {
      return billing.codeEntry === true && typeof billing.redeem === 'function';
    },
    price: () => billing.price() || '',
    onChange(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    /** Ask the store once at startup. Offline or failing: keep the cached answer. */
    async start() {
      if (!billing.available) return { ok: false, reason: 'not-available' };
      const r = await billing.start().catch(() => ({ ok: false, reason: 'error' }));
      if (r.ok && typeof r.owned === 'boolean') set(r.owned);
      return r;
    },
    async buy() {
      if (!billing.available) return { ok: false, reason: 'not-available' };
      if (owned) return { ok: true, owned: true };
      const r = await billing.buy().catch(() => ({ ok: false, reason: 'error' }));
      if (r.ok && r.owned) set(true);
      return r;
    },
    async restore() {
      if (!billing.available) return { ok: false, reason: 'not-available' };
      const r = await billing.restore().catch(() => ({ ok: false, reason: 'error' }));
      if (r.ok && typeof r.owned === 'boolean') set(r.owned);
      return r;
    },
    /** The website's code: opens everything exactly like a purchase (the same state and listeners). */
    async redeem(code) {
      if (!billing.available || typeof billing.redeem !== 'function') return { ok: false, reason: 'not-available' };
      const r = await billing.redeem(code).catch(() => ({ ok: false, reason: 'error' }));
      if (r.ok && r.owned) set(true);
      return r;
    },
  };
}
