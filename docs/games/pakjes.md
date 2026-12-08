# Pakjes schuiven / Parcel Push

Help the postal worker push each parcel onto a delivery spot in a small warehouse. They can push one parcel at a time, never pull. A delivered parcel can move again; some puzzles need that. There is no timer, and every finished fixed level earns the same three stars.

## Play

Swipe on the board or use the four direction buttons. The keyboard's arrow keys also work while the board or a direction button has focus. Every input takes at most one step. The postal worker faces the way they walk or push. With reduced motion they still turn, but move straight to the next square without sliding. Board overview describes their position, the walls, parcels and empty or filled delivery spots row by row.

Hint marks a parcel, where to stand and which way to push; it never moves the postal worker. If a legal push leaves no way to finish, the game tells you exactly how many pushes to undo. Undo push goes back one push, restoring the position just before that push. Restart opens the same board at the beginning.

Easy has six boards in the free part; Tricky and Tough add six apiece in the full version. Only Tough also offers **Random**: a new warehouse with the same exact hints and undo help, even offline. After a win, **Another one** opens a different warehouse. Keep playing resumes an unfinished board during the same session, even after returning home. Fixed-level stars, the random completion count and acceptance of the first-play explanation are saved and transferable.

## Levels and verification

The fixed [boards and minimum pushes](../design/pakjes-schuiven-spec.md#4-de-18-vaste-puzzels) live in `web/games/pakjes/levels.js`. After editing them, regenerate the exact help table with `node tools/gen-pakjes.mjs` and stamp the offline cache with `npm run stamp`. The tool explores every reachable push state and works backwards from the wins. In the browser a local, lazily loaded table provides exact push distances and distinguishes a deadlock from a board that still has a solution. Walking has no effect on that distance.

For Random, `web/games/pakjes/generate.js` grows a connected floor and searches backwards from every region the postal worker can reach in the solved position. A warehouse is used only if that search finishes and finds a start with three or four parcels and an exact minimum of 18–29 pushes. An incomplete search is discarded, never used to judge a move. The worker prepares the next warehouse while you play.

`node --test tests/pakjes.solvable.test.js` proves the minimum and plays through every fixed level and 200 generated boards. It also checks the generated help against exhaustive forward play, including deadlocks. `uv run --with playwright python tests/smoke.py pakjes` exercises touch, the keyboard, hints, recovery, accessibility and offline play.
