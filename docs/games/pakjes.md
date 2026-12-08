# Pakjes schuiven / Parcel Push

Push each parcel onto a delivery spot in a small warehouse. The cart can push one parcel at a time, never pull. A delivered parcel can move again; some puzzles need that. There is no timer, and every finished puzzle earns the same three stars.

## Play

Swipe on the board or use the four direction buttons. The keyboard's arrow keys also work while the board or a direction button has focus. Every input takes at most one step. Board overview describes the cart, walls, parcels and empty or filled delivery spots row by row.

Hint marks a parcel, where to stand and which way to push; it never moves the cart. If a legal push leaves no way to finish, the game tells you exactly how many pushes to undo. Undo push goes back one push, restoring the cart to where it stood just before that push. Restart opens the same board at the beginning.

Easy has six boards in the free part; Tricky and Tough add six apiece in the full version. A full web build opens all three difficulties. Keep playing resumes an unfinished board during the same session, even after returning home. Only finished levels and acceptance of the first-play explanation are saved and transferable.

## Levels and verification

The fixed [boards and minimum pushes](../design/pakjes-schuiven-spec.md#4-de-18-vaste-puzzels) live in `web/games/pakjes/levels.js`. After editing them, regenerate the exact help table with `node tools/gen-pakjes.mjs` and stamp the offline cache with `npm run stamp`. The tool explores every reachable push state and works backwards from the wins. In the browser a local, lazily loaded table provides exact push distances and distinguishes a deadlock from a board that still has a solution. Walking has no effect on that distance.

`node --test tests/pakjes.solvable.test.js` proves the minimum for every board and plays it through the real rules. `uv run --with playwright python tests/smoke.py pakjes` exercises touch, the keyboard, hints, recovery, accessibility and offline play.
