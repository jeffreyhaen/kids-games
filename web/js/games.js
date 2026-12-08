// The games in the app, in the order of the tiles on the home screen. A game that is not ready
// yet shows as a "coming soon" tile. Adding a game: web/games/<id>/ with meta.js (id, titleKey,
// group, free tier), strings.js and a controller, then an entry here; the shell builds its tile
// in the section of its `group` (main.js) and draws its art.
import { meta as bubbels } from '../games/bubbels/meta.js';
import { meta as dogudoku } from '../games/dogudoku/meta.js';
import { meta as picturedoku } from '../games/picturedoku/meta.js';
import { meta as memory } from '../games/memory/meta.js';
import { meta as legpuzzel } from '../games/legpuzzel/meta.js';
import { meta as verstop } from '../games/verstop/meta.js';
import { meta as treintje } from '../games/treintje/meta.js';
import { meta as vier } from '../games/vier/meta.js';
import { meta as dammen } from '../games/dammen/meta.js';
import { meta as baghchal } from '../games/baghchal/meta.js';
import { meta as schaak } from '../games/schaak/meta.js';
import { meta as ganzen } from '../games/ganzen/meta.js';
import { meta as pachisi } from '../games/pachisi/meta.js';
import { meta as kwartet } from '../games/kwartet/meta.js';
import { meta as slang } from '../games/slang/meta.js';
import { meta as kleuren } from '../games/kleuren/meta.js';
import { meta as tekenen } from '../games/tekenen/meta.js';
import { meta as klok } from '../games/klok/meta.js';
import { meta as letters } from '../games/letters/meta.js';
import { meta as kangoeroe } from '../games/kangoeroe/meta.js';
import { meta as keuken } from '../games/keuken/meta.js';
import { meta as winkel } from '../games/winkel/meta.js';
import { meta as kermis } from '../games/kermis/meta.js';
import { meta as doolhof } from '../games/doolhof/meta.js';
import { meta as kaart } from '../games/kaart/meta.js';
import { meta as kralen } from '../games/kralen/meta.js';
import { meta as sps } from '../games/sps/meta.js';
import { meta as mollen } from '../games/mollen/meta.js';
import { meta as blokken } from '../games/blokken/meta.js';
import { meta as piano } from '../games/piano/meta.js';
import { meta as drums } from '../games/drums/meta.js';
import { meta as papegaai } from '../games/papegaai/meta.js';
import { meta as disco } from '../games/disco/meta.js';
import { meta as dj } from '../games/dj/meta.js';
import { meta as afval } from '../games/afval/meta.js';
import { meta as schenken } from '../games/schenken/meta.js';
import { meta as pakjes } from '../games/pakjes/meta.js';
import { meta as beweeg } from '../games/beweeg/meta.js';

// The sections of the home screen, in order: by audience (Bazibo 2.0, v2-proposal.md, phase 2):
// Leren first for the teachers, then Puzzels, Bordspellen, Creatief, Actie. A game picks one with
// `group` in its meta.js; within a section the tiles follow the order of GAMES. Each group has its
// colour in style.css (--bz-<id>-acc, -tint, -ink).
export const GROUPS = [
  { id: 'learning', titleKey: 'home.group.learning' },
  { id: 'puzzles', titleKey: 'home.group.puzzles' },
  { id: 'board', titleKey: 'home.group.board' },
  { id: 'creative', titleKey: 'home.group.creative' },
  { id: 'action', titleKey: 'home.group.action' },
];
// Where a game with an unknown `group` lands (with an error in the console), so it never disappears.
export const OTHER_GROUP = Object.freeze({ id: 'other', titleKey: 'home.group.other' });

export const GAMES = [
  { ...bubbels, status: 'ready' },
  { ...dogudoku, status: 'ready' },
  { ...picturedoku, status: 'ready' },
  { ...memory, status: 'ready' },
  { ...legpuzzel, status: 'ready' },
  { ...verstop, status: 'ready' },
  { ...treintje, status: 'ready' },
  { ...mollen, status: 'ready' },
  { ...schenken, status: 'ready' },
  { ...pakjes, status: 'ready' },
  { ...vier, status: 'ready' },
  { ...dammen, status: 'ready' },
  { ...baghchal, status: 'ready' },
  { ...schaak, status: 'ready' },
  { ...ganzen, status: 'ready' },
  { ...pachisi, status: 'ready' },
  { ...kwartet, status: 'ready' },
  { ...sps, status: 'ready' },
  { ...slang, status: 'ready' },
  { ...blokken, status: 'ready' },
  { ...beweeg, status: 'ready' },
  { ...kleuren, status: 'ready' },
  { ...tekenen, status: 'ready' },
  { ...piano, status: 'ready' },
  { ...drums, status: 'ready' },
  { ...papegaai, status: 'ready' },
  { ...disco, status: 'ready' },
  { ...dj, status: 'ready' },
  { ...klok, status: 'ready' },
  { ...letters, status: 'ready' },
  { ...doolhof, status: 'ready' },
  { ...kangoeroe, status: 'ready' },
  { ...keuken, status: 'ready' },
  { ...afval, status: 'ready' },
  { ...winkel, status: 'ready' },
  { ...kermis, status: 'ready' },
  { ...kaart, status: 'ready' },
  { ...kralen, status: 'ready' },
];
