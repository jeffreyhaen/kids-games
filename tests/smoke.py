"""Playwright smoke test: serve web/ locally, open Bubbels from the home screen, play level 1 with
5 real drag-and-release shots, solve the first Dogudoku puzzle by tapping (with one wrong puppy
first, which must light up), solve the first Picturedoku puzzle (one wrong picture first, then
square-then-picture) and check on 4×4, 6×6 and 9×9 that tapping another picture after a placement
never changes the placed square, play Vier op een rij (a two-player game to a win on the
kleuterbord, and a game against the easy computer with one take-back), play Slangetje (a counting
round and a letters round to the end with the arrow pad and a swipe, the pause card and "keep
playing"; also on a 320×568 phone and sideways), colour a Kleurplaten page (tap, undo, done, "my
pictures", kept after a reload; a mirrored mandala on small and sideways phones), draw in Tekenen (a
real stroke, undo, mirror mode and stamps locked on the web, done, "my drawings", kept after a
reload; mirror mode with 8 lines and a stamp on small and sideways phones), play Klok kijken (a "set the clock"
round by dragging, a "what time is it" round with one mistake, a daily-rhythm round, + and -, the
hint and "keep playing"; the layout at 320×568 and sideways; the digital rounds: klok_digital and
klok_digital_layouts, `tests/smoke.py klok`), play Dammen, Tijgers en geitjes and Ganzenbord (see
dammen_flow, baghchal_flow and ganzen_flow; `tests/smoke.py dammen`, `baghchal` or `ganzen` runs only those), end the free
part of every game and close the offer (offers_bubbels, offers_others; `tests/smoke.py offers`, or
`bubbels` for Bubbels alone: every way out of the offer lands on the list, never on the finished
board), play Paartjes (memory_flow; `tests/smoke.py memory`), play Kwartet (kwartet_flow; `tests/smoke.py kwartet`), play Legpuzzel (legpuzzel_flow; `tests/smoke.py legpuzzel`), play the Piano (piano_flow; `tests/smoke.py piano`), play the drums (drums_flow; `tests/smoke.py drums`), play Egeltje (doolhof_play; `tests/smoke.py doolhof`), play Verstoppertje (verstop_flow; `tests/smoke.py verstop`), lay Treintje's track (treintje_flow; `tests/smoke.py treintje`), play Kangoeroe op de getallenlijn (kangoeroe_flow; `tests/smoke.py kangoeroe`), cook in Keukentje (keuken_flow; `tests/smoke.py keuken`), play Kleurenkermis alone, together and as a race by real multi-touch (kermis_flow; `tests/smoke.py kermis`), pay in Winkeltje (winkel_flow; `tests/smoke.py winkel`), play Kaartpuzzel (kaart_flow; `tests/smoke.py kaart`), record and play back in Papegaai with Chromium's fake microphone (papegaai_flow; `tests/smoke.py papegaai`), check that nothing went to the network and nothing threw, that the
animation loops stop when they are not needed, that settings, the language switch, the parental
gate and the free-tier offer work in Dutch and English, that a returning player keeps their
progress, and save screenshots to shots/ (also a sideways phone).

Run: uv run --with playwright python tests/smoke.py
"""
import base64
import functools
import json
import time
import http.server
import math
import os
import re
import socket
import sys
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
SHOTS = ROOT / "shots"
# the headless shell installed on the dev host; elsewhere (CI) Playwright's own browser is used
CHROME = os.environ.get(
    "CHROME",
    "/home/agent/.cache/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-linux64/chrome-headless-shell",
)
if not os.path.exists(CHROME):
    CHROME = None
W, H = 400, 760
SHOOTER = (200, H - 86)
ANGLES = [90, 68, 112, 50, 32]  # the last one goes off the right wall


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


WORDS = {
    "nl": ["nul", "een", "twee", "drie", "vier", "vijf", "zes", "zeven", "acht", "negen", "tien", "elf", "twaalf"],
    "en": ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"],
}
# what the page must say, per language
TEXT = {
    "nl": {"ok": "Oké", "promise": "Geen reclame. Nooit.", "tile": "Bubbels schieten", "soon": "Komt eraan!",
           "more": "Meer levels", "wrong": "Dat klopt niet", "ask": r"Hoeveel is (\w+) keer (\w+)\?",
           "settings": "Instellingen", "puzzles": "Puzzels", "stars3": "3 van 3", "dogWin": "Super!",
           "brand": "Bazibo", "lore": "Bazibo: “bāzi” betekent spel", "vierTile": "Vier op een rij",
           "pupWins": "Puppy wint!", "again": "Nog een keer", "keep": "Verder spelen",
           "slangTile": "Slangetje", "egg": "EI", "levels": "Levels",
           "kleurTile": "Kleurplaten", "mine": "Mijn kleurplaten", "lovely": "Wat mooi!",
           "tekenTile": "Tekenen", "drawings": "Mijn tekeningen",
           "klokTile": "Klok kijken", "klokWin": "Super!", "klokAlmost": "Bijna!"},
    "en": {"ok": "OK", "promise": "No ads. Ever.", "tile": "Bubble Shooter", "soon": "Coming soon!",
           "more": "More levels", "wrong": "That is not right", "ask": r"What is (\w+) times (\w+)\?",
           "settings": "Settings", "puzzles": "Puzzles", "stars3": "3 of 3", "dogWin": "Super!",
           "brand": "Bazibo", "lore": "Bazibo: “bāzi” means play", "vierTile": "Four in a Row",
           "pupWins": "Puppy wins!", "again": "Play again", "keep": "Keep playing",
           "slangTile": "Snake", "egg": "EGG", "levels": "Levels",
           "kleurTile": "Colouring", "mine": "My pictures", "lovely": "How lovely!",
           "tekenTile": "Drawing", "drawings": "My drawings",
           "klokTile": "Telling Time", "klokWin": "Super!", "klokAlmost": "Almost!"},
}


# A stand-in for the app's store plugin that says the full version is owned, so the smoke test can
# open locked levels (the website itself sells nothing).
OWNED_APP = """
window.Capacitor = { isNativePlatform: () => true, getPlatform: () => 'android', Plugins: {} };
window.CdvPurchase = { LogLevel: {WARNING: 1}, Platform: {GOOGLE_PLAY: 'gp', APPLE_APPSTORE: 'as'},
  ProductType: {NON_CONSUMABLE: 'nc'}, ErrorCode: {PAYMENT_CANCELLED: 1},
  store: { verbosity: 0, register() {}, when() { const o = { approved: () => o, finished: () => o, receiptUpdated: () => o }; return o; },
    initialize: async () => [], owned: () => true, get: () => ({ pricing: { price: '1' }, getOffer: () => ({}) }),
    order: async () => null, restorePurchases: async () => null } };
"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def unfold(page):
    """Open the "Volledige versie" fold on the screen in view by a real tap on it (js/fold.js):
    the locked choices wait there, closed, at the end of the menu."""
    head = page.locator(".screen.active details.full-fold:not([open]) > summary")
    if head.count():
        head.first.scroll_into_view_if_needed()
        head.first.click()
        page.wait_for_timeout(120)
        return True
    return False


def choose(page, sel, tap=False):
    """Pick a choice in a menu like a child would: when it waits in the closed "Volledige versie"
    fold, open the fold first (a real tap), then tap the choice."""
    loc = page.locator(sel).first
    if loc.evaluate("el => !!el.closest('details.full-fold:not([open])')"):
        loc.evaluate("el => el.closest('details.full-fold').querySelector('summary').scrollIntoView({block: 'center'})")
        page.locator(".screen.active details.full-fold:not([open]) > summary").first.click()
        page.wait_for_timeout(120)
    if tap:
        loc.tap()
    else:
        loc.click()


STARS_CHECK = r"""
async () => {
  const out = {};
  // quiet stars: a level not played yet shows none; a played one with 1 of 3 shows two outlines
  out.unplayedStars = [...document.querySelectorAll('#levels-free .level-cell')].filter((b) => !b.querySelector('.stars') !== !/, [1-3] (van|of) 3/.test(b.getAttribute('aria-label') || '')).length;
  const { levelCell } = await import('./js/menu.js');
  const probe = levelCell({ num: 99, stars: 1 });
  document.querySelector('#levels-free').appendChild(probe);
  const empty = probe.querySelector('.stars svg.star:not(.on)');
  const earned = probe.querySelector('.stars svg.star.on');
  if (empty && earned) {
    out.levelEmpty = { fill: getComputedStyle(empty).fill, stroke: getComputedStyle(empty).stroke, onFill: getComputedStyle(earned).fill };
  }
  probe.remove();
  const art = document.createElement('div');
  art.className = 'ov-art';
  art.innerHTML = '<svg class="star"></svg><svg class="star on"></svg>';
  document.body.appendChild(art);
  const [e, on] = art.querySelectorAll('svg');
  out.cardEmpty = { fill: getComputedStyle(e).fill, stroke: getComputedStyle(e).stroke };
  out.cardOn = { fill: getComputedStyle(on).fill, stroke: getComputedStyle(on).stroke };
  art.remove();
  out.font = getComputedStyle(document.querySelector('#brand-name')).fontFamily.split(',')[0].replace(/"/g, '').trim();
  out.fontLoaded = document.fonts.check('900 20px "Bazibo Sans"');
  out.score = !!document.querySelector('#hud-score');
  return out;
}
"""


def design_checks(page, name, problems):
    """Bazibo 2.0 phase 1: the vendored font, empty stars as outlines, no points on the board."""
    got = page.evaluate(STARS_CHECK)
    if got["font"] != "Bazibo Sans" or not got["fontLoaded"]:
        problems.append(f"{name}: the vendored font is not used or not loaded: {got['font']!r}, loaded {got['fontLoaded']}")
    le = got.get("levelEmpty")
    if not le or le["fill"] != "none" or le["stroke"] == "none" or le["onFill"] in ("none", le["fill"]):
        problems.append(f"{name}: an empty level star is not an outline (or an earned one not filled): {le}")
    if got.get("unplayedStars"):
        problems.append(f"{name}: {got['unplayedStars']} level cells show stars before they were played, or none after")
    if got["cardEmpty"]["fill"] != "none" or got["cardEmpty"]["stroke"] == "none":
        problems.append(f"{name}: an empty star on the win card is not an outline: {got['cardEmpty']}")
    if got["cardOn"]["fill"] in ("none", got["cardEmpty"]["fill"]):
        problems.append(f"{name}: an earned star on the win card is not filled: {got['cardOn']}")
    if got["score"]:
        problems.append(f"{name}: Bubbels still shows points on the board")


def run(browser, base, name, context_args, problems, lang="nl"):
    # bypass_csp: the page CSP forbids eval, which Playwright needs for wait_for_function
    ctx = browser.new_context(bypass_csp=True, locale={"nl": "nl-NL", "en": "en-GB"}[lang], **context_args)
    say = TEXT[lang]
    page = ctx.new_page()
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))

    page.goto(base + "/index.html?test=1")
    page.wait_for_selector("html[data-ready='1']")
    page.wait_for_timeout(600)
    page.screenshot(path=str(SHOTS / f"{name}-1-home.png"))
    if page.evaluate("window.__bubbels.lang()") != lang:
        problems.append(f"{name}: device language {lang} not followed")
    for sel, want in (("#tile-bubbels .tile-name", say["tile"]), (".promise", say["promise"]), ("#brand-name", say["brand"]), ("#brand-lore", say["lore"])):
        if page.inner_text(sel).strip() != want:
            problems.append(f"{name}: {sel} says {page.inner_text(sel)!r}, expected {want!r}")

    play_dogudoku(page, name, say, problems)
    play_picturedoku(page, name, say, problems)
    play_vier(page, name, say, problems)
    play_slang(page, name, say, problems)
    play_kleuren(page, name, say, problems)
    play_tekenen(page, name, say, problems)
    play_klok(page, name, say, problems)

    page.click("#tile-bubbels")
    page.wait_for_timeout(300)
    page.screenshot(path=str(SHOTS / f"{name}-2-levels.png"))
    design_checks(page, name, problems)

    choose(page, "#levels-free .level-cell >> nth=0")
    page.wait_for_timeout(1300)
    page.screenshot(path=str(SHOTS / f"{name}-3-hint.png"))  # level 1: the drag-and-let-go hand
    box = page.locator("#game").bounding_box()
    k = box["width"] / W

    def to_page(x, y):
        return box["x"] + x * k, box["y"] + y * k

    def wait_aim():
        page.wait_for_function(
            "['aim','won','lost'].includes(window.__bubbels.state().phase) && window.__bubbels.state().effects === 0",
            timeout=8000,
        )

    for i, deg in enumerate(ANGLES):
        wait_aim()
        if page.evaluate("window.__bubbels.state().phase") != "aim":
            break
        a = math.radians(deg)
        sx, sy = to_page(*SHOOTER)
        tx, ty = to_page(SHOOTER[0] + math.cos(a) * 260, SHOOTER[1] - math.sin(a) * 260)
        page.mouse.move(sx, sy - 40 * k)
        page.mouse.down()
        page.mouse.move(tx, ty, steps=6)
        if i in (0, 4):
            page.wait_for_timeout(120)
            page.screenshot(path=str(SHOTS / f"{name}-4-aim-shot{i + 1}.png"))
        page.mouse.up()
        if i == 1:
            page.wait_for_timeout(380)
            page.screenshot(path=str(SHOTS / f"{name}-4-in-flight.png"))
    if not page.evaluate("window.__bubbels.state().loop"):
        problems.append(f"{name}: game loop not running while playing")
    wait_aim()
    page.wait_for_timeout(200)
    state = page.evaluate("window.__bubbels.state()")
    page.screenshot(path=str(SHOTS / f"{name}-5-after-5-shots.png"))

    # pause card, then the friendly locked screen for level 11
    page.click("#btn-pause")
    page.wait_for_timeout(350)
    page.screenshot(path=str(SHOTS / f"{name}-6-pause.png"))
    if page.evaluate("window.__bubbels.state().loop"):
        problems.append(f"{name}: game loop still runs while paused")
    page.click("#ov-buttons button >> text=Levels")
    page.wait_for_timeout(100)
    if page.evaluate("window.__bubbels.state().loop"):
        problems.append(f"{name}: game loop still runs on the level screen")
    if not unfold(page):
        problems.append(f"{name}: no Volledige versie fold on the Bubbels level list")
    choose(page, ".full-fold .level-cell >> nth=0")
    page.wait_for_timeout(350)
    page.screenshot(path=str(SHOTS / f"{name}-7-locked.png"))
    # the web build sells nothing: the locked card only has an OK button
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != [say["ok"]]:
        problems.append(f"{name}: web locked card offers {labels}")
    if page.evaluate("window.__bubbels.full()"):
        problems.append(f"{name}: web build reports the full version as owned")
    page.click(f"#ov-buttons button >> text={say['ok']}")

    # winning the last free level leads to the offer, not to level 11
    page.evaluate("window.__bubbels.setIndex(9); window.__bubbels.win(3)")
    page.wait_for_timeout(300)
    page.screenshot(path=str(SHOTS / f"{name}-7b-free-tier-end.png"))
    if re.search(r"\d+ (punten|points)", page.inner_text("#ov-text")):
        problems.append(f"{name}: the Bubbels win card still shows points: {page.inner_text('#ov-text')!r}")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if not labels or labels[0] != say["more"]:
        problems.append(f"{name}: end of the free tier offers {labels}")
    else:
        page.click(f"#ov-buttons button >> text={say['more']}")
        page.wait_for_timeout(200)
        if page.locator("#ov-buttons button").all_inner_texts() != [say["ok"]]:
            problems.append(f"{name}: the offer after level 10 is not the web card")
        page.click(f"#ov-buttons button >> text={say['ok']}")

    # parental gate (used before buying in the app): a wrong answer brings a new question,
    # the right one passes. The sum is in words, so read it back with a small word list.
    page.evaluate("window.__bubbels.gate()")
    page.wait_for_timeout(300)
    page.screenshot(path=str(SHOTS / f"{name}-8-gate.png"))
    first = page.inner_text("#ov-text")
    page.fill(".gate-input", "7")
    page.click("#ov-buttons button >> text=OK")
    question = page.inner_text("#ov-text")
    if question == first or say["wrong"] not in question:
        problems.append(f"{name}: gate did not ask a new question after a wrong answer: {question!r}")
    m = re.search(say["ask"], question)
    if not m:
        problems.append(f"{name}: gate question not understood: {question!r}")
    else:
        words = WORDS[lang]
        page.fill(".gate-input", str(words.index(m.group(1)) * words.index(m.group(2))))
        page.keyboard.press("Enter")
        page.wait_for_timeout(100)
        if page.evaluate("document.documentElement.dataset.gate") != "passed":
            problems.append(f"{name}: right answer did not pass the gate")

    # settings: switch the language, it sticks after a reload; then switch back
    page.evaluate("document.querySelector('[data-go=home]').click()")
    page.click("#btn-settings")
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"{name}-8b-settings.png"))
    other = "en" if lang == "nl" else "nl"
    page.click(f"[data-lang={other}]")
    page.wait_for_timeout(100)
    if page.inner_text("#screen-settings h2") != TEXT[other]["settings"]:
        problems.append(f"{name}: language switch did not translate the settings screen")
    page.goto(f"{base}/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.evaluate("window.__bubbels.lang()") != other or page.inner_text(".promise").strip() != TEXT[other]["promise"]:
        problems.append(f"{name}: language choice not kept after a reload")
    page.click("#btn-settings")
    page.click(f"[data-lang={lang}]")
    if page.get_attribute("#privacy-link", "href") != ("en/privacy/index.html" if lang == "en" else "nl/privacy/index.html"):
        problems.append(f"{name}: privacy link does not follow the language")
    if page.get_attribute("#terms-link", "href") != ("en/terms/index.html" if lang == "en" else "nl/voorwaarden/index.html"):
        problems.append(f"{name}: terms link does not follow the language")
    if page.get_attribute("#roadmap-link", "href") != ("en/roadmap/index.html" if lang == "en" else "nl/plannen/index.html"):
        problems.append(f"{name}: roadmap link does not follow the language")

    # privacy pages: served next to the game, no scripts, no outside requests
    for path in ("nl/privacy/index.html", "en/privacy/index.html", "nl/voorwaarden/index.html", "en/terms/index.html", "nl/plannen/index.html", "en/roadmap/index.html"):
        r = page.goto(f"{base}/{path}")
        if not r or r.status != 200 or "hallo@bazibo.nl" not in page.content():
            problems.append(f"{name}: {path} missing or incomplete")
    # old and language-neutral URLs land on the page in the right language
    for path, want in (("privacy/", "nl/privacy/" if lang == "nl" else "en/privacy/"), ("privacy/en.html", "en/privacy/"),
                       ("terms/", "en/terms/"), ("voorwaarden/", "nl/voorwaarden/"), ("roadmap/", "en/roadmap/"), ("plannen/", "nl/plannen/")):
        page.goto(f"{base}/{path}")
        try:
            page.wait_for_url(f"**/{want}index.html", timeout=6000)
        except Exception:
            problems.append(f"{name}: {path} does not lead to {want} (at {page.url})")
    page.screenshot(path=str(SHOTS / f"{name}-9-privacy.png"))
    page.goto(f"{base}/index.html?test")
    page.wait_for_selector("html[data-ready='1']")

    # offline: the service worker must serve the whole game without the server
    page.evaluate("navigator.serviceWorker.ready.then(() => true)")
    page.wait_for_timeout(300)
    ctx.set_offline(True)
    page.reload()
    try:
        # 15 s: with 41 games a cold start from the worker's cache took over 5 s on CI now and then
        # (1 Dec 2026: "game did not start offline" on three runs, each passing on a rerun)
        page.wait_for_selector("html[data-ready='1']", timeout=15000)
        offline_ok = True
    except Exception:
        offline_ok = False
        problems.append(f"{name}: game did not start offline")
    ctx.set_offline(False)

    print(f"[{name}] state after shots: {state}; offline start: {offline_ok}")
    if state["shots"] < 5 and state["phase"] == "aim":
        problems.append(f"{name}: only {state['shots']} shots registered")
    if errors:
        problems.append(f"{name}: page errors: {errors}")
    if foreign:
        problems.append(f"{name}: requests outside the local server: {foreign}")
    ctx.close()


def play_dogudoku(page, name, say, problems):
    """Open Dogudoku: on a 4×4, two diagonal neighbours must light up (puppies never touch, on every
    size), then solve puzzle 1 by tapping; also solve the first 5×5 (tap twice: cross, puppy)."""
    page.click("#tile-dogudoku")
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"{name}-d1-puzzles.png"))
    # a locked puzzle: on the web only a friendly card with OK
    if page.locator("#dogu-levels > .dogu-grid .level-cell.locked").count():
        problems.append(f"{name}: Dogudoku shows locked puzzles between the free ones")
    unfold(page)
    choose(page, "#dogu-levels .level-cell.locked:not(.random-btn) >> nth=0")
    page.wait_for_timeout(200)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != [say["ok"]]:
        problems.append(f"{name}: locked Dogudoku puzzle offers {labels}")
    page.click(f"#ov-buttons button >> text={say['ok']}")
    choose(page, "#dogu-levels .level-cell[data-puzzle='1']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):  # the how-to card, first time per size
        page.click("#ov-buttons button")
    pz = page.evaluate("window.__bubbels.dogu.puzzle()")
    sol, n = pz["solution"], pz["n"]
    cell = lambda r, c: f"#dogu-board .dcell[data-r='{r}'][data-c='{c}']"
    if page.locator("#dogu-rules .rule[data-rule='touch']").count() != 1:
        problems.append(f"{name}: the 4×4 does not show the never-touch rule")
    # two puppies that touch diagonally: the right one in row 0 and a free neighbour in row 1
    page.click(cell(0, sol[0]))
    diag = next(c for c in (sol[0] - 1, sol[0] + 1)
                if 0 <= c < n and "bush" not in (page.get_attribute(cell(1, c), "class") or ""))
    page.click(cell(1, diag))
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"{name}-d2-oops.png"))
    st = page.evaluate("window.__bubbels.dogu.state()")
    touch_lit = "oops" in (page.get_attribute("#dogu-rules .rule[data-rule='touch']", "class") or "")
    if not st["status"] or page.locator("#dogu-board .dcell.bad").count() != 2 or not touch_lit:
        problems.append(f"{name}: two touching puppies on a 4×4 did not light up ({st['status']!r})")
    page.click(cell(1, diag))  # lift it again
    for r in range(1, n):
        page.click(cell(r, sol[r]))
    page.wait_for_timeout(500)
    page.screenshot(path=str(SHOTS / f"{name}-d3-solved.png"))
    if not page.evaluate("window.__bubbels.dogu.state().solved"):
        problems.append(f"{name}: Dogudoku puzzle 1 not solved by tapping the solution")
    page.wait_for_timeout(1300)
    if page.inner_text("#ov-title") != say["dogWin"]:
        problems.append(f"{name}: Dogudoku win card says {page.inner_text('#ov-title')!r}")
    page.screenshot(path=str(SHOTS / f"{name}-d4-win.png"))
    page.click(f"#ov-buttons button >> text={say['puzzles']}")
    page.wait_for_timeout(200)
    label = page.locator("#dogu-levels .level-cell[data-puzzle='1']").get_attribute("aria-label") or ""
    if say["stars3"] not in label:
        problems.append(f"{name}: Dogudoku puzzle 1 not saved with 3 stars ({label!r})")
    saved = page.evaluate("window.__bubbels.save().games.dogudoku")
    if not saved or saved.get("stars", {}).get("1") != 3:
        problems.append(f"{name}: Dogudoku save section wrong: {saved}")
    # the first 5×5 (colours too), solved by tapping each square twice: cross, then puppy
    choose(page, "#dogu-levels .level-cell[data-puzzle='13']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    pz = page.evaluate("window.__bubbels.dogu.puzzle()")
    for r, c in enumerate(pz["solution"]):
        page.click(cell(r, c))
        page.click(cell(r, c))
    page.wait_for_timeout(400)
    page.screenshot(path=str(SHOTS / f"{name}-d5-solved-5x5.png"))
    if pz["n"] != 5 or not page.evaluate("window.__bubbels.dogu.state().solved"):
        problems.append(f"{name}: Dogudoku 5×5 puzzle 13 not solved by tapping")
    page.wait_for_timeout(1500)
    page.click(f"#ov-buttons button >> text={say['puzzles']}")
    page.wait_for_timeout(200)
    page.evaluate("document.querySelector('#screen-dogudoku-levels [data-go=home]').click()")
    page.wait_for_timeout(200)


def play_picturedoku(page, name, say, problems):
    """Open Picturedoku, put one picture wrong (it must light up), then solve puzzle 1 by tapping:
    first square-then-picture, then picture-first (the brush), and check the win and the stars."""
    page.click("#tile-picturedoku")
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"{name}-p1-puzzles.png"))
    unfold(page)
    choose(page, "#pdoku-levels .level-cell.locked:not(.random-btn) >> nth=0")
    page.wait_for_timeout(200)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != [say["ok"]]:
        problems.append(f"{name}: locked Picturedoku puzzle offers {labels}")
    page.click(f"#ov-buttons button >> text={say['ok']}")
    choose(page, "#pdoku-levels .level-cell[data-puzzle='1']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):  # the how-to card, first time per size
        page.click("#ov-buttons button")
    pz = page.evaluate("window.__bubbels.pdoku.puzzle()")
    n, givens, sol = pz["n"], pz["givens"], pz["solution"]
    cell = lambda i: f"#pdoku-board .pcell[data-i='{i}']"
    pick = lambda v: f"#pdoku-palette .pick[data-v='{v}']"
    empties = [i for i, ch in enumerate(givens) if ch == "."]
    first = empties[0]
    # one wrong picture: a picture that is already fixed in the same row
    clash = next(givens[j] for j in range(first // n * n, first // n * n + n) if givens[j] != ".")
    page.click(cell(first))
    page.click(pick(clash))
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"{name}-p2-oops.png"))
    st = page.evaluate("window.__bubbels.pdoku.state()")
    if not st["status"] or page.locator("#pdoku-board .pcell.bad").count() < 2:
        problems.append(f"{name}: a wrong picture did not light up ({st['status']!r})")
    page.click(cell(first))  # choose the square again: the right picture replaces the wrong one
    page.click(pick(sol[first]))
    # Mark's sequence (2026-11-08): after a placement, tapping another picture changes nothing;
    # on 4×4 it only shows where to tap (no picture-first here)
    page.click(pick(sol[empties[1]]))
    st = page.evaluate("window.__bubbels.pdoku.state()")
    if st["brush"] != 0 or not st["status"] or str(st["board"][first]) != sol[first]:
        problems.append(f"{name}: 4×4 picture after a placement changed the square, armed it or said nothing ({st})")
    for i in empties[1:]:  # square first, then the picture
        page.click(cell(i))
        page.click(pick(sol[i]))
    page.wait_for_timeout(500)
    page.screenshot(path=str(SHOTS / f"{name}-p3-solved.png"))
    if not page.evaluate("window.__bubbels.pdoku.state().solved"):
        problems.append(f"{name}: Picturedoku puzzle 1 not solved by tapping the solution")
    page.wait_for_timeout(1300)
    if page.inner_text("#ov-title") != say["dogWin"]:
        problems.append(f"{name}: Picturedoku win card says {page.inner_text('#ov-title')!r}")
    page.click(f"#ov-buttons button >> text={say['puzzles']}")
    page.wait_for_timeout(200)
    label = page.locator("#pdoku-levels .level-cell[data-puzzle='1']").get_attribute("aria-label") or ""
    if say["stars3"] not in label:
        problems.append(f"{name}: Picturedoku puzzle 1 not saved with 3 stars ({label!r})")
    saved = page.evaluate("window.__bubbels.save().games.picturedoku")
    if not saved or saved.get("stars", {}).get("1") != 3:
        problems.append(f"{name}: Picturedoku save section wrong: {saved}")
    # Mark's sequence on a free 6×6 and 9×9: place a picture (square first, and picture first),
    # then tap a different picture: the placed square must stay as it is
    for pid in (21, 43):
        choose(page, f"#pdoku-levels .level-cell[data-puzzle='{pid}']")
        page.wait_for_timeout(300)
        if page.is_visible("#overlay"):
            page.click("#ov-buttons button")
        pz = page.evaluate("window.__bubbels.pdoku.puzzle()")
        e = [i for i, ch in enumerate(pz["givens"]) if ch == "."]
        page.click(cell(e[0]))
        page.click(pick(1))  # square first
        page.click(pick(2))  # another picture: arms 2, the square keeps 1
        page.click(cell(e[1]))  # picture first: 2 into an empty square
        page.click(pick(3))  # another picture: switches to 3, the square keeps 2
        st = page.evaluate("window.__bubbels.pdoku.state()")
        armed = "brushing" in (page.get_attribute("#pdoku-board", "class") or "")
        if st["board"][e[0]] != 1 or st["board"][e[1]] != 2 or st["brush"] != 3 or not armed:
            problems.append(f"{name}: {pz['n']}×{pz['n']} switching pictures changed a square ({st['board'][e[0]]}, {st['board'][e[1]]}, brush {st['brush']})")
        if pid == 21:
            page.screenshot(path=str(SHOTS / f"{name}-p4-armed.png"))
        page.click(pick(3))  # put the picture down again
        page.click("#pdoku-back")
        page.wait_for_timeout(200)
    page.evaluate("document.querySelector('#screen-picturedoku-levels [data-go=home]').click()")
    page.wait_for_timeout(200)


def vier_wait(page):
    """Until no token is falling and the computer is not thinking."""
    page.wait_for_function("(() => { const s = window.__bubbels.vier.state(); return s && !s.busy && (s.over || s.setup.mode === 'duo' || s.turn === 1); })()", timeout=8000)


def vier_greedy(board, cols, rows, need, me):
    """A simple player for the smoke test: win if it can, block if it must, else the middle-most free column."""
    def land(b, c):
        for r in range(rows - 1, -1, -1):
            if not b[r * cols + c]:
                return r
        return -1

    def wins(b, c, p):
        r = land(b, c)
        if r < 0:
            return False
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            n = 1
            for sign in (1, -1):
                rr, cc = r + dr * sign, c + dc * sign
                while 0 <= rr < rows and 0 <= cc < cols and b[rr * cols + cc] == p:
                    n += 1
                    rr, cc = rr + dr * sign, cc + dc * sign
            if n >= need:
                return True
        return False

    free = [c for c in range(cols) if land(board, c) >= 0]
    for p in (me, 3 - me):
        for c in free:
            if wins(board, c, p):
                return c
    return sorted(free, key=lambda c: abs(c - (cols - 1) / 2))[0]


def play_vier(page, name, say, problems):
    """Vier op een rij: the hard computer is locked on the web; a two-player game on the kleuterbord
    played to a win by tapping columns (counter saved, end card, the other player starts the next
    game, "keep playing"); then a game against the easy computer on the big board, with one take-back."""
    if page.inner_text("#tile-vier .tile-name").strip() != say["vierTile"]:
        problems.append(f"{name}: Vier op een rij tile says {page.inner_text('#tile-vier .tile-name')!r}")
    page.click("#tile-vier")
    page.wait_for_timeout(250)
    choose(page, ".seg-card[data-level='3']")
    page.wait_for_timeout(200)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != [say["ok"]]:
        problems.append(f"{name}: locked hard computer offers {labels}")
    page.click(f"#ov-buttons button >> text={say['ok']}")
    page.screenshot(path=str(SHOTS / f"{name}-v1-menu.png"), full_page=True)

    # two players, kleuterbord: puppy (player 1) gets three in a row along the bottom
    choose(page, ".option-card.board-small")
    choose(page, ".option-card.mode-duo")
    page.click("#vier-play")
    page.wait_for_timeout(300)
    for col in (0, 0, 1, 1, 2):
        page.click(f".vcol[data-col='{col}']")
        vier_wait(page)
    st = page.evaluate("window.__bubbels.vier.state()")
    if not st["over"] or st["over"].get("winner") != 1 or len(st["over"]["cells"]) != 3:
        problems.append(f"{name}: two-player game on the kleuterbord did not end in a win for player 1: {st['over']}")
    page.wait_for_timeout(300)
    page.screenshot(path=str(SHOTS / f"{name}-v2-duo-win.png"))
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    if page.inner_text("#ov-title").strip() != say["pupWins"]:
        problems.append(f"{name}: two-player end card says {page.inner_text('#ov-title')!r}")
    wins = page.evaluate("(window.__bubbels.save().games.vier || {}).stars || {}")
    if any(k.startswith("duo-") for k in wins):
        problems.append(f"{name}: a game played together was counted: {wins}")
    page.click(f"#ov-buttons button >> text={say['again']}")
    page.wait_for_timeout(200)
    if page.evaluate("window.__bubbels.vier.state().turn") != 2:
        problems.append(f"{name}: the next game should start with the other player")
    page.click("#vier-back")
    page.wait_for_timeout(200)
    if not page.is_visible("#vier-continue") or page.inner_text("#vier-continue").strip() != say["keep"]:
        problems.append(f"{name}: no 'keep playing' for an unfinished game")

    # against the easy computer on the big board
    choose(page, ".option-card.board-big")
    choose(page, ".seg-card[data-level='1']")
    page.click("#vier-play")
    page.wait_for_timeout(300)

    # review of PR #11: back + "keep playing" while the computer thinks must never give it two moves
    for col in (3, 2, 4):
        page.click(f".vcol[data-col='{col}']")
        page.wait_for_function("window.__bubbels.vier.state().thinking", timeout=4000)
        page.click("#vier-back")
        page.wait_for_timeout(50)
        page.click("#vier-continue")
        page.wait_for_timeout(50)
        page.click("#vier-back")
        page.click("#vier-continue")
        vier_wait(page)
        page.wait_for_timeout(900)  # long enough for a second, stray computer move to land
        st = page.evaluate("window.__bubbels.vier.state()")
        ones, twos = st["board"].count(1), st["board"].count(2)
        if st["over"]:
            break
        if ones != twos or ones + twos != st["history"] or st["turn"] != 1:
            problems.append(f"{name}: back + keep playing during the think: {ones} child tokens, {twos} computer tokens, {st['history']} moves, turn {st['turn']}")
            break
    # a take-back while the computer is still thinking cancels its move
    st = page.evaluate("window.__bubbels.vier.state()")
    if not st["over"]:
        before = st["history"]
        free = [c for c in range(7) if st["board"][c] == 0]
        page.click(f".vcol[data-col='{free[0]}']")
        page.wait_for_function("window.__bubbels.vier.state().thinking", timeout=4000)
        page.click("#vier-undo")
        page.wait_for_timeout(1200)
        st = page.evaluate("window.__bubbels.vier.state()")
        if st["history"] != before or st["turn"] != 1 or st["thinking"]:
            problems.append(f"{name}: take-back during the think left {st['history']} moves (expected {before}), turn {st['turn']}")
    page.evaluate("window.__bubbels.vier.start(1)")  # a fresh game for the full play-through
    page.wait_for_timeout(300)
    took_back = False
    for move in range(30):
        st = page.evaluate("window.__bubbels.vier.state()")
        if st["over"]:
            break
        col = vier_greedy(st["board"], 7, 6, 4, 1)
        page.click(f".vcol[data-col='{col}']")
        vier_wait(page)
        if move == 2 and not took_back:
            before = page.evaluate("window.__bubbels.vier.state()")
            if not before["over"]:
                page.click("#vier-undo")
                page.wait_for_timeout(100)
                after = page.evaluate("window.__bubbels.vier.state()")
                if after["history"] != before["history"] - 2 or after["turn"] != 1:
                    problems.append(f"{name}: take-back went from {before['history']} to {after['history']} moves")
                took_back = True
        if move == 1:
            page.screenshot(path=str(SHOTS / f"{name}-v3-vs-easy.png"))
    st = page.evaluate("window.__bubbels.vier.state()")
    if not st["over"]:
        problems.append(f"{name}: the game against the easy computer did not finish")
    filled = sum(1 for v in st["board"] if v)
    if filled != st["history"]:
        problems.append(f"{name}: board has {filled} tokens but {st['history']} moves")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / f"{name}-v4-end.png"))
    page.click("#ov-buttons button >> nth=-1")  # Menu
    page.wait_for_timeout(200)
    page.evaluate("document.querySelector('#screen-vier-menu [data-go=home]').click()")
    page.wait_for_timeout(200)


def close_card_if_any(page, timeout=1200):
    """Close the how-to card if one comes up (it shows once per kind), and wait until it is gone."""
    try:
        page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=timeout)
    except Exception:
        return False
    page.click("#ov-buttons button")
    page.wait_for_selector("#overlay", state="hidden", timeout=3000)
    return True


def slang_round(page, name, problems, shot=None, swipe=False):
    """Play the Slangetje round on the board to its end: the test hook's path finder says which
    way to go, the arrow pad (or one real swipe) steers, and the hook moves the snake one step at
    a time, so the result does not depend on timing."""
    page.evaluate("window.__bubbels.slang.manual(true)")
    if swipe:
        b = page.locator("#slang-board").bounding_box()
        x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
        start = page.evaluate("window.__bubbels.slang.state()")
        d = page.evaluate("window.__bubbels.slang.autopilot()") or start["dir"]
        dx, dy = {"up": (0, -60), "down": (0, 60), "left": (-60, 0), "right": (60, 0)}[d]
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + dx, y + dy, steps=5)
        page.mouse.up()
        if not page.evaluate("window.__bubbels.slang.state().started"):
            problems.append(f"{name}: a swipe on the board did not start the snake")
    for i in range(1500):
        st = page.evaluate("window.__bubbels.slang.state()")
        if st["over"]:
            break
        d = page.evaluate("window.__bubbels.slang.autopilot()")
        if d and (d != st["dir"] or not st["started"]):
            page.click(f"#slang-pad [data-dir={d}]")
        page.evaluate("window.__bubbels.slang.advance(1)")
        if shot and i == 5:
            page.screenshot(path=str(SHOTS / shot))
    st = page.evaluate("window.__bubbels.slang.state()")
    page.evaluate("window.__bubbels.slang.manual(false)")
    if st["over"] != "done" or st["mistakes"]:
        problems.append(f"{name}: Slangetje round {st['id']} ended {st['over']} with {st['mistakes']} mistakes ({st['idx']}/{st['total']})")
    return st


def play_slang(page, name, say, problems):
    """Slangetje: a locked level offers only OK on the web; counting level 1 played to the end (how-to
    card first, one swipe, then the arrow pad), 3 stars saved; the letters level 13 spells the word of
    this language; the pause card, "keep playing" from the menu, and the snake waiting for a swipe."""
    if page.inner_text("#tile-slang .tile-name").strip() != say["slangTile"]:
        problems.append(f"{name}: Slangetje tile says {page.inner_text('#tile-slang .tile-name')!r}")
    page.click("#tile-slang")
    page.wait_for_timeout(250)
    choose(page, ".slang-grid .level-cell[data-level='5']")
    page.wait_for_timeout(200)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != [say["ok"]]:
        problems.append(f"{name}: locked Slangetje level offers {labels}")
    page.click(f"#ov-buttons button >> text={say['ok']}")
    page.screenshot(path=str(SHOTS / f"{name}-s1-menu.png"), full_page=True)

    choose(page, ".slang-grid .level-cell[data-level='1']")
    try:
        page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=3000)
        page.click("#ov-buttons button")
        page.wait_for_selector("#overlay", state="hidden", timeout=3000)
    except Exception:
        problems.append(f"{name}: no how-to card the first time")
    st = page.evaluate("window.__bubbels.slang.state()")
    if st["started"] or len(st["items"]) != 3:
        problems.append(f"{name}: counting level 1 should wait for the child with 1, 2, 3 on the board: {st}")
    slang_round(page, name, problems, shot=f"{name}-s2-count.png", swipe=True)
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / f"{name}-s3-win.png"))
    if page.inner_text("#ov-title").strip() != "Super!":
        problems.append(f"{name}: Slangetje win card says {page.inner_text('#ov-title')!r}")
    got = page.evaluate("window.__bubbels.slang.stars()")
    if got.get("1") != 3:
        problems.append(f"{name}: Slangetje stars not saved: {got}")
    page.click(f"#ov-buttons button >> text={say['levels']}")
    page.wait_for_timeout(200)

    # letters: the word in this language
    choose(page, ".slang-grid .level-cell[data-level='13']")
    page.wait_for_selector("#screen-slang.active")
    close_card_if_any(page)
    word = "".join(page.locator("#slang-target .slang-letter").all_inner_texts())
    if word != say["egg"]:
        problems.append(f"{name}: the letters round spells {word!r}, expected {say['egg']!r}")
    slang_round(page, name, problems, shot=f"{name}-s4-letters.png")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.click(f"#ov-buttons button >> text={say['levels']}")
    page.wait_for_timeout(200)

    # waiting for the first swipe: no animation frames (review of PR #12), and a short swipe goes
    # the way the finger went
    choose(page, ".slang-grid .level-cell[data-level='4']")
    page.wait_for_selector("#screen-slang.active")
    close_card_if_any(page)
    page.wait_for_timeout(400)
    page.evaluate("""(() => { window.__raf = 0; const o = window.requestAnimationFrame.bind(window);
        window.requestAnimationFrame = (f) => { window.__raf++; return o(f); }; })()""")
    page.wait_for_timeout(1000)
    frames = page.evaluate("window.__raf")
    if frames > 3:
        problems.append(f"{name}: {frames} animation frames in 1 s while the snake waits for a swipe")
    page.evaluate("window.__bubbels.slang.manual(true)")
    b = page.locator("#slang-board").bounding_box()
    x, y = b["x"] + b["width"] * 0.3, b["y"] + b["height"] * 0.3
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 12, y, steps=3)
    page.mouse.up()
    st = page.evaluate("window.__bubbels.slang.advance(1)")
    if st["dir"] != "right":
        problems.append(f"{name}: a 12 px swipe to the right turned the snake {st['dir']}")
    page.evaluate("window.__bubbels.slang.manual(false)")
    page.click("#slang-back")
    page.wait_for_timeout(200)

    # pause, the menu, "keep playing": the snake waits for a new swipe
    choose(page, ".slang-grid .level-cell[data-level='2']")
    page.wait_for_timeout(300)
    page.click("#slang-pad [data-dir=up]")
    page.wait_for_timeout(700)
    page.click("#slang-pause")
    page.wait_for_timeout(200)
    st = page.evaluate("window.__bubbels.slang.state()")
    if not st["paused"] or st["started"]:
        problems.append(f"{name}: the pause card did not stop the snake: {st}")
    page.click("#ov-buttons button >> nth=-1")  # Menu
    page.wait_for_timeout(200)
    if not page.is_visible("#slang-continue") or page.inner_text("#slang-continue").strip() != say["keep"]:
        problems.append(f"{name}: no 'keep playing' for an unfinished Slangetje round")
    page.click("#slang-continue")
    page.wait_for_timeout(500)
    before = page.evaluate("window.__bubbels.slang.state()")
    page.wait_for_timeout(600)
    after = page.evaluate("window.__bubbels.slang.state()")
    if after["snake"] != before["snake"] or after["started"]:
        problems.append(f"{name}: after 'keep playing' the snake moved before a swipe")
    page.click("#slang-back")
    page.wait_for_timeout(200)
    page.evaluate("document.querySelector('#screen-slang-menu [data-go=home]').click()")
    page.wait_for_timeout(200)


def slang_glyphs(browser, base, w, h, problems):
    """With the full version (a stand-in store), the biggest boards on a small screen: every number
    and letter at least 11 px (review of PR #12), board and pad on screen."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(OWNED_APP)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-slang")
    page.wait_for_timeout(200)
    for level, what in ((12, "number2"), (9, "number2"), (22, "letter"), (30, "letter")):
        page.evaluate(f"window.__bubbels.slang.start({level})")
        page.wait_for_timeout(300)
        if page.is_visible("#overlay"):
            page.click("#ov-buttons button")
            page.wait_for_timeout(150)
        st = page.evaluate("window.__bubbels.slang.state()")
        g = st["glyphs"][what]
        print(f"[{w}x{h}] level {level}: {st['cols']}x{st['rows']}{' compact' if st['compact'] else ''}, square {st['cell']} px, {what} {g:.1f} px")
        if g < 11:
            problems.append(f"{w}x{h}: Slangetje level {level} draws {what} at {g:.1f} px")
        for sel in ("#slang-canvas", "#slang-pad", "#slang-target"):
            r = page.locator(sel).bounding_box()
            if r["x"] < 0 or r["y"] < 0 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"{w}x{h}: Slangetje level {level}: {sel} off screen {r}")
        page.screenshot(path=str(SHOTS / f"glyphs-{w}x{h}-{level}.png"))
        page.click("#slang-back")
        page.wait_for_timeout(150)
    if errors:
        problems.append(f"{w}x{h}: page errors: {errors}")
    ctx.close()


def klok_drag(page, hand, to_deg):
    """Drag a hand of the clock with a real pointer, along the rim, to `to_deg` (clockwise from 12)."""
    st = page.evaluate("window.__bubbels.klok.state()")
    svg = page.locator("#klok-face svg").bounding_box()
    # the clock's viewBox is -10 -24 220 238 with the centre at (100, 100)
    sx, sy = svg["width"] / 220, svg["height"] / 238
    cx, cy = svg["x"] + 110 * sx, svg["y"] + 124 * sy
    cur = st["cur"]
    start_deg = ((cur % 720) / 720 * 360) if hand == "hour" else (cur % 60) * 6
    radius = (40 if hand == "hour" else 66) * sx

    def pt(deg, r=radius):
        a = math.radians(deg)
        return cx + r * math.sin(a), cy - r * math.cos(a)

    page.mouse.move(*pt(start_deg))
    page.mouse.down()
    diff = (to_deg - start_deg + 540) % 360 - 180  # the shorter way round
    steps = max(4, int(abs(diff) / 6))
    for k in range(1, steps + 1):
        page.mouse.move(*pt(start_deg + diff * k / steps))
    page.mouse.up()


def klok_mode(page, mode):
    """In the Klok kijken menu, open one kind of round (from the kinds, or from another kind)."""
    if not page.locator(f"#klok-menu .option-card[data-mode='{mode}']").count():
        page.evaluate("window.__bubbels.klok.menu(null)")
    page.click(f"#klok-menu .option-card[data-mode='{mode}']")
    page.wait_for_timeout(150)


def klok_touch_drag(page, cdp, hand, from_deg, to_deg, steps=8):
    """Drag a hand with real touch events (CDP), from one angle to another, the shorter way round."""
    svg = page.locator("#klok-face svg").bounding_box()
    sx, sy = svg["width"] / 220, svg["height"] / 238
    cx, cy = svg["x"] + 110 * sx, svg["y"] + 124 * sy
    radius = (34 if hand == "hour" else 68) * sx

    def pt(deg):
        a = math.radians(deg)
        return {"x": cx + radius * math.sin(a), "y": cy - radius * math.cos(a), "id": 1}

    diff = (to_deg - from_deg + 540) % 360 - 180
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [pt(from_deg)]})
    for k in range(1, steps + 1):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [pt(from_deg + diff * k / steps)]})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(60)


def klok_touch(browser, base, problems):
    """Klok kijken with real touch: the long hand dragged over 12 carries the hour (half hours and five
    minutes, forwards and backwards), and at 12:00, with both hands up, a touch near the centre takes
    the short hand."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(OWNED_APP)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.wait_for_function("window.__bubbels.full()", timeout=8000)
    page.click("#tile-klok")
    for rid in ("set-t2-1", "set-t4-1"):
        page.evaluate(f"window.__bubbels.klok.start('{rid}')")
        page.wait_for_timeout(250)
        if page.is_visible("#overlay"):
            page.click("#ov-buttons button")
            page.wait_for_timeout(150)
        page.evaluate("window.__bubbels.klok.setTime(9 * 60 + 30)")
        # one drag from 6 round to 1 past the 12 (forwards): 9:30 -> 10:05 (five minutes) or 10:00 (half hours)
        for a, b in ((180, 260), (260, 340), (340, 390)):
            klok_touch_drag(page, cdp, "minute", a, b, steps=6)
        got = page.evaluate("window.__bubbels.klok.state().cur") % 720
        want = 10 * 60 + (5 if rid == "set-t4-1" else 0)
        if got != want:
            problems.append(f"klok touch {rid}: forwards over 12 gave {got // 60}:{got % 60:02d}, expected {want // 60}:{want % 60:02d}")
        page.evaluate("window.__bubbels.klok.setTime(10 * 60 + 5)")
        for a, b in ((30, -40), (-40, -120), (-120, -180)):
            klok_touch_drag(page, cdp, "minute", a, b, steps=6)
        got = page.evaluate("window.__bubbels.klok.state().cur") % 720
        if rid == "set-t4-1" and got != 9 * 60 + 30:
            problems.append(f"klok touch {rid}: backwards over 12 gave {got // 60}:{got % 60:02d}, expected 9:30")
        if rid == "set-t2-1" and got // 60 != 9:
            problems.append(f"klok touch {rid}: backwards over 12 stayed in hour {got // 60}")
        # 12:00: both hands point up; a touch near the centre moves the short hand
        page.evaluate("window.__bubbels.klok.setTime(12 * 60)")
        klok_touch_drag(page, cdp, "hour", 0, 90)
        got = page.evaluate("window.__bubbels.klok.state().cur") % 720
        if got != 3 * 60:
            problems.append(f"klok touch {rid}: at 12:00 the touch near the centre gave {got // 60}:{got % 60:02d}, expected 3:00 (the short hand)")
        page.screenshot(path=str(SHOTS / f"klok-touch-{rid}.png"))
        page.click("#klok-back")
        page.wait_for_timeout(150)
    ctx.close()


def klok_answer(page, right=True):
    st = page.evaluate("window.__bubbels.klok.state()")
    k = st["correctOption"] if right else (st["correctOption"] + 1) % page.locator("#klok-controls .klok-option").count()
    page.click(f"#klok-controls .klok-option[data-option='{k}']")


def klok_next(page, i):
    page.wait_for_function(f"window.__bubbels.klok.state().i > {i} || window.__bubbels.klok.state().done", timeout=5000)


def play_klok(page, name, say, problems):
    """Klok kijken: the tile, the lock on the web, a "set the clock" round by dragging, a "what time
    is it" round with one mistake (and its explanation card), a daily-rhythm round, + and -, the hint
    and "keep playing"."""
    if page.inner_text("#tile-klok .tile-name").strip() != say["klokTile"]:
        problems.append(f"{name}: Klok tile says {page.inner_text('#tile-klok .tile-name')!r}")
    page.click("#tile-klok")
    page.wait_for_timeout(250)
    page.screenshot(path=str(SHOTS / f"{name}-k1-menu.png"))
    modes = page.eval_on_selector_all("#klok-menu .option-card", "els => els.map(e => e.dataset.mode)")
    if modes != ["day", "set", "read", "dig"]:
        problems.append(f"{name}: Klok menu shows the kinds {modes}, expected the daily rhythm first and the digital clock last")
    klok_mode(page, "set")
    page.screenshot(path=str(SHOTS / f"{name}-k1-set-menu.png"))
    if page.locator("#klok-menu .random-btn").count() != 1:
        problems.append(f"{name}: Klok should show one random card per kind")
    # the website sells nothing: a quarter-hours round is locked and offers only OK
    choose(page, ".klok-grid .level-cell[data-round='set-t3-1']")
    page.wait_for_timeout(200)
    if page.locator("#ov-buttons button").all_inner_texts() != [say["ok"]] or page.evaluate("window.__bubbels.klok.state()"):
        problems.append(f"{name}: Klok locked round did not just offer OK")
    page.click("#ov-buttons button")

    # 1. set the clock, whole hours: drag the hour hand for all 10 questions
    choose(page, ".klok-grid .level-cell[data-round='set-t1-1']")
    page.wait_for_timeout(300)
    if not page.is_visible("#overlay"):
        problems.append(f"{name}: Klok how-to card missing")
    else:
        page.click("#ov-buttons button")
    for i in range(10):
        st = page.evaluate("window.__bubbels.klok.state()")
        klok_drag(page, "hour", (st["target"] % 720) / 720 * 360)
        if i == 0:
            page.screenshot(path=str(SHOTS / f"{name}-k2-set.png"))
        st2 = page.evaluate("window.__bubbels.klok.state()")
        if st2["cur"] % 720 != st["target"] % 720:
            problems.append(f"{name}: Klok drag ended at {st2['cur']}, wanted {st['target']}")
            page.evaluate(f"window.__bubbels.klok.setTime({st['target']})")
        page.click("#klok-check")
        klok_next(page, i)
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    if page.inner_text("#ov-title").strip() != say["klokWin"] or page.evaluate("window.__bubbels.klok.stars()").get("set-t1-1") != 3:
        problems.append(f"{name}: Klok set round: {page.inner_text('#ov-title')!r}, stars {page.evaluate('window.__bubbels.klok.stars()')}")
    page.screenshot(path=str(SHOTS / f"{name}-k3-won.png"))
    page.click("#ov-buttons button >> nth=-1")  # Rondes
    page.wait_for_timeout(200)

    # 2. what time is it, half hours: one mistake first (explanation card), then all right
    klok_mode(page, "read")
    choose(page, ".klok-grid .level-cell[data-round='read-t2-1']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    page.screenshot(path=str(SHOTS / f"{name}-k4-read.png"))
    klok_answer(page, right=False)
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    if page.inner_text("#ov-title").strip() != say["klokAlmost"] or len(page.inner_text("#ov-text")) < 20:
        problems.append(f"{name}: Klok mistake card: {page.inner_text('#ov-title')!r} / {page.inner_text('#ov-text')!r}")
    page.screenshot(path=str(SHOTS / f"{name}-k5-almost.png"))
    page.click("#ov-buttons button")
    klok_next(page, 0)
    for i in range(1, 10):
        klok_answer(page)
        klok_next(page, i)
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    if page.evaluate("window.__bubbels.klok.stars()").get("read-t2-1") != 2:
        problems.append(f"{name}: Klok read round with one mistake: stars {page.evaluate('window.__bubbels.klok.stars()')}")
    page.click("#ov-buttons button >> nth=-1")
    page.wait_for_timeout(200)

    # 3. the daily rhythm
    klok_mode(page, "day")
    choose(page, ".klok-grid .level-cell[data-round='day-t1-1']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    page.screenshot(path=str(SHOTS / f"{name}-k6-day.png"))
    for i in range(10):
        klok_answer(page)
        klok_next(page, i)
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    if page.evaluate("window.__bubbels.klok.stars()").get("day-t1-1") != 3:
        problems.append(f"{name}: Klok daily rhythm: stars {page.evaluate('window.__bubbels.klok.stars()')}")
    page.click("#ov-buttons button >> nth=-1")
    page.wait_for_timeout(200)

    # 4. half hours with + and -, the hint, then leave and "keep playing"
    klok_mode(page, "set")
    choose(page, ".klok-grid .level-cell[data-round='set-t2-1']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    st = page.evaluate("window.__bubbels.klok.state()")
    page.click("#klok-hint")
    if not page.locator("#klok-face .klok-hand.hint").count() or not page.inner_text("#klok-status").strip():
        problems.append(f"{name}: Klok hint shows nothing")
    for _ in range(30):
        st = page.evaluate("window.__bubbels.klok.state()")
        if st["cur"] % 720 == st["target"] % 720:
            break
        diff = (st["target"] - st["cur"]) % 720
        if diff % 60:
            page.click("#klok-controls [data-nudge='minute+']")
        else:
            page.click("#klok-controls [data-nudge='hour+']" if diff <= 360 else "#klok-controls [data-nudge='hour-']")
    st = page.evaluate("window.__bubbels.klok.state()")
    if st["cur"] % 720 != st["target"] % 720:
        problems.append(f"{name}: Klok + and - did not reach the target ({st})")
    page.click("#klok-check")
    klok_next(page, 0)
    page.click("#klok-back")
    page.wait_for_timeout(200)
    if not page.is_visible("#klok-continue") or page.inner_text("#klok-continue").strip() != say["keep"]:
        problems.append(f"{name}: Klok keep-playing button missing")
    else:
        page.click("#klok-continue")
        page.wait_for_timeout(200)
        if page.evaluate("window.__bubbels.klok.state().i") != 1:
            problems.append(f"{name}: Klok keep playing lost the round")
        page.click("#klok-back")
    page.click("#klok-menu-back")  # to the kinds of round
    page.wait_for_timeout(150)
    if not page.locator("#klok-menu .option-card").count():
        problems.append(f"{name}: Klok menu back did not return to the kinds of round")
    page.click("#klok-menu-back")  # home
    page.wait_for_timeout(200)


def klok_hhmm(t, h24=False):
    """A time (minutes) as the digital clock writes it: "03:30" (12-hour) or "14:25"."""
    t %= 1440
    h = t // 60 if h24 else (t // 60) % 12 or 12
    return f"{h:02d}:{t % 60:02d}"


def klok_dig_state(page):
    return page.evaluate("window.__bubbels.klok.state()")


def klok_dig_agree(page, where, problems):
    """Analogue and digital show the same time: the clock's hands, the digital face and every option."""
    st = klok_dig_state(page)
    kind, target = st["kind"], st["target"]
    h24 = kind in ("say24", "write24", "clock24", "later")
    face = page.get_attribute("#klok-face", "aria-label") or ""
    if kind in ("d2a", "say", "say24") and not face.endswith(klok_hhmm(target, h24)):
        problems.append(f"{where}: the digital clock says {face!r}, the answer is {klok_hhmm(target, h24)}")
    if kind in ("a2d", "setA", "clock24"):
        hm = page.evaluate("[document.querySelector('#kc-hour').getAttribute('transform'), document.querySelector('#kc-minute').getAttribute('transform')]")
        want = [f"rotate({(target % 720) / 2:.2f} 100 100)", f"rotate({(target % 60) * 6:.2f} 100 100)"]
        if hm != want:
            problems.append(f"{where}: the hands {hm} do not show {klok_hhmm(target)} ({want})")
    k = st["correctOption"]
    if kind in ("a2d", "write24", "clock24", "later") and page.get_attribute(f"#klok-controls .klok-option[data-option='{k}']", "data-time") != klok_hhmm(target, h24):
        problems.append(f"{where}: the right option is not {klok_hhmm(target, h24)}")


def klok_dig_set(page, where, problems, check_mirror=False):
    """Set the digital clock by real taps on its + and − to the target, then tap Klaar."""
    st = klok_dig_state(page)
    target = st["target"] % 720
    for _ in range(40):
        cur = klok_dig_state(page)["cur"] % 720
        if cur == target:
            break
        dh = (target // 60 - cur // 60) % 12
        dm = (target % 60 - cur % 60) % 60
        if dh:
            page.click("#klok-controls [data-step='hour+']" if dh <= 6 else "#klok-controls [data-step='hour-']")
        else:
            page.click("#klok-controls [data-step='minute+']" if dm <= 30 else "#klok-controls [data-step='minute-']")
    shown = page.get_attribute("#klok-setter-display", "data-time")
    if shown != klok_hhmm(target):
        problems.append(f"{where}: the digital clock shows {shown}, wanted {klok_hhmm(target)}")
    if check_mirror:
        rot = page.get_attribute("#kc-minute", "transform")
        if rot != f"rotate({(target % 60) * 6:.2f} 100 100)":
            problems.append(f"{where}: the clock does not follow the digital clock ({rot})")
    page.click("#klok-check")


def klok_digital(browser, base, problems):
    """Klok kijken, Digitaal: the kind in the menu, a locked tier on the web offers only OK; tier 1
    round 1 played to the end by real taps with one wrong answer (its card shows both clocks), 2
    stars saved; then in the full version a tier 2 round (setting the digital clock with its + and −,
    to a clock and to words, the clock following; the hint) and a tier 3 round on the 24-hour clock,
    each with 3 stars; analogue and digital agree on every question."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-klok")
    page.wait_for_timeout(200)
    klok_mode(page, "dig")
    page.screenshot(path=str(SHOTS / "klok-dig-menu.png"))
    choose(page, ".klok-grid .level-cell[data-round='dig-t2-1']")
    page.wait_for_timeout(200)
    if page.locator("#ov-buttons button").all_inner_texts() != ["Oké"] or page.evaluate("window.__bubbels.klok.state()"):
        problems.append("klok dig: a locked digital round did not just offer OK")
    page.click("#ov-buttons button")
    choose(page, ".klok-grid .level-cell[data-round='dig-t1-1']")
    page.wait_for_timeout(300)
    if not page.is_visible("#overlay") or "digitale klok" not in page.inner_text("#ov-text"):
        problems.append("klok dig: the how-to card is missing")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    kinds = set()
    for i in range(10):
        st = klok_dig_state(page)
        kinds.add(st["kind"])
        klok_dig_agree(page, f"klok dig t1 q{i}", problems)
        if i == 0:
            page.screenshot(path=str(SHOTS / f"klok-dig-t1-{st['kind']}.png"))
            klok_answer(page, right=False)
            page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
            text = page.inner_text("#ov-text")
            if page.inner_text("#ov-title").strip() != "Bijna!" or klok_hhmm(st["target"]) not in text or not page.locator("#ov-art .klok-svg").count() or not page.locator("#ov-art .klok-dig").count():
                problems.append(f"klok dig: the mistake card {page.inner_text('#ov-title')!r} / {text!r}")
            page.screenshot(path=str(SHOTS / "klok-dig-t1-almost.png"))
            page.click("#ov-buttons button")
        else:
            klok_answer(page)
        klok_next(page, i)
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    if kinds != {"d2a", "a2d"}:
        problems.append(f"klok dig t1: the kinds were {kinds}")
    got = page.evaluate("window.__bubbels.klok.stars()").get("dig-t1-1")
    if got != 2:
        problems.append(f"klok dig t1: one mistake should give 2 stars, saved {got}")
    page.screenshot(path=str(SHOTS / "klok-dig-t1-won.png"))
    page.click("#ov-buttons button >> nth=-1")  # Rondes
    page.wait_for_timeout(200)
    if not page.is_visible("#screen-klok-menu") or page.inner_text("#klok-menu-title").strip() != "Digitaal":
        problems.append("klok dig: Rondes did not land on the digital rounds")
    if errors:
        problems.append(f"klok dig: page errors {errors[:3]}")
    ctx.close()

    # the full version: tier 2 (set the digital clock) and tier 3 (the 24-hour clock)
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(OWNED_APP)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.wait_for_function("window.__bubbels.full()", timeout=8000)
    page.click("#tile-klok")
    page.wait_for_timeout(200)
    klok_mode(page, "dig")
    for rid in ("dig-t2-1", "dig-t3-1"):
        choose(page, f".klok-grid .level-cell[data-round='{rid}']")
        page.wait_for_timeout(300)
        if page.is_visible("#overlay"):
            page.click("#ov-buttons button")
            page.wait_for_timeout(150)
        seen = set()
        for i in range(10):
            st = klok_dig_state(page)
            where = f"klok dig {rid} q{i} {st['kind']}"
            klok_dig_agree(page, where, problems)
            if st["kind"] not in seen:
                seen.add(st["kind"])
                page.screenshot(path=str(SHOTS / f"klok-dig-{rid}-{st['kind']}.png"))
            if st["kind"] in ("setA", "setP"):
                if "hint" not in seen:
                    seen.add("hint")
                    page.click("#klok-hint")
                    if not page.locator("#klok-controls .klok-btn.hint").count() or not page.inner_text("#klok-status").strip():
                        problems.append(f"{where}: the hint lights up nothing")
                klok_dig_set(page, where, problems, check_mirror=st["kind"] == "setP")
            else:
                if st["kind"] == "later":
                    times = page.eval_on_selector_all("#klok-controls .klok-option", "els => els.map(e => e.dataset.time)")
                    if klok_hhmm(st["target"], True) != max(times):
                        problems.append(f"{where}: the later of {times} is not the answer")
                klok_answer(page)
            klok_next(page, i)
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
        want = {"dig-t2-1": {"setA", "setP", "say", "hint"}, "dig-t3-1": {"say24", "write24", "clock24", "later"}}[rid]
        if seen != want:
            problems.append(f"klok dig {rid}: the kinds were {seen}")
        got = page.evaluate("window.__bubbels.klok.stars()").get(rid)
        if got != 3:
            problems.append(f"klok dig {rid}: stars {got}, expected 3")
        page.click("#ov-buttons button >> nth=-1")
        page.wait_for_timeout(200)
    if errors:
        problems.append(f"klok dig (full): page errors {errors[:3]}")
    ctx.close()


KLOK_DIG_FIT_JS = """() => {
  const bad = [];
  for (const b of document.querySelectorAll('#klok-controls button, #klok-hint, #klok-back')) {
    const r = b.getBoundingClientRect();
    const name = (b.dataset.option || b.dataset.step || b.id || b.textContent).slice(0, 20);
    if (r.left < -0.5 || r.right > innerWidth + 0.5 || r.top < -0.5 || r.bottom > innerHeight + 0.5) bad.push(`${name} off screen`);
    if (r.width < 48 || r.height < 48) bad.push(`${name} ${Math.round(r.width)}x${Math.round(r.height)}`);
    if (b.scrollWidth > b.clientWidth + 1) bad.push(`${name} overflows`);
  }
  return bad;
}"""


def klok_digital_layouts(browser, base, problems):
    """Digitaal at 320x568, 390x844 in English, 568x320, 844x390 and desktop: every kind of question
    with the prompt, the clock, the answers and the dots on screen, the clock 110 px or more, every
    button 48 px or more, no sideways scroll."""
    for w, h, lang in ((320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "en"), (1280, 800, "nl")):
        mobile = w < 1000
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if lang == "en" else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        page.click("#tile-klok")
        page.wait_for_timeout(150)
        page.evaluate("window.__bubbels.klok.menu('dig')")
        page.wait_for_timeout(100)
        page.screenshot(path=str(SHOTS / f"klok-dig-{w}x{h}-{lang}-menu.png"))
        for rid in ("dig-t1-2", "dig-t2-2", "dig-t3-2"):
            page.evaluate(f"window.__bubbels.klok.start('{rid}')")
            page.wait_for_timeout(250)
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            seen = set()
            for i in range(10):
                st = klok_dig_state(page)
                kind = st["kind"]
                if kind not in seen:
                    seen.add(kind)
                    where = f"klok dig {w}x{h} {lang} {kind}"
                    for sel in ("#klok-prompt", "#klok-face", "#klok-controls", "#klok-dots"):
                        r = page.locator(sel).bounding_box()
                        if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                            problems.append(f"{where}: {sel} off screen ({r})")
                    face = page.locator("#klok-face svg").first.bounding_box()
                    if not face or face["width"] < 110 or (kind not in ("d2a", "say", "say24", "write24", "later") and face["height"] < 110):
                        problems.append(f"{where}: the clock is too small ({face})")
                    if page.evaluate("document.documentElement.scrollWidth") > w:
                        problems.append(f"{where}: sideways scroll")
                    bad = page.evaluate(KLOK_DIG_FIT_JS)
                    if bad:
                        problems.append(f"{where}: buttons {bad}")
                    page.screenshot(path=str(SHOTS / f"klok-dig-{w}x{h}-{lang}-{kind}.png"))
                if kind in ("setA", "setP"):
                    page.evaluate(f"window.__bubbels.klok.setTime({st['target']})")
                    page.evaluate("window.__bubbels.klok.check()")
                else:
                    page.evaluate(f"window.__bubbels.klok.answer({st['correctOption']})")
                klok_next(page, i)
            page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
            page.click("#ov-buttons button >> nth=-1")
            page.wait_for_timeout(150)
        # a mistake card on the 24-hour clock and on "which is later"
        page.evaluate("window.__bubbels.klok.start('dig-t3-1')")
        page.wait_for_timeout(250)
        for i in range(10):
            st = klok_dig_state(page)
            if st["kind"] == "later":
                break
            page.evaluate(f"window.__bubbels.klok.answer({st['correctOption']})")
            klok_next(page, i)
        st = klok_dig_state(page)
        page.evaluate(f"window.__bubbels.klok.answer({(st['correctOption'] + 1) % 2})")
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
        r = page.locator("#ov-card, #overlay .card").first.bounding_box() if page.locator("#ov-card, #overlay .card").count() else None
        art = page.locator("#ov-art").bounding_box()
        if not art or art["y"] < -0.5 or art["y"] + art["height"] > h + 0.5:
            problems.append(f"klok dig {w}x{h}: the mistake card's picture is off screen ({art}, card {r})")
        page.screenshot(path=str(SHOTS / f"klok-dig-{w}x{h}-{lang}-almost-later.png"))
        if errors:
            problems.append(f"klok dig {w}x{h}: page errors {errors[:3]}")
        ctx.close()


KLOK_FIT_JS = """() => [...document.querySelectorAll('#klok-controls button, #klok-hint, #klok-back')].filter((b) => {
  const r = b.getBoundingClientRect();
  return r.left < -0.5 || r.right > innerWidth + 0.5 || r.top < -0.5 || r.bottom > innerHeight + 0.5 || b.scrollWidth > b.clientWidth + 1;
}).map((b) => (b.dataset.option || b.dataset.nudge || b.id || b.textContent).slice(0, 20))"""


def klok_layouts(browser, base, problems):
    """Klok kijken at 320×568 and sideways (844×390, 640×360, 568×320): prompt, clock and controls on
    screen, no sideways scroll, in every mode."""
    for w, h, lang in ((320, 568, "en"), (844, 390, "nl"), (640, 360, "nl"), (640, 360, "en"), (568, 320, "nl"), (568, 320, "en")):
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if lang == "en" else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(OWNED_APP)  # the quarter-hours round is in the full version
        page = ctx.new_page()
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        page.click("#tile-klok")
        for rid in ("set-t2-1", "read-t1-1", "read-t3-1", "day-t1-1"):
            page.evaluate(f"window.__bubbels.klok.start('{rid}')")
            page.wait_for_timeout(250)
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            for sel in ("#klok-prompt", "#klok-face", "#klok-controls", "#klok-dots"):
                if sel == "#klok-prompt" and rid.startswith("read") and w > h:
                    continue  # sideways, the bar already asks "what time is it?"
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"klok {w}x{h} {rid}: {sel} off screen ({r})")
            face = page.locator("#klok-face svg, #klok-face .klok-activity").first.bounding_box()
            if not face or min(face["width"], face["height"]) < 120:
                problems.append(f"klok {w}x{h} {rid}: clock or picture too small ({face})")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"klok {w}x{h} {rid}: sideways scroll")
            bad = page.evaluate(KLOK_FIT_JS)
            if bad:
                problems.append(f"klok {w}x{h} {page.evaluate('window.__bubbels.lang()')} {rid}: buttons overflow: {bad}")
            page.screenshot(path=str(SHOTS / f"klok-{w}x{h}-{lang}-{rid}.png"))
        ctx.close()


def random_play(browser, base, problems):
    """Random play (full version): on the web every random card is locked and offers only OK; with
    the full version (stand-in store) a random puzzle opens in every game, and a 4×4 Dogudoku and a
    4×4 Picturedoku are solved by tapping, which counts one solved and offers another one."""
    # the website sells nothing: the random cards are locked
    ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-dogudoku")
    page.wait_for_timeout(200)
    locked = page.locator("#dogu-levels .random-btn.locked").count()
    if locked != 5:
        problems.append(f"random (web): {locked} locked random cards in Dogudoku, expected 5")
    choose(page, "#dogu-levels .random-btn >> nth=0")
    page.wait_for_timeout(200)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Oké"] or page.evaluate("window.__bubbels.dogu.puzzle()") is not None:
        problems.append(f"random (web): a locked random card offers {labels} or opened a puzzle")
    ctx.close()

    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(OWNED_APP)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.wait_for_function("window.__bubbels.full()", timeout=8000)

    def dismiss():
        page.wait_for_timeout(300)
        if page.is_visible("#overlay"):
            page.click("#ov-buttons button")
            page.wait_for_timeout(150)

    # Dogudoku: a random 4×4 by tapping the first random card, solved by tapping
    page.click("#tile-dogudoku")
    page.wait_for_timeout(200)
    if page.locator("#dogu-levels .random-btn:not(.locked)").count() != 5:
        problems.append("random: Dogudoku does not show 5 open random cards")
    page.screenshot(path=str(SHOTS / "random-dogu-list.png"))
    choose(page, "#dogu-levels .random-btn >> nth=0")
    page.wait_for_function("window.__bubbels.dogu.puzzle() && window.__bubbels.dogu.puzzle().random === 's4'", timeout=8000)
    dismiss()
    pz = page.evaluate("window.__bubbels.dogu.puzzle()")
    if page.inner_text("#dogu-title").strip() != "Willekeurig":
        problems.append(f"random: Dogudoku title {page.inner_text('#dogu-title')!r}")
    for r, c in enumerate(pz["solution"]):
        page.click(f"#dogu-board .dcell[data-r='{r}'][data-c='{c}']")
    page.wait_for_timeout(300)
    page.screenshot(path=str(SHOTS / "random-dogu-solved.png"))
    if not page.evaluate("window.__bubbels.dogu.state().solved"):
        problems.append("random: the random Dogudoku 4×4 was not solved by tapping")
    page.wait_for_timeout(1400)
    if page.evaluate("window.__bubbels.dogu.randomSolved()").get("s4") != 1:
        problems.append(f"random: Dogudoku count {page.evaluate('window.__bubbels.dogu.randomSolved()')}")
    if "1 opgelost" not in page.inner_text("#ov-text"):
        problems.append(f"random: Dogudoku win card says {page.inner_text('#ov-text')!r}")
    first_id = pz["id"]
    page.click("#ov-buttons button >> text=Nog een")
    page.wait_for_function(f"window.__bubbels.dogu.puzzle() && window.__bubbels.dogu.puzzle().id !== '{first_id}'", timeout=8000)
    if page.evaluate("window.__bubbels.dogu.puzzle().random") != "s4":
        problems.append("random: 'another one' did not open a new random 4×4")
    # the biggest board too (made in a worker)
    page.click("#dogu-back")
    page.wait_for_timeout(200)
    choose(page, "#dogu-levels .random-btn >> nth=4")
    page.wait_for_function("window.__bubbels.dogu.puzzle() && window.__bubbels.dogu.puzzle().n === 8", timeout=15000)
    dismiss()
    page.screenshot(path=str(SHOTS / "random-dogu-8x8.png"))
    page.click("#dogu-back")
    page.wait_for_timeout(200)
    label = page.locator("#dogu-levels .random-btn >> nth=0").get_attribute("aria-label") or ""
    if "1 opgelost" not in label:
        problems.append(f"random: Dogudoku 4×4 card label {label!r}")
    page.evaluate("document.querySelector('#screen-dogudoku-levels [data-go=home]').click()")
    page.wait_for_timeout(200)

    # Picturedoku: a random 4×4, solved square first, then the picture
    page.click("#tile-picturedoku")
    page.wait_for_timeout(200)
    choose(page, "#pdoku-levels .random-btn >> nth=0")
    page.wait_for_function("window.__bubbels.pdoku.puzzle() && window.__bubbels.pdoku.puzzle().random === 's4'", timeout=8000)
    dismiss()
    pz = page.evaluate("window.__bubbels.pdoku.puzzle()")
    for i, ch in enumerate(pz["givens"]):
        if ch == ".":
            page.click(f"#pdoku-board .pcell[data-i='{i}']")
            page.click(f"#pdoku-palette .pick[data-v='{pz['solution'][i]}']")
    page.wait_for_timeout(300)
    page.screenshot(path=str(SHOTS / "random-pdoku-solved.png"))
    if not page.evaluate("window.__bubbels.pdoku.state().solved"):
        problems.append("random: the random Picturedoku 4×4 was not solved by tapping")
    page.wait_for_timeout(1400)
    if page.evaluate("window.__bubbels.pdoku.randomSolved()").get("s4") != 1:
        problems.append(f"random: Picturedoku count {page.evaluate('window.__bubbels.pdoku.randomSolved()')}")
    page.click("#ov-buttons button >> nth=-1")
    page.wait_for_timeout(200)
    choose(page, "#pdoku-levels .random-btn >> nth=2")  # 9×9
    page.wait_for_function("window.__bubbels.pdoku.puzzle() && window.__bubbels.pdoku.puzzle().n === 9", timeout=8000)
    dismiss()
    page.click("#pdoku-back")
    page.wait_for_timeout(200)
    page.evaluate("document.querySelector('#screen-picturedoku-levels [data-go=home]').click()")
    page.wait_for_timeout(200)

    # Bubbels: the random section under the levels, a hard board opens
    page.click("#tile-bubbels")
    page.wait_for_timeout(200)
    if page.locator("#levels-random .random-btn:not(.locked)").count() != 3:
        problems.append("random: Bubbels does not show 3 open random cards")
    page.locator("#levels-random").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "random-bubbels-list.png"))
    choose(page, "#levels-random .random-btn >> nth=2")
    page.wait_for_function("window.__bubbels.random() && window.__bubbels.random().tier === 'hard'", timeout=8000)
    page.wait_for_timeout(400)
    if page.inner_text("#hud-level").strip() != "Moeilijk":
        problems.append(f"random: Bubbels HUD says {page.inner_text('#hud-level')!r}")
    page.screenshot(path=str(SHOTS / "random-bubbels-game.png"))
    page.click("#btn-pause")
    page.wait_for_timeout(200)
    page.click("#ov-buttons button >> nth=-1")  # Levels
    page.wait_for_timeout(200)
    page.evaluate("document.querySelector('#screen-levels [data-go=home]').click()")
    page.wait_for_timeout(200)

    # Slangetje: a random counting round for the youngest, played to the end
    page.click("#tile-slang")
    page.wait_for_timeout(200)
    choose(page, ".slang-grid .random-btn >> nth=0")
    page.wait_for_function("window.__bubbels.slang.state() && String(window.__bubbels.slang.state().id).startsWith('r-count-tiny')", timeout=8000)
    dismiss()
    page.screenshot(path=str(SHOTS / "random-slang.png"))
    slang_round(page, "random", problems)
    page.wait_for_timeout(1100)
    if page.evaluate("window.__bubbels.slang.randomSolved()").get("count-tiny") != 1:
        problems.append(f"random: Slangetje count {page.evaluate('window.__bubbels.slang.randomSolved()')}")
    if errors:
        problems.append(f"random: page errors: {errors}")
    ctx.close()


CARD_FIT_JS = """() => [...document.querySelectorAll('.screen.active .random-btn')].map((b) => {
  const r = b.getBoundingClientRect();
  const bad = [...b.children].filter((c) => {
    if (!c.getClientRects().length) return false; // not drawn (the padlock inside the fold)
    const q = c.getBoundingClientRect();
    return q.left < r.left - 0.5 || q.right > r.right + 0.5 || q.top < r.top - 0.5 || q.bottom > r.bottom + 0.5;
  }).map((c) => c.className.baseVal ?? c.className);
  return { drawn: b.getClientRects().length > 0 && r.width > 0, over: b.scrollWidth > b.clientWidth + 1, bad, right: r.right, vw: innerWidth };
})"""


def play_kleuren(page, name, say, problems):
    """Kleurplaten: a locked page offers only OK on the web; colour the free sun by tapping (a real
    tap on the face, the rays by event), undo once, finish it, find it under "my pictures", and
    check it is still there after a reload."""
    page.click("#tile-kleuren")
    page.wait_for_timeout(250)
    if page.inner_text("#tile-kleuren .tile-name").strip() != say["kleurTile"]:
        problems.append(f"{name}: colouring tile says {page.inner_text('#tile-kleuren .tile-name')!r}")
    unfold(page)
    choose(page, "#kleur-list .kleur-card.locked >> nth=0")
    page.wait_for_timeout(200)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != [say["ok"]]:
        problems.append(f"{name}: locked colouring page offers {labels}")
    page.click(f"#ov-buttons button >> text={say['ok']}")
    choose(page, "#kleur-list .kleur-card[data-page='p:zon']")
    page.wait_for_timeout(300)
    if not page.is_disabled("#kleur-done") or not page.is_disabled("#kleur-undo"):
        problems.append(f"{name}: on a blank page Done and Undo should be off")
    page.click("#kleur-palette .swatch[data-c='2']")
    face = page.locator("#kleur-page path[data-r='face']").bounding_box()
    page.mouse.click(face["x"] + face["width"] / 2, face["y"] + face["height"] * 0.8)  # below the smile
    page.wait_for_timeout(150)
    st = page.evaluate("window.__bubbels.kleur.state()")
    if st["fills"].get("face") != 2:
        problems.append(f"{name}: tapping the sun's face did not colour it ({st['fills']})")
    if page.is_disabled("#kleur-undo") or page.is_disabled("#kleur-done"):
        problems.append(f"{name}: after one tap Undo and Done should be on")
    page.click("#kleur-undo")
    if page.evaluate("Object.keys(window.__bubbels.kleur.state().fills).length") != 0 or not page.is_disabled("#kleur-done"):
        problems.append(f"{name}: undo after one tap did not take it back")
    page.mouse.click(face["x"] + face["width"] / 2, face["y"] + face["height"] * 0.8)
    page.click("#kleur-palette .swatch[data-c='1']")
    for i in range(8):
        page.evaluate(f"document.querySelector(\"#kleur-page path[data-r='ray{i}']\").dispatchEvent(new MouseEvent('click', {{bubbles: true}}))")
    page.click("#kleur-palette .swatch[data-c='0']")
    page.evaluate("document.querySelector(\"#kleur-page path[data-r='ray0']\").dispatchEvent(new MouseEvent('click', {bubbles: true}))")
    page.click("#kleur-undo")
    st = page.evaluate("window.__bubbels.kleur.state()")
    if st["fills"].get("ray0") != 1 or len(st["fills"]) != 9:
        problems.append(f"{name}: colouring or undo went wrong: {st['fills']}")
    # start over (it asks first), then undo brings every colour back
    page.click("#kleur-restart")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_selector("#overlay", state="hidden")
    if page.evaluate("Object.keys(window.__bubbels.kleur.state().fills).length") != 0 or page.is_disabled("#kleur-undo"):
        problems.append(f"{name}: start over left colours or Undo off")
    page.click("#kleur-undo")
    if page.evaluate("window.__bubbels.kleur.state().fills") != st["fills"]:
        problems.append(f"{name}: undo after start over did not bring the colours back")
    if page.get_attribute("#kleur-page path[data-r='ray3']", "fill").lower() != "#ff8a3d":
        problems.append(f"{name}: a coloured ray is not drawn in its colour")
    page.screenshot(path=str(SHOTS / f"{name}-k1-sun.png"))
    page.click("#kleur-done")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    if page.inner_text("#ov-title").strip() != say["lovely"]:
        problems.append(f"{name}: the done card says {page.inner_text('#ov-title')!r}")
    page.screenshot(path=str(SHOTS / f"{name}-k2-done.png"))
    page.click("#ov-buttons button >> nth=-1")  # back to the list
    page.wait_for_timeout(250)
    heads = page.locator("#kleur-list h3 .menu-head-name").all_inner_texts()
    if not heads or heads[0] != say["mine"]:
        problems.append(f"{name}: no 'my pictures' section first: {heads}")
    if page.locator("#kleur-list .kleur-mine .kleur-card[data-page='p:zon'] .kleur-badge.check").count() != 1:
        problems.append(f"{name}: the finished sun is not under my pictures with a check")
    page.screenshot(path=str(SHOTS / f"{name}-k3-mine.png"))
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    art = page.evaluate("window.__bubbels.kleur.art()")
    if not art.get("p:zon", {}).get("done") or len(art["p:zon"]["f"]) != 9:
        problems.append(f"{name}: the sun was not kept after a reload: {art.get('p:zon')}")


def teken_drag(page, pts):
    """A real drag with the mouse over the drawing page; pts are fractions of the page."""
    box = page.locator("#teken-canvas").bounding_box()
    at = lambda fx, fy: (box["x"] + box["width"] * fx, box["y"] + box["height"] * fy)
    page.mouse.move(*at(*pts[0]))
    page.mouse.down()
    for a, b in zip(pts, pts[1:]):
        for i in range(1, 9):
            page.mouse.move(*at(a[0] + (b[0] - a[0]) * i / 8, a[1] + (b[1] - a[1]) * i / 8))
    page.mouse.up()
    page.wait_for_timeout(80)


def is_white(rgb):
    return all(c > 245 for c in rgb)


def play_tekenen(page, name, say, problems):
    """Tekenen: draw a real stroke, undo it, mirror mode and stamps are locked on the web (only OK),
    finish a drawing, find it under "my drawings", and check it is still there after a reload."""
    if page.inner_text("#tile-tekenen .tile-name").strip() != say["tekenTile"]:
        problems.append(f"{name}: drawing tile says {page.inner_text('#tile-tekenen .tile-name')!r}")
    page.click("#tile-tekenen")
    page.wait_for_timeout(250)
    if page.inner_text("#screen-tekenen-list h2").strip() != say["drawings"]:
        problems.append(f"{name}: the drawing list is called {page.inner_text('#screen-tekenen-list h2')!r}")
    page.click("#teken-list .teken-new")
    page.wait_for_timeout(300)
    if not page.is_disabled("#teken-done") or not page.is_disabled("#teken-undo"):
        problems.append(f"{name}: on a blank page Done and Undo should be off")
    page.click("#teken-palette .swatch[data-c='0']")
    teken_drag(page, [(0.2, 0.3), (0.5, 0.3), (0.6, 0.5)])
    st = page.evaluate("window.__bubbels.teken.state()")
    if st["items"] != 1 or is_white(page.evaluate("window.__bubbels.teken.pixel(0.35, 0.3)")):
        problems.append(f"{name}: a drag did not draw a stroke ({st}, {page.evaluate('window.__bubbels.teken.pixel(0.35, 0.3)')})")
    if page.is_disabled("#teken-undo") or page.is_disabled("#teken-done"):
        problems.append(f"{name}: after a stroke Undo and Done should be on")
    page.click("#teken-undo")
    page.wait_for_timeout(50)
    if page.evaluate("window.__bubbels.teken.state().items") != 0 or not is_white(page.evaluate("window.__bubbels.teken.pixel(0.35, 0.3)")):
        problems.append(f"{name}: undo did not take the stroke back")
    # mirror mode and stamps are the full version: on the web they offer only OK
    for sel in ("#teken-mirror", "#teken-stamp"):
        if page.locator(f"{sel} .kleur-badge.lock").count() != 1:
            problems.append(f"{name}: {sel} shows no lock on the web")
        page.click(sel)
        page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != [say["ok"]]:
            problems.append(f"{name}: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_selector("#overlay", state="hidden")
        st = page.evaluate("window.__bubbels.teken.state()")
        if st["mirror"] or st["tray"] or st["tool"] == "stamp":
            problems.append(f"{name}: a locked tool opened on the web: {st}")
    page.click("#teken-palette .swatch[data-c='7']")
    page.click("#teken-stage .teken-size[data-z='2']")
    teken_drag(page, [(0.3, 0.7), (0.5, 0.55), (0.7, 0.7)])
    page.click("#teken-palette .swatch[data-c='4']")
    teken_drag(page, [(0.5, 0.15), (0.5, 0.45)])
    if page.evaluate("window.__bubbels.teken.state().items") != 2:
        problems.append(f"{name}: expected 2 strokes, got {page.evaluate('window.__bubbels.teken.state()')}")
    page.screenshot(path=str(SHOTS / f"{name}-t1-draw.png"))
    page.click("#teken-done")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=8000)  # after the sparkle; slow on a busy host
    if page.inner_text("#ov-title").strip() != say["lovely"]:
        problems.append(f"{name}: the drawing done card says {page.inner_text('#ov-title')!r}")
    page.screenshot(path=str(SHOTS / f"{name}-t2-done.png"))
    page.click("#ov-buttons button >> nth=-1")  # my drawings
    page.wait_for_timeout(250)
    if page.locator("#teken-list .teken-card").count() != 1:
        problems.append(f"{name}: my drawings shows {page.locator('#teken-list .teken-card').count()} drawings")
    page.screenshot(path=str(SHOTS / f"{name}-t3-mine.png"))
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    kept = page.evaluate("window.__bubbels.teken.drawings()")
    if len(kept) != 1:
        problems.append(f"{name}: after a reload {len(kept)} drawings are kept")
    page.click("#tile-tekenen")
    page.wait_for_timeout(250)
    page.click("#teken-list .teken-card >> nth=0")
    page.wait_for_timeout(300)
    st = page.evaluate("window.__bubbels.teken.state()")
    if st["items"] != 2 or not st["kept"] or is_white(page.evaluate("window.__bubbels.teken.pixel(0.5, 0.3)")):
        problems.append(f"{name}: the drawing did not come back after a reload: {st}")
    if not page.is_disabled("#teken-undo"):
        problems.append(f"{name}: undo can go back past the drawing as it was opened")
    # clear the page, let the autosave pass, undo: the drawing is back and stays kept
    page.click("#teken-clear")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(900)
    if page.evaluate("window.__bubbels.teken.state().items") != 0 or len(page.evaluate("window.__bubbels.teken.drawings()")) != 1:
        problems.append(f"{name}: clear emptied the page wrongly or the autosave deleted the drawing")
    page.click("#teken-undo")
    page.wait_for_timeout(900)
    st = page.evaluate("window.__bubbels.teken.state()")
    if st["items"] != 2 or not st["kept"] or st["lastSave"] != "saved":
        problems.append(f"{name}: undo after clear did not bring the drawing back for good: {st}")
    page.click("#teken-back")
    page.wait_for_timeout(150)
    # two more drawings fill the free album; the fourth "+" offers the full version first
    for n in range(2):
        page.click("#teken-list .teken-new")
        page.wait_for_timeout(200)
        page.evaluate(f"window.__bubbels.teken.stroke([[0.2, {0.3 + n * 0.2}], [0.8, {0.3 + n * 0.2}]])")
        page.click("#teken-back")
        page.wait_for_timeout(200)
    if page.locator("#teken-list .teken-card").count() != 3 or page.locator("#teken-list .teken-new .kleur-badge.lock").count() != 1:
        problems.append(f"{name}: after 3 drawings the album should be full and the new card locked")
    page.click("#teken-list .teken-new")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != [say["ok"]] or page.evaluate("document.querySelector('#screen-tekenen').classList.contains('active')"):
        problems.append(f"{name}: a 4th drawing on the web offers {labels} or opened the page")
    page.screenshot(path=str(SHOTS / f"{name}-t4-full.png"))
    page.click("#ov-buttons button")
    page.wait_for_selector("#overlay", state="hidden")
    page.click("#screen-tekenen-list [data-go='home']")
    page.wait_for_timeout(150)


def tekenen_fits(browser, base, problems):
    """Tekenen in the full version on small and sideways phones: the page, palette and tools fit
    (no sideways scroll), mirror mode with 8 lines makes 16 copies of a stroke, and a stamp lands."""
    for w, h in ((320, 568), (844, 390), (568, 320)):
        ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"tekenen {w}x{h}"
        page.click("#tile-tekenen")
        page.wait_for_timeout(250)
        page.click("#teken-list .teken-new")
        page.wait_for_timeout(300)
        if page.locator("#teken-stage .kleur-badge.lock").count():
            problems.append(f"{label}: locks are shown in the full version")
        page.click("#teken-mirror")
        page.wait_for_selector("#teken-tray:not([hidden])")
        page.click("#teken-tray button[data-n='8']")
        st = page.evaluate("window.__bubbels.teken.state()")
        if st["mirror"] != 8 or st["copies"] != 16 or st["tray"]:
            problems.append(f"{label}: mirror mode did not switch to 8 lines: {st}")
        if page.locator("#teken-guides line").count() != 8:
            problems.append(f"{label}: {page.locator('#teken-guides line').count()} guide lines for 8 mirror lines")
        page.click("#teken-palette .swatch[data-c='8']")
        teken_drag(page, [(0.3, 0.25), (0.4, 0.2)])
        # mirrored, upside down, and turned by 45 degrees (a copy only 8 lines make, not 6)
        for fx, fy in ((0.35, 0.225), (0.65, 0.225), (0.35, 0.775), (0.65, 0.775), (0.588, 0.1995)):
            if is_white(page.evaluate(f"window.__bubbels.teken.pixel({fx}, {fy})")):
                problems.append(f"{label}: no mirrored copy at {fx}, {fy}")
        page.screenshot(path=str(SHOTS / f"teken-8lines-{w}x{h}.png"))
        page.click("#teken-undo")
        page.click("#teken-mirror")
        page.click("#teken-tray button[data-n='6']")
        teken_drag(page, [(0.3, 0.25), (0.4, 0.2)])
        if page.evaluate("window.__bubbels.teken.state().copies") != 12:
            problems.append(f"{label}: 6 lines do not make 12 copies")
        if not is_white(page.evaluate("window.__bubbels.teken.pixel(0.588, 0.1995)")) or is_white(page.evaluate("window.__bubbels.teken.pixel(0.663, 0.2326)")):
            problems.append(f"{label}: 6 lines drew a 45-degree copy, or no 60-degree one")
        page.click("#teken-stamp")
        page.wait_for_selector("#teken-tray:not([hidden])")
        page.screenshot(path=str(SHOTS / f"teken-stamps-{w}x{h}.png"))
        small = page.evaluate("""() => [...document.querySelectorAll('#teken-palette .swatch, #teken-stage .tool')]
          .map((b) => b.getBoundingClientRect()).filter((r) => r.width && (r.width < 43.5 || r.height < 43.5)).length""")
        if small:  # upright too: 6 colours a row where 8 of 44 px do not fit
            problems.append(f"{label}: {small} colours or tools are smaller than 44 px")
        page.click("#teken-tray button[data-stamp='puppy']")
        page.click("#teken-mirror")
        page.click("#teken-tray button[data-n='0']")
        box = page.locator("#teken-canvas").bounding_box()
        page.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5)
        st = page.evaluate("window.__bubbels.teken.state()")
        if st["items"] != 2 or st["tool"] != "stamp" or st["stamp"] != "puppy":
            problems.append(f"{label}: the puppy stamp did not land: {st}")
        for sel in ("#teken-page", "#teken-palette", "#teken-done", "#teken-back", "#teken-mirror", "#teken-stamp", "#teken-undo"):
            r = page.locator(sel).bounding_box()
            if r is None or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"{label}: {sel} off screen: {r}")
        size = page.locator("#teken-page").bounding_box()["width"]
        if size < min(w, h) * 0.5:
            problems.append(f"{label}: the page is only {size} px")
        if page.evaluate("document.documentElement.scrollWidth") > w + 1:
            problems.append(f"{label}: the page scrolls sideways")
        page.screenshot(path=str(SHOTS / f"teken-mandala-{w}x{h}.png"))
        if errors:
            problems.append(f"{label}: page errors: {errors}")
        ctx.close()


def tekenen_locked_four(browser, base, problems):
    """Review of PR #26 (B2): a locked device with 4 drawings (moved in from another device) clears
    one, waits for the autosave, undoes: after a reload all 4 drawings are still there."""
    save = {"version": 1, "games": {"tekenen": {"drawings": {f"k{i}": {"s": "s" + "ABCD"[i] + "BA" + "IAIA" + "QAQA", "t": 1000 + i} for i in range(4)}}},
            "settings": {"muted": True, "lang": "nl"}, "purchase": {"owned": False}}
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844})
    ctx.add_init_script(seeded(save))
    page = ctx.new_page()
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-tekenen")
    page.wait_for_timeout(250)
    if page.locator("#teken-list .teken-card").count() != 4:
        problems.append(f"tekenen 4 drawings: the list shows {page.locator('#teken-list .teken-card').count()}")
    page.click("#teken-list .teken-card[data-id='k1']")
    page.wait_for_timeout(250)
    page.click("#teken-clear")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(900)
    page.click("#teken-undo")
    page.wait_for_timeout(900)
    page.click("#teken-back")
    page.wait_for_timeout(200)
    if page.locator("#overlay:not([hidden])").count():
        problems.append(f"tekenen 4 drawings: leaving asked {page.inner_text('#ov-title')!r}")
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    kept = page.evaluate("window.__bubbels.teken.drawings()")
    if sorted(kept) != ["k0", "k1", "k2", "k3"]:
        problems.append(f"tekenen 4 drawings: after clear, undo and a reload only {sorted(kept)} are kept")
    ctx.close()


def touch_context(browser, base, w, h, lang="nl", save=None, owned=False):
    ctx = browser.new_context(bypass_csp=True, locale={"nl": "nl-NL", "en": "en-GB"}[lang], viewport={"width": w, "height": h},
                              device_scale_factor=2, is_mobile=True, has_touch=True)
    if owned:
        ctx.add_init_script(OWNED_APP)
    if save:
        ctx.add_init_script(seeded(save))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    return ctx, page, errors


def tekenen_play(browser, base, problems):
    """The main Tekenen walk (play_tekenen) on its own, for `tests/smoke.py tekenen`."""
    ctx, page, errors = touch_context(browser, base, 390, 844)
    play_tekenen(page, "phone", TEXT["nl"], problems)
    if errors:
        problems.append(f"tekenen: page errors {errors[:2]}")
    ctx.close()


def kleuren_play(browser, base, problems):
    """The main Kleurplaten walk (play_kleuren) on its own, for `tests/smoke.py kleuren`."""
    ctx, page, errors = touch_context(browser, base, 390, 844)
    play_kleuren(page, "phone", TEXT["nl"], problems)
    if errors:
        problems.append(f"kleuren: page errors {errors[:2]}")
    ctx.close()


def trash_checks(page, label, w, h, problems, sel):
    """Every bin in the list: 48 px or more, on screen, no sideways scroll, never over its card's
    middle third (that stays for opening the picture) and never over another card or bin."""
    got = page.evaluate(f"""() => {{
      const box = (el) => {{ const r = el.getBoundingClientRect(); return {{ x: r.x, y: r.y, w: r.width, h: r.height }}; }};
      const bins = [...document.querySelectorAll({json.dumps(sel)})];
      return bins.map((b) => {{
        const card = b.parentElement.firstElementChild;
        const grid = b.closest('.level-grid');
        const others = [...grid.querySelectorAll('.kleur-card, .trash-btn')].filter((el) => el !== card && el !== b && el.offsetParent);
        return {{ bin: box(b), card: box(card), others: others.map(box) }};
      }});
    }}""")
    if not got:
        problems.append(f"{label}: no trash buttons")
    hit = lambda a, b: a["x"] < b["x"] + b["w"] - 0.5 and b["x"] < a["x"] + a["w"] - 0.5 and a["y"] < b["y"] + b["h"] - 0.5 and b["y"] < a["y"] + a["h"] - 0.5
    for g in got:
        r, c = g["bin"], g["card"]
        if r["w"] < 47.5 or r["h"] < 47.5:
            problems.append(f"{label}: a trash button is {r['w']:.0f}x{r['h']:.0f} px")
        if r["x"] < -0.5 or r["x"] + r["w"] > w + 0.5:
            problems.append(f"{label}: a trash button sticks out sideways: {r}")
        middle = {"x": c["x"] + c["w"] / 3, "y": c["y"] + c["h"] / 3, "w": c["w"] / 3, "h": c["h"] / 3}
        if hit(r, middle):
            problems.append(f"{label}: a bin {r} reaches the middle third of its {c['w']:.0f} px card {c}")
        for o in g["others"]:
            if hit(r, o):
                problems.append(f"{label}: a bin {r} lies over another card or bin {o}")
    if page.evaluate("document.documentElement.scrollWidth") > w + 1:
        problems.append(f"{label}: the list scrolls sideways")


def tap_card_middle(page, label, card_sel, opened, back_sel, listed, problems):
    """A real tap on a card's centre and on the corner of its middle third nearest the bin opens the
    picture, never the throw-away card."""
    for fx, fy in ((0.5, 0.5), (0.66, 0.66)):
        c = page.locator(card_sel).bounding_box()
        page.touchscreen.tap(c["x"] + c["width"] * fx, c["y"] + c["height"] * fy)
        page.wait_for_timeout(350)
        if page.locator("#overlay:not([hidden])").count() or not page.locator(f"{opened}.active").count():
            problems.append(f"{label}: a tap at {fx}, {fy} of the card did not open it (card: {page.locator('#overlay:not([hidden])').count()})")
            if page.locator("#overlay:not([hidden])").count():
                page.locator("#ov-buttons .throw-no").tap()
                page.wait_for_selector("#overlay", state="hidden")
            continue
        page.locator(back_sel).tap()
        page.wait_for_selector(f"{listed}.active")
        page.wait_for_timeout(250)


def throw_card_checks(page, label, say_title, say_yes, say_no, problems, art_sel):
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    page.wait_for_timeout(450)  # the card pops in (scaled); measure it once it stands
    title = page.inner_text("#ov-title").strip()
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if title != say_title or labels != [say_no, say_yes]:
        problems.append(f"{label}: the throw-away card says {title!r} {labels}")
    if page.locator(f"#ov-art {art_sel}").count() != 1:
        problems.append(f"{label}: the throw-away card shows no picture")
    if not page.evaluate("document.activeElement?.classList.contains('throw-no')"):
        problems.append(f"{label}: the focus is not on {say_no}: {page.evaluate('document.activeElement?.className')}")
    for b in page.locator("#ov-buttons button").all():
        r = b.bounding_box()
        if r is None or r["height"] < 48 or r["width"] < 120:
            problems.append(f"{label}: a Ja/Nee button is small: {r}")
    # a second tap where any bin is never lands on Ja
    yes = page.locator("#ov-buttons .throw-yes").bounding_box()
    for r in page.evaluate("[...document.querySelectorAll('.screen.active .trash-btn')].map((b) => { const r = b.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; })"):
        if r["x"] < yes["x"] + yes["width"] and yes["x"] < r["x"] + r["w"] and r["y"] < yes["y"] + yes["height"] and yes["y"] < r["y"] + r["h"]:
            problems.append(f"{label}: {say_yes} {yes} lies under a bin {r}")


def teken_draw_new(page, pts):
    """A new drawing by real taps and a drag, then back to "my drawings"."""
    page.locator("#teken-list .teken-new").tap()
    page.wait_for_selector("#screen-tekenen.active")
    page.wait_for_timeout(250)
    teken_drag(page, pts)
    page.locator("#teken-back").tap()
    page.wait_for_selector("#screen-tekenen-list.active")
    page.wait_for_timeout(200)


def teken_ids(page):
    """The kept drawings' ids, oldest first."""
    return page.evaluate("Object.entries(window.__bubbels.teken.drawings()).sort((a, b) => a[1].t - b[1].t).map(([k]) => k)")


def teken_bin(page, key):
    return page.locator(f"#teken-list .keep-item:has(.teken-card[data-id='{key}']) .trash-btn")


def tekenen_delete(browser, base, problems):
    """Throwing a drawing away (Mark, 24 Nov 2026): two drawings made by real input, the bin on
    one asks "Weggooien?" with its picture; a double tap never deletes, Nee keeps it, Ja throws it
    away; after a reload it is gone and the other stays. At the free limit (3) a bin frees a place:
    the "+" opens again and a new drawing is kept. Then the list and card at 844x390 and in English."""
    label = "tekenen delete 390x844"
    ctx, page, errors = touch_context(browser, base, 390, 844)
    page.locator("#tile-tekenen").tap()
    page.wait_for_selector("#screen-tekenen-list.active")
    teken_draw_new(page, [(0.2, 0.3), (0.8, 0.3)])
    teken_draw_new(page, [(0.5, 0.2), (0.5, 0.8)])
    ids = teken_ids(page)
    if len(ids) != 2 or page.locator("#teken-list .teken-card").count() != 2 or page.locator("#teken-list .trash-btn").count() != 2:
        problems.append(f"{label}: expected 2 drawings with a bin each: {ids}, {page.locator('#teken-list .trash-btn').count()} bins")
        ctx.close()
        return
    old, new = ids
    trash_checks(page, label, 390, 844, problems, "#teken-list .trash-btn")
    page.wait_for_timeout(200)  # the thumbnails are drawn one at a time
    page.screenshot(path=str(SHOTS / "teken-delete-list-390x844.png"))
    # a double tap on the bin (the second tap lands on "Ja" at once) throws nothing away
    page.evaluate(f"""() => {{ document.querySelector("#teken-list .keep-item:has(.teken-card[data-id='{old}']) .trash-btn").click();
      document.querySelector('#ov-buttons .throw-yes').click(); }}""")
    if len(teken_ids(page)) != 2 or page.locator("#overlay[hidden]").count():
        problems.append(f"{label}: a double tap on the bin threw a drawing away or closed the card")
    page.locator("#ov-buttons .throw-no").tap()
    page.wait_for_selector("#overlay", state="hidden")
    # Nee keeps it
    teken_bin(page, old).tap()
    throw_card_checks(page, label, "Weggooien?", "Ja", "Nee", problems, "img.ov-teken")
    page.wait_for_timeout(450)
    page.screenshot(path=str(SHOTS / "teken-delete-confirm-390x844.png"))
    page.locator("#ov-buttons button", has_text="Nee").tap()
    page.wait_for_selector("#overlay", state="hidden")
    if teken_ids(page) != [old, new] or page.locator("#teken-list .teken-card").count() != 2:
        problems.append(f"{label}: Nee did not keep the drawing: {teken_ids(page)}")
    # Ja throws it away
    teken_bin(page, old).tap()
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    page.wait_for_timeout(450)
    page.locator("#ov-buttons button", has_text="Ja").tap()
    page.wait_for_selector("#overlay", state="hidden")
    page.wait_for_timeout(900)  # longer than the autosave's pause
    cards = page.evaluate("[...document.querySelectorAll('#teken-list .teken-card')].map((b) => b.dataset.id)")
    if teken_ids(page) != [new] or cards != [new]:
        problems.append(f"{label}: Ja did not throw the drawing away: kept {teken_ids(page)}, list {cards}")
    if not page.evaluate(f"window.__bubbels.teken.raw()['{old}']?.gone === true"):
        problems.append(f"{label}: no 'deleted' marker for the thrown-away drawing")
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    if teken_ids(page) != [new]:
        problems.append(f"{label}: after a reload the drawings are {teken_ids(page)}")
    page.locator("#tile-tekenen").tap()
    page.wait_for_selector("#screen-tekenen-list.active")
    cards = page.evaluate("[...document.querySelectorAll('#teken-list .teken-card')].map((b) => b.dataset.id)")
    if cards != [new]:
        problems.append(f"{label}: after a reload the list shows {cards}")
    # the free limit: 3 drawings lock "+", a bin frees a place, a new one is kept
    teken_draw_new(page, [(0.2, 0.6), (0.8, 0.6)])
    teken_draw_new(page, [(0.2, 0.8), (0.8, 0.2)])
    ids = teken_ids(page)
    if len(ids) != 3 or page.locator("#teken-list .teken-new .kleur-badge.lock").count() != 1:
        problems.append(f"{label}: 3 drawings should fill the free album: {ids}")
    gone = ids[1]
    teken_bin(page, gone).tap()
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    page.wait_for_timeout(450)
    page.locator("#ov-buttons .throw-yes").tap()
    page.wait_for_selector("#overlay", state="hidden")
    if len(teken_ids(page)) != 2 or page.locator("#teken-list .teken-new.full, #teken-list .teken-new .kleur-badge.lock").count():
        problems.append(f"{label}: after throwing one away the '+' is still locked ({teken_ids(page)})")
    teken_draw_new(page, [(0.3, 0.3), (0.7, 0.7)])
    if page.locator("#overlay:not([hidden])").count():
        problems.append(f"{label}: the new drawing after a delete asked {page.inner_text('#ov-title')!r}")
    ids = teken_ids(page)
    if len(ids) != 3 or gone in ids or page.evaluate("window.__bubbels.teken.state().lastSave") != "saved":
        problems.append(f"{label}: the 4th drawing after a delete was not kept: {ids}")
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    after = teken_ids(page)
    if after != ids:
        problems.append(f"{label}: after a reload {after}, expected {ids}")
    if errors:
        problems.append(f"{label}: page errors {errors[:2]}")
    ctx.close()

    # sideways, and the card in English
    two = {"version": 1, "games": {"tekenen": {"drawings": {f"k{i}": {"s": "s" + "ABCD"[i] + "BA" + "IAIA" + "QAQA", "t": 1000 + i} for i in range(2)}}},
           "settings": {"muted": True}, "purchase": {"owned": False}}
    for w, h, lang in ((320, 568, "nl"), (844, 390, "nl"), (390, 844, "en")):
        label = f"tekenen delete {w}x{h} {lang}"
        ctx, page, errors = touch_context(browser, base, w, h, lang=lang, save=two)
        page.locator("#tile-tekenen").tap()
        page.wait_for_selector("#screen-tekenen-list.active")
        page.wait_for_timeout(300)
        trash_checks(page, label, w, h, problems, "#teken-list .trash-btn")
        name = page.get_attribute("#teken-list .keep-item:has([data-id='k1']) .trash-btn", "aria-label")
        want = {"nl": "Tekening 2 weggooien", "en": "Throw away drawing 2"}[lang]
        if name != want:
            problems.append(f"{label}: the bin is called {name!r}")
        if lang == "nl":
            page.screenshot(path=str(SHOTS / f"teken-delete-list-{w}x{h}.png"))
        tap_card_middle(page, label, "#teken-list .teken-card[data-id='k1']", "#screen-tekenen", "#teken-back", "#screen-tekenen-list", problems)
        if teken_ids(page) != ["k0", "k1"]:
            problems.append(f"{label}: opening by the card's middle changed the album: {teken_ids(page)}")
        teken_bin(page, "k1").tap()
        say = {"nl": ("Weggooien?", "Ja", "Nee"), "en": ("Throw it away?", "Yes", "No")}[lang]
        throw_card_checks(page, label, *say, problems, "img.ov-teken")
        for b in page.locator("#ov-buttons button").all():
            r = b.bounding_box()
            if r["y"] < 0 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"{label}: a Ja/Nee button is off screen: {r}")
        page.wait_for_timeout(450)
        if lang == "nl":
            page.screenshot(path=str(SHOTS / f"teken-delete-confirm-{w}x{h}.png"))
        page.locator("#ov-buttons .throw-yes").tap()
        page.wait_for_selector("#overlay", state="hidden")
        if teken_ids(page) != ["k0"]:
            problems.append(f"{label}: Ja kept {teken_ids(page)}")
        if errors:
            problems.append(f"{label}: page errors {errors[:2]}")
        ctx.close()


def kleuren_delete(browser, base, problems):
    """Throwing a page away in "my pictures": the bin asks "Weggooien?" with the page, Nee keeps it,
    Ja throws its colours away (the sun stays in Pictures, blank); after a reload it is gone and
    the house stays. A locked page in "my pictures" (a new mandala on the web) has no bin. The
    last one thrown away takes the "my pictures" section with it."""
    label = "kleuren delete 390x844"
    save = {"version": 1, "games": {"kleuren": {"art": {
        "p:zon": {"f": {"face": 2, "ray0": 1}, "t": 3000, "done": True},
        "p:huis": {"f": {"roof": 0, "wall": 6}, "t": 2000},
        "m:m1:5": {"f": {"c0": 3}, "t": 1000}}}}, "settings": {"muted": True}, "purchase": {"owned": False}}
    ctx, page, errors = touch_context(browser, base, 390, 844, save=save)
    page.locator("#tile-kleuren").tap()
    page.wait_for_selector("#screen-kleuren-list.active")
    page.wait_for_timeout(200)
    mine = lambda: page.evaluate("[...document.querySelectorAll('#kleur-list .kleur-mine .kleur-card:not(.locked)')].map((b) => b.dataset.page)")
    if mine() != ["p:zon", "p:huis"] or page.locator("#kleur-list .kleur-mine .trash-btn").count() != 2:
        problems.append(f"{label}: my pictures shows {mine()} with {page.locator('#kleur-list .kleur-mine .trash-btn').count()} bins")
    if page.locator("#kleur-list .trash-btn").count() != 2:
        problems.append(f"{label}: bins outside my pictures, or on the locked mandala")
    trash_checks(page, label, 390, 844, problems, "#kleur-list .trash-btn")
    page.screenshot(path=str(SHOTS / "kleur-delete-list-390x844.png"))
    bin_ = lambda key: page.locator(f"#kleur-list .kleur-mine .keep-item:has([data-page='{key}']) .trash-btn")
    bin_("p:zon").tap()
    throw_card_checks(page, label, "Weggooien?", "Ja", "Nee", problems, "svg.ov-kleur")
    page.wait_for_timeout(450)
    page.screenshot(path=str(SHOTS / "kleur-delete-confirm-390x844.png"))
    page.locator("#ov-buttons .throw-no").tap()
    page.wait_for_selector("#overlay", state="hidden")
    if mine() != ["p:zon", "p:huis"]:
        problems.append(f"{label}: Nee did not keep the sun: {mine()}")
    bin_("p:zon").tap()
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    page.wait_for_timeout(450)
    page.locator("#ov-buttons .throw-yes").tap()
    page.wait_for_selector("#overlay", state="hidden")
    page.wait_for_timeout(600)
    art = page.evaluate("window.__bubbels.kleur.art()")
    if mine() != ["p:huis"] or "p:zon" in art or "p:huis" not in art:
        problems.append(f"{label}: Ja did not throw the sun away: {mine()}, {sorted(art)}")
    if page.locator("#kleur-list .kleur-card[data-page='p:zon']").count() != 1 or page.locator("#kleur-list .kleur-card[data-page='p:zon'] .kleur-badge.check").count():
        problems.append(f"{label}: the sun is not back in Pictures as a blank page")
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    art = page.evaluate("window.__bubbels.kleur.art()")
    if "p:zon" in art or "p:huis" not in art:
        problems.append(f"{label}: after a reload the pages are {sorted(art)}")
    page.locator("#tile-kleuren").tap()
    page.wait_for_selector("#screen-kleuren-list.active")
    page.wait_for_timeout(200)
    bin_("p:huis").tap()
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
    page.wait_for_timeout(450)
    page.locator("#ov-buttons .throw-yes").tap()
    page.wait_for_selector("#overlay", state="hidden")
    art = page.evaluate("window.__bubbels.kleur.art()")
    if page.locator("#kleur-list .kleur-mine .keep-item").count() or sorted(art) != ["m:m1:5"]:
        problems.append(f"{label}: after throwing the house away my pictures shows {mine()}, kept {sorted(art)}")
    if errors:
        problems.append(f"{label}: page errors {errors[:2]}")
    ctx.close()

    # a small phone and sideways: the bins clear of the middle and of Ja, the card's middle opens it
    for w, h in ((320, 568), (844, 390)):
        label = f"kleuren delete {w}x{h}"
        ctx, page, errors = touch_context(browser, base, w, h, save=save)
        page.locator("#tile-kleuren").tap()
        page.wait_for_selector("#screen-kleuren-list.active")
        page.wait_for_timeout(300)
        trash_checks(page, label, w, h, problems, "#kleur-list .trash-btn")
        page.screenshot(path=str(SHOTS / f"kleur-delete-list-{w}x{h}.png"))
        tap_card_middle(page, label, "#kleur-list .kleur-mine .kleur-card[data-page='p:huis']", "#screen-kleuren", "#kleur-back", "#screen-kleuren-list", problems)
        page.locator("#kleur-list .kleur-mine .keep-item:has([data-page='p:huis']) .trash-btn").tap()
        throw_card_checks(page, label, "Weggooien?", "Ja", "Nee", problems, "svg.ov-kleur")
        page.screenshot(path=str(SHOTS / f"kleur-delete-confirm-{w}x{h}.png"))
        page.locator("#ov-buttons .throw-no").tap()
        page.wait_for_selector("#overlay", state="hidden")
        if sorted(page.evaluate("window.__bubbels.kleur.art()")) != ["m:m1:5", "p:huis", "p:zon"]:
            problems.append(f"{label}: opening or Nee changed the pages")
        if errors:
            problems.append(f"{label}: page errors {errors[:2]}")
        ctx.close()


def kleuren_fits(browser, base, problems):
    """Kleurplaten in the full version on small and sideways phones: a new mandala and a picture
    fit (page, palette and the done button on screen, no sideways scroll), and mirroring colours
    every copy of a shape at once."""
    for w, h in ((320, 568), (568, 320), (844, 390)):
        ctx = browser.new_context(bypass_csp=True, locale="en-GB", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        page.click("#tile-kleuren")
        page.wait_for_timeout(250)
        label = f"kleuren {w}x{h}"
        new = page.locator("#kleur-list .random-btn:not(.locked)")
        if new.count() != 2:
            problems.append(f"{label}: expected 2 open 'new mandala' cards, got {new.count()}")
        new.nth(1).click()
        page.wait_for_timeout(400)
        st = page.evaluate("window.__bubbels.kleur.state()")
        if st["kind"] != "mandala" or not st["key"].startswith("m:m2:"):
            problems.append(f"{label}: 'new mandala' opened {st['key']}")
        page.evaluate("window.__bubbels.kleur.mirror(true)")
        page.click("#kleur-palette .swatch[data-c='7']")
        shape = next(r for r in st["regions"] if r.startswith("b0"))
        group = re.sub(r"\d+$", "", shape)
        page.evaluate(f"window.__bubbels.kleur.paint('{shape}')")
        coloured = page.evaluate("Object.keys(window.__bubbels.kleur.state().fills)")
        if len(coloured) < 6 or not all(re.sub(r"\d+$", "", k) == group for k in coloured):
            problems.append(f"{label}: mirroring coloured {coloured}")
        small = page.evaluate("""() => [...document.querySelectorAll('#kleur-palette .swatch')].map((b) => b.getBoundingClientRect())
          .filter((r) => r.width < 43.5 || r.height < 43.5).map((r) => Math.round(r.width))""")
        if small:
            problems.append(f"{label}: colours smaller than 44 px: {small}")
        for sel in ("#kleur-page", "#kleur-palette", "#kleur-done", "#kleur-back"):
            r = page.locator(sel).bounding_box()
            if r is None or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"{label}: {sel} off screen: {r}")
        if page.evaluate("document.documentElement.scrollWidth") > w + 1:
            problems.append(f"{label}: the page scrolls sideways")
        page.screenshot(path=str(SHOTS / f"kleur-mandala-{w}x{h}.png"))
        page.click("#kleur-back")
        choose(page, "#kleur-list .kleur-card[data-page='p:raket']")  # a full-version picture
        page.wait_for_timeout(300)
        if page.evaluate("window.__bubbels.kleur.state().key") != "p:raket":
            problems.append(f"{label}: the full version did not open a locked picture")
        if errors:
            problems.append(f"{label}: page errors: {errors}")
        ctx.close()


def random_cards_fit(browser, base, problems):
    """The random cards fit at 320 and 390 px in all four games, locked (web) and open (full)."""
    for w, h in ((320, 568), (390, 844)):
        for owned in (False, True):
            ctx = browser.new_context(bypass_csp=owned, locale="nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
            if owned:
                ctx.add_init_script(OWNED_APP)
            page = ctx.new_page()
            page.goto(base + "/index.html?test")
            page.wait_for_selector("html[data-ready='1']")
            if owned:
                page.wait_for_function("window.__bubbels.full()", timeout=8000)
            for tile, home in (("bubbels", "levels"), ("dogudoku", "dogudoku-levels"), ("picturedoku", "picturedoku-levels"), ("slang", "slang-menu")):
                page.click(f"#tile-{tile}")
                page.wait_for_timeout(250)
                unfold(page)  # locked random cards wait in the Volledige versie fold
                cards = page.evaluate(CARD_FIT_JS)
                label = f"{w}px {'full' if owned else 'web'} {tile}"
                if not cards:
                    problems.append(f"random cards: none in {label}")
                for i, c in enumerate(cards):
                    if not c["drawn"] or c["over"] or c["bad"] or c["right"] > c["vw"] + 0.5:
                        problems.append(f"random cards: {label} card {i} overflows ({c})")
                if w == 320 and tile in ("bubbels", "slang"):
                    page.locator(".screen.active .random-btn >> nth=0").scroll_into_view_if_needed()
                    page.screenshot(path=str(SHOTS / f"random-card-{w}-{'full' if owned else 'web'}-{tile}.png"))
                page.evaluate(f"document.querySelector('#screen-{home} [data-go=home]').click()")
                page.wait_for_timeout(150)
            ctx.close()


def slang_fits(page, w, h, label, problems):
    """Open Slangetje level 1 and check that the board and the arrow pad are fully on screen."""
    page.click("#tile-slang")
    page.wait_for_timeout(200)
    choose(page, ".slang-grid .level-cell[data-level='1']")
    page.wait_for_timeout(400)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
        page.wait_for_timeout(200)
    b = page.locator("#slang-canvas").bounding_box()
    pad = page.locator("#slang-pad").bounding_box()
    cell = page.evaluate("window.__bubbels && window.__bubbels.slang ? window.__bubbels.slang.state().cell : 0")
    print(f"[{label}] slang board {b['width']:.0f}x{b['height']:.0f}, pad at y={pad['y']:.0f}")
    for what, r in (("board", b), ("arrow pad", pad)):
        if r["x"] < 0 or r["y"] < 0 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
            problems.append(f"{label}: Slangetje {what} off screen: {r}")
    if b["height"] < 180:
        problems.append(f"{label}: Slangetje board only {b['height']:.0f} px tall")
    return cell


def run_sideways(browser, base, problems):
    ctx = browser.new_context(
        viewport={"width": 844, "height": 390}, device_scale_factor=2, is_mobile=True, has_touch=True
    )
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html")
    page.wait_for_selector("html[data-ready='1']")
    if page.evaluate("typeof window.__bubbels") != "undefined":
        problems.append("test hook is exposed without ?test")
    page.click("#tile-bubbels")
    page.wait_for_timeout(200)
    page.click("#btn-play")
    page.wait_for_timeout(900)
    box = page.locator("#game").bounding_box()
    print(f"[sideways] board {box['width']:.0f}x{box['height']:.0f}")
    if box["height"] < 340:
        problems.append(f"sideways: board only {box['height']:.0f} px tall")
    page.screenshot(path=str(SHOTS / "sideways-game.png"))
    page.evaluate("document.querySelector('[data-go=home]').click()")
    page.click("#tile-dogudoku")
    page.wait_for_timeout(200)
    choose(page, "#dogu-levels .level-cell[data-puzzle='13']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    page.wait_for_timeout(300)
    b = page.locator("#dogu-board").bounding_box()
    print(f"[sideways] dogudoku board {b['width']:.0f}x{b['height']:.0f}")
    if b["height"] < 260 or b["y"] < 0 or b["y"] + b["height"] > 390:
        problems.append(f"sideways: Dogudoku board {b['width']:.0f}x{b['height']:.0f} at y={b['y']:.0f}")
    page.screenshot(path=str(SHOTS / "sideways-dogudoku.png"))
    page.evaluate("document.querySelector('#screen-dogudoku-levels [data-go=home]').click()")
    page.click("#tile-picturedoku")
    page.wait_for_timeout(200)
    choose(page, "#pdoku-levels .level-cell[data-puzzle='43']")  # a free 9×9
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    page.wait_for_timeout(300)
    b = page.locator("#pdoku-board").bounding_box()
    pal = page.locator("#pdoku-palette").bounding_box()
    print(f"[sideways] picturedoku board {b['width']:.0f}x{b['height']:.0f}")
    if b["height"] < 300 or b["y"] < 0 or b["y"] + b["height"] > 390 or pal["y"] + pal["height"] > 390 or pal["x"] < b["x"] + b["width"]:
        problems.append(f"sideways: Picturedoku board {b} / palette {pal}")
    page.screenshot(path=str(SHOTS / "sideways-picturedoku.png"))
    page.evaluate("document.querySelector('#screen-picturedoku-levels [data-go=home]').click()")
    page.click("#tile-vier")
    page.wait_for_timeout(200)
    choose(page, ".option-card.board-big")
    page.click("#vier-play")
    page.wait_for_timeout(400)
    b = page.locator("#vier-board").bounding_box()
    side = page.locator("#vier-turn").bounding_box()
    print(f"[sideways] vier board {b['width']:.0f}x{b['height']:.0f}")
    if b["height"] < 280 or b["y"] < 0 or b["y"] + b["height"] > 390 or side["x"] < b["x"] + b["width"]:
        problems.append(f"sideways: Vier op een rij board {b} / turn chips {side}")
    page.screenshot(path=str(SHOTS / "sideways-vier.png"))
    page.click("#vier-back")
    page.wait_for_timeout(200)
    page.evaluate("document.querySelector('#screen-vier-menu [data-go=home]').click()")
    page.wait_for_timeout(200)
    slang_fits(page, 844, 390, "sideways", problems)
    page.screenshot(path=str(SHOTS / "sideways-slang.png"))
    if errors:
        problems.append(f"sideways: page errors: {errors}")
        errors.clear()
    ctx.close()
    # smaller sideways phones (review of PR #11): the board and the turn chips stay on screen
    for w, h in ((640, 360), (568, 320)):
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html")
        page.wait_for_selector("html[data-ready='1']")
        page.click("#tile-vier")
        page.wait_for_timeout(200)
        choose(page, ".option-card.board-big")
        page.click("#vier-play")
        page.wait_for_timeout(400)
        b = page.locator("#vier-board").bounding_box()
        side = page.locator("#vier-turn").bounding_box()
        print(f"[sideways {w}x{h}] vier board {b['width']:.0f}x{b['height']:.0f}")
        if b["x"] < 0 or b["y"] < 0 or b["x"] + b["width"] > w or b["y"] + b["height"] > h or side["x"] + side["width"] > w or side["y"] + side["height"] > h:
            problems.append(f"sideways {w}x{h}: Vier op een rij board {b} / turn chips {side}")
        page.screenshot(path=str(SHOTS / f"sideways-vier-{w}x{h}.png"))
        page.goto(base + "/index.html")
        page.wait_for_selector("html[data-ready='1']")
        slang_fits(page, w, h, f"sideways {w}x{h}", problems)
        page.screenshot(path=str(SHOTS / f"sideways-slang-{w}x{h}.png"))
        ctx.close()
    if errors:
        problems.append(f"sideways: page errors: {errors}")


def run_small_phone(browser, base, problems):
    """A 320×568 phone: Slangetje's board and arrows fit, and a round can be played to the end."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 320, "height": 568}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    slang_fits(page, 320, 568, "320x568", problems)
    slang_round(page, "320x568", problems, shot="small-slang.png")
    if errors:
        problems.append(f"320x568: page errors: {errors}")
    ctx.close()


def run_returning(browser, base, problems):
    """A player from the single-game version keeps stars, sound setting and purchase cache."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.evaluate(
        """localStorage.clear();
        localStorage.setItem('bubbels.v1', JSON.stringify({stars: {1: 3, 2: 2, 3: 1}, muted: true}));"""
    )
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-bubbels")
    page.wait_for_timeout(200)
    stars = page.locator("#levels-free .level-cell >> nth=0").get_attribute("aria-label")
    nxt = page.locator("#levels-free .level-cell.next .num").inner_text()
    if "3 van 3" not in stars or nxt != "4":
        problems.append(f"returning: progress lost (level 1: {stars!r}, next: {nxt!r})")
    page.evaluate("document.querySelector('[data-go=home]').click()")
    page.click("#btn-settings")
    if page.get_attribute("[data-sound=off]", "aria-pressed") != "true":
        problems.append("returning: sound setting lost")
    page.screenshot(path=str(SHOTS / "returning-settings.png"))
    save = page.evaluate("window.__bubbels.save()")
    if save.get("version") != 1 or not save.get("migrated") or page.evaluate("localStorage.getItem('bubbels.v1')") is None:
        problems.append(f"returning: save not migrated once with the old copy kept: {save}")
    ctx.close()


def solve_gate(page, lang):
    """Answer the parental gate that is on screen (the sum is written in words)."""
    page.wait_for_selector(".gate-input")
    m = re.search(TEXT[lang]["ask"], page.inner_text("#ov-text"))
    words = WORDS[lang]
    page.fill(".gate-input", str(words.index(m.group(1)) * words.index(m.group(2))))
    page.keyboard.press("Enter")


def seeded(save):
    return "if (!localStorage.getItem('bubbels.save')) localStorage.setItem('bubbels.save', %s);" % json.dumps(json.dumps(save))


def open_transfer(browser, base, lang, save, viewport=(390, 844)):
    w, h = viewport
    ctx = browser.new_context(bypass_csp=True, locale={"nl": "nl-NL", "en": "en-GB"}[lang], viewport={"width": w, "height": h},
                              device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(seeded(save))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    outside = []
    page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(base) and not r.url.startswith("data:") else None)
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#btn-settings")
    page.click("#btn-transfer")
    solve_gate(page, lang)
    page.wait_for_selector("#screen-transfer.active")
    page.wait_for_timeout(300)
    return ctx, page, errors, outside


SLOW_CAMERA = """
window.__tracks = [];
const fake = () => new Promise((resolve) => setTimeout(() => {
  const c = document.createElement('canvas'); c.width = 64; c.height = 64;
  c.getContext('2d').fillRect(0, 0, 64, 64);
  const s = c.captureStream(5);
  window.__tracks.push(...s.getTracks());
  resolve(s);
}, 600));
Object.defineProperty(navigator, 'mediaDevices', { value: { getUserMedia: fake }, configurable: true });
"""


def transfer_camera_race(browser, base, problems):
    """Review of PR #20, B1: a camera that starts slowly, tapped twice, the tab switched and the
    screen left meanwhile, must leave no camera running. On the receive tab exactly one runs."""
    small = {"version": 1, "games": {"bubbels": {"stars": {"1": 3}}}, "settings": {"muted": False, "lang": "nl"}, "purchase": {"owned": False}}
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(seeded(small))
    ctx.add_init_script(SLOW_CAMERA)
    page = ctx.new_page()
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#btn-settings")
    page.click("#btn-transfer")
    solve_gate(page, "nl")
    page.wait_for_selector("#screen-transfer.active")
    live = "window.__tracks.filter((t) => t.readyState === 'live').length"
    page.click("[data-transfer='receive']")
    page.click("[data-transfer='receive']")
    page.click("[data-transfer='send']")
    page.click("[data-transfer='receive']")
    page.wait_for_timeout(1500)
    n = page.evaluate(live)
    if n != 1:
        problems.append(f"transfer camera: {n} cameras run on the receive tab after quick taps (expected 1)")
    page.click("[data-transfer='send']")
    page.click("[data-transfer='receive']")
    page.click("#screen-transfer [data-go='settings']")  # leave while the camera is still starting
    page.wait_for_timeout(1500)
    n = page.evaluate(live)
    if n != 0:
        problems.append(f"transfer camera: {n} cameras still run after leaving the screen")
    ctx.close()


def transfer_flow(browser, base, problems):
    """Voortgang overzetten: the QR codes on one device, read from screenshots by another device
    (jsQR, as on a phone without BarcodeDetector), merged; and the paste fallback with replace.
    The purchase never travels. The screens fit at 320 px and sideways."""
    for lang in ("nl", "en"):
        name = f"transfer-{lang}"
        art = {"p:zon": {"f": {"face": 7, "ray0": 2, "ray1": 3}, "t": 1000, "done": True}}
        for i in range(12):  # enough to need more than one code
            art[f"m:m1:{1000 + i}"] = {"f": {f"b{r % 5}w{r}": (r + i) % 16 for r in range(60)}, "t": 2000 + i, "done": False}
        sender = {"version": 1, "games": {"bubbels": {"stars": {"1": 3, "2": 3, "3": 2}}, "klok": {"stars": {"set-t1-1": 3}}, "kleuren": {"art": art}},
                  "settings": {"muted": False, "lang": lang}, "purchase": {"owned": True}}
        receiver = {"version": 1, "games": {"bubbels": {"stars": {"1": 1, "5": 2}}}, "settings": {"muted": False, "lang": lang}, "purchase": {"owned": False}}
        ca, a, err_a, out_a = open_transfer(browser, base, lang, sender)
        cb, b, err_b, out_b = open_transfer(browser, base, lang, receiver)
        parts = a.evaluate("window.__bubbels.transfer.parts()")
        if len(parts) < 2:
            problems.append(f"{name}: expected several QR codes for 12 pages, got {len(parts)}")
        a.screenshot(path=str(SHOTS / f"{name}-send.png"))
        b.click("[data-transfer='receive']")
        b.wait_for_timeout(600)
        status = b.inner_text("#transfer-status")
        b.screenshot(path=str(SHOTS / f"{name}-scan.png"))
        if not status:
            problems.append(f"{name}: the receive tab shows no status")
        # read the sender's screen, code by code, as a camera would
        seen = set()
        deadline = time.time() + 1.6 * len(parts) + 6
        while time.time() < deadline and b.locator("#overlay").is_hidden():
            png = a.locator("#transfer-qr").screenshot()
            url = "data:image/png;base64," + base64.b64encode(png).decode()
            for text in b.evaluate("(u) => window.__bubbels.transfer.readImage(u)", url):
                seen.add(text)
                b.evaluate("(t) => window.__bubbels.transfer.take(t)", text)
            a.wait_for_timeout(400)
        if len(seen) != len(parts) or b.locator("#overlay").is_hidden():
            problems.append(f"{name}: read {len(seen)} of {len(parts)} codes from the screen; no summary card")
        else:
            b.screenshot(path=str(SHOTS / f"{name}-summary.png"))
            summary = b.inner_text("#ov-text")
            if "12" not in summary and "13" not in summary:
                problems.append(f"{name}: the summary does not count the pages: {summary!r}")
            b.click("#ov-buttons button >> nth=0")  # merge
            b.wait_for_selector("#ov-buttons button")
            b.wait_for_timeout(300)
            with b.expect_navigation():
                b.click("#ov-buttons button >> nth=0")  # done -> reload
            b.wait_for_selector("html[data-ready='1']")
            got = b.evaluate("window.__bubbels.save()")
            if got["games"]["bubbels"]["stars"] != {"1": 3, "2": 3, "3": 2, "5": 2}:
                problems.append(f"{name}: merge gave {got['games']['bubbels']['stars']}")
            if len(got["games"].get("kleuren", {}).get("art", {})) != 13:
                problems.append(f"{name}: merged pages: {len(got['games'].get('kleuren', {}).get('art', {}))}")
            if got["purchase"]["owned"]:
                problems.append(f"{name}: the purchase travelled with the progress")
        # paste fallback, then replace (with its second question)
        a.click("#transfer-copy")
        a.wait_for_timeout(300)
        code = a.input_value("#transfer-code")
        b.click("#btn-settings")
        b.click("#btn-transfer")
        solve_gate(b, lang)
        b.wait_for_selector("#screen-transfer.active")
        b.click("[data-transfer='receive']")
        b.fill("#transfer-input", code)
        b.click("#transfer-use")
        b.wait_for_selector("#overlay:not([hidden])")
        b.click("#ov-buttons button >> nth=1")  # replace
        b.wait_for_timeout(200)
        b.click("#ov-buttons button >> nth=0")  # yes, replace
        b.wait_for_selector("#ov-buttons button")
        b.wait_for_timeout(300)
        with b.expect_navigation():
            b.click("#ov-buttons button >> nth=0")
        b.wait_for_selector("html[data-ready='1']")
        got = b.evaluate("window.__bubbels.save()")
        if got["games"]["bubbels"]["stars"] != {"1": 3, "2": 3, "3": 2} or got["purchase"]["owned"]:
            problems.append(f"{name}: replace gave {got['games'].get('bubbels')} owned={got['purchase']['owned']}")
        # a broken paste is refused with a message, nothing changes
        b.click("#btn-settings")
        b.click("#btn-transfer")
        solve_gate(b, lang)
        b.wait_for_selector("#screen-transfer.active")
        b.click("[data-transfer='receive']")
        b.fill("#transfer-input", code.splitlines()[0][:-6] + "ZZZZZZ")
        b.click("#transfer-use")
        b.wait_for_timeout(300)
        if b.locator("#overlay").is_visible() or not b.inner_text("#transfer-status"):
            problems.append(f"{name}: a broken code was not refused with a message")
        for label, errs, outs in (("sender", err_a, out_a), ("receiver", err_b, out_b)):
            if errs:
                problems.append(f"{name} {label}: page errors: {errs}")
            if outs:
                problems.append(f"{name} {label}: requests outside the site: {outs[:3]}")
        ca.close()
        cb.close()
    small = {"version": 1, "games": {"bubbels": {"stars": {"1": 3}}}, "settings": {"muted": False, "lang": "nl"}, "purchase": {"owned": False}}
    for w, h in ((320, 568), (640, 360)):
        ctx, page, errs, _ = open_transfer(browser, base, "nl", small, (w, h))
        for tab in ("send", "receive"):
            page.click(f"[data-transfer='{tab}']")
            page.wait_for_timeout(300)
            if page.evaluate("document.documentElement.scrollWidth") > w + 1:
                problems.append(f"transfer {w}x{h} {tab}: the page scrolls sideways")
            # no camera in the test browser: the receive tab hides the camera box and shows the paste box
            for sel in (("#transfer-qr", "#transfer-copy") if tab == "send" else ("#transfer-input", "#transfer-use")):
                r = page.locator(sel).bounding_box()
                if r is None or r["x"] < -0.5 or r["x"] + r["width"] > w + 0.5:
                    problems.append(f"transfer {w}x{h}: {sel} off screen: {r}")
            t = page.locator(".transfer-tabs").bounding_box()
            if t is None or t["height"] > 80:
                problems.append(f"transfer {w}x{h}: Versturen/Ontvangen are not on one line: {t}")
            if tab == "send" and h < 500:  # sideways: the hint and the buttons are in view too
                for sel in ("#transfer-copy", ".transfer-pane:not([hidden]) .setting-text"):
                    r = page.locator(sel).bounding_box()
                    if r is None or r["y"] + r["height"] > h + 0.5:
                        problems.append(f"transfer {w}x{h}: {sel} is below the screen: {r}")
            if tab == "send":  # the whole QR code must be on screen without scrolling, or it cannot be scanned
                r = page.locator("#transfer-qr").bounding_box()
                if r is None or r["y"] < -0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"transfer {w}x{h}: the QR code does not fit on the screen: {r}")
            page.screenshot(path=str(SHOTS / f"transfer-{tab}-{w}x{h}.png"))
        if errs:
            problems.append(f"transfer {w}x{h}: page errors: {errs}")
        ctx.close()


def letters_build_by_taps(page, round_id, problems, label):
    """Play a whole build round by tapping the tile of each next letter, as a child does; every word
    must fill all its slots and finish, with no page errors, and the round ends with 3 stars."""
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.evaluate(f"window.__bubbels.letters.start('{round_id}')")
    page.wait_for_timeout(250)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    long_words = 0
    for _ in range(8):
        st = page.evaluate("window.__bubbels.letters.state()")
        if st["done"]:
            break
        q = st["q"]
        long_words += len(q["word"]) >= 4
        for letter in q["word"]:
            tiles = page.locator("#letters-options .letters-tile:not(.used)")
            for k in range(tiles.count()):
                if tiles.nth(k).get_attribute("data-letter") == letter:
                    tiles.nth(k).click()
                    break
            page.wait_for_timeout(60)
        filled = page.evaluate("[...document.querySelectorAll('#letters-slots .letters-slot.filled')].map((s) => s.textContent).join('')")
        if filled.lower() != q["word"]:
            problems.append(f"letters {label} build by taps: {q['word']!r} shows {filled!r} after its last letter")
            break
        page.wait_for_timeout(1500)
    st = page.evaluate("window.__bubbels.letters.state()")
    if not st["done"]:
        problems.append(f"letters {label} build by taps: the round did not finish (question {st['i'] + 1})")
    elif page.evaluate("window.__bubbels.letters.stars()").get(round_id) != 3:
        problems.append(f"letters {label} build by taps: stars {page.evaluate('window.__bubbels.letters.stars()').get(round_id)}, want 3")
    if not long_words:
        problems.append(f"letters {label} build by taps: no word of four letters in {round_id}")
    if errors:
        problems.append(f"letters {label} build by taps: page errors {errors[:2]}")
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button:last-child")
        page.wait_for_timeout(150)


def letters_play(browser, base, problems):
    """Letters: one round of each kind played by taps (Dutch and English), with nothing spoken: the
    big letter matches its tile, the word shows a gap at the start or inside it, the build word shows
    for a moment; stars saved; a gentle wrong tap, a locked tier; then the layouts at 320x568 and
    sideways stay on screen."""
    for lang, w, h, full in (("nl", 390, 844, True), ("en", 390, 844, True), ("nl", 320, 568, False), ("en", 844, 390, False), ("nl", 568, 320, False)):
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if lang == "en" else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        errors = []
        requests = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.click("#tile-letters")
        page.wait_for_timeout(200)
        if page.locator("#letters-replay, #letters-muted").count():
            problems.append(f"letters {lang}: the voice button or the sound-off note is still there")
        for mode in ("tap", "first", "middle", "build"):
            page.evaluate(f"window.__bubbels.letters.start('{mode}-t1-1')")
            page.wait_for_timeout(250)
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(200)
            sels = ("#letters-prompt", "#letters-pic", "#letters-options", "#letters-dots") + (("#letters-word",) if mode in ("first", "middle") else ("#letters-slots",) if mode == "build" else ())
            for sel in sels:
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"letters {w}x{h} {lang} {mode}: {sel} off screen ({r})")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"letters {w}x{h} {lang} {mode}: sideways scroll")
            page.screenshot(path=str(SHOTS / f"letters-{w}x{h}-{lang}-{mode}.png"))
            if not full:
                continue
            for _ in range(12):
                st = page.evaluate("window.__bubbels.letters.state()")
                if st["done"]:
                    break
                q = st["q"]
                if mode == "build":
                    ghosts = page.evaluate("[...document.querySelectorAll('#letters-slots .ghost')].map((g) => [g.textContent, +getComputedStyle(g).opacity])")
                    if [g for g, _ in ghosts] != list(q["word"]) or min(o for _, o in ghosts) < 0.15:
                        problems.append(f"letters {lang} build t1: the word is not shown at the start ({ghosts}, {q['word']})")
                    for letter in q["word"]:
                        tiles = page.locator("#letters-options .letters-tile:not(.used)")
                        n = tiles.count()
                        for k in range(n):
                            if tiles.nth(k).get_attribute("data-letter") == letter:
                                tiles.nth(k).click()
                                break
                        page.wait_for_timeout(60)
                else:
                    right = q["letter"]
                    if mode == "tap":
                        big = page.text_content("#letters-pic .letters-big")
                        tile = page.text_content(f"#letters-options .letters-tile[data-letter='{right}']")
                        if big != tile:
                            problems.append(f"letters {lang} tap t1: the big letter {big!r} is not drawn like its tile {tile!r}")
                    else:
                        at = q.get("at", 0)
                        word = page.text_content("#letters-word")
                        if word != q["word"][:at] + q["word"][at + 1:] or page.text_content("#letters-word .letters-gap") != "":
                            problems.append(f"letters {lang} {mode}: the word with a gap reads {word!r} for {q['word']!r}")
                        if mode == "middle" and not (0 < at < len(q["word"]) - 1):
                            problems.append(f"letters {lang} middle: the gap of {q['word']!r} is at {at}")
                        if mode == "middle" and page.evaluate("document.querySelector('#letters-word').firstChild.nodeType") != 3:
                            problems.append(f"letters {lang} middle: the gap is not inside the word")
                    page.locator(f"#letters-options .letters-tile[data-letter='{right}']").click()
                    if mode in ("first", "middle"):
                        page.wait_for_timeout(100)
                        if page.text_content("#letters-word") != q["word"]:
                            problems.append(f"letters {lang} {mode}: the gap was not filled ({page.text_content('#letters-word')!r})")
                page.wait_for_timeout(1500)
            st = page.evaluate("window.__bubbels.letters.state()")
            if not st["done"]:
                problems.append(f"letters {lang} {mode}: round did not finish ({st['i']})")
            got = page.evaluate("window.__bubbels.letters.stars()").get(f"{mode}-t1-1")
            if got != 3:
                problems.append(f"letters {lang} {mode}: stars {got}, want 3")
            if mode == "build":
                page.screenshot(path=str(SHOTS / f"letters-{w}x{h}-{lang}-done.png"))
            page.click("#ov-buttons button:last-child")
            page.wait_for_timeout(150)
        # a wrong tap: gentle (a shake, "try again", counted once, the same question stays)
        if full:
            page.evaluate("window.__bubbels.letters.start('tap-t1-2')")
            page.wait_for_timeout(250)
            st = page.evaluate("window.__bubbels.letters.state()")
            wrong = [o for o in st["q"]["options"] if o != st["q"]["letter"]][0]
            page.locator(f"#letters-options .letters-tile[data-letter='{wrong}']").click()
            page.wait_for_timeout(200)
            after = page.evaluate("window.__bubbels.letters.state()")
            status = page.text_content("#letters-status")
            shaken = "wrong" in (page.get_attribute(f"#letters-options .letters-tile[data-letter='{wrong}']", "class") or "")
            if after["mistakes"] != 1 or after["i"] != st["i"] or not shaken or not status or page.is_visible("#overlay"):
                problems.append(f"letters {lang}: a wrong tap was not handled gently ({after['mistakes']}, {status!r}, {shaken})")
            page.screenshot(path=str(SHOTS / f"letters-{w}x{h}-{lang}-wrong.png"))
            # locked tiers stay locked without the purchase
            page.evaluate("window.__bubbels.letters.start('tap-t2-1')")
            page.wait_for_timeout(250)
            if page.evaluate("window.__bubbels.letters.state()")["tier"] == "t2":
                problems.append(f"letters {lang}: a locked tier opened without the purchase")
            if not page.is_visible("#overlay"):
                problems.append(f"letters {lang}: a locked tier showed no offer")
            page.screenshot(path=str(SHOTS / f"letters-{w}x{h}-{lang}-locked.png"))
        if errors:
            problems.append(f"letters {w}x{h} {lang}: page errors {errors[:2]}")
        clips = [u for u in requests if u.endswith(".mp3") or "/voice" in u]
        if clips:
            problems.append(f"letters {w}x{h} {lang}: asked for voice files {clips[:2]}")
        ctx.close()
    # tiers 2 and 3 (full version): tier 2 matches a capital with its small letter; tier 1 shows the
    # build word for a moment (a tap on the picture shows it again), tiers 2 and 3 the picture only
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(OWNED_APP)
    page = ctx.new_page()
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.wait_for_function("window.__bubbels.full()", timeout=8000)
    page.click("#tile-letters")
    page.evaluate("window.__bubbels.letters.start('tap-t2-1')")
    page.wait_for_timeout(250)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    st = page.evaluate("window.__bubbels.letters.state()")
    big = page.text_content("#letters-pic .letters-big")
    if big != st["q"]["letter"].upper() or page.text_content(f"#letters-options .letters-tile[data-letter='{st['q']['letter']}']") != st["q"]["letter"]:
        problems.append(f"letters t2 tap: big {big!r} for {st['q']['letter']!r}, want a capital over small tiles")
    page.screenshot(path=str(SHOTS / "letters-390x844-nl-tap-t2.png"))
    page.evaluate("window.__bubbels.letters.start('tap-t3-1')")
    page.wait_for_timeout(250)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    page.screenshot(path=str(SHOTS / "letters-390x844-nl-tap-t3.png"))
    page.evaluate("window.__bubbels.letters.start('build-t1-1')")
    page.wait_for_timeout(250)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    if not page.evaluate("window.__bubbels.letters.peeking()"):
        problems.append("letters t1 build: the word is not shown at the start")
    page.screenshot(path=str(SHOTS / "letters-390x844-nl-build-t1-peek.png"))
    page.wait_for_timeout(2400)
    if page.evaluate("window.__bubbels.letters.peeking()"):
        problems.append("letters t1 build: the word did not hide after a moment")
    if not page.is_visible("#letters-pic .letters-peek"):
        problems.append("letters t1 build: no eye on the picture once the word is hidden")
    page.screenshot(path=str(SHOTS / "letters-390x844-nl-build-t1-hidden.png"))
    peek_btn = page.locator("#letters-pic button.letters-peekbtn")
    if peek_btn.count() != 1 or not peek_btn.get_attribute("aria-label"):
        problems.append("letters t1 build: the picture is not a named button")
    peek_btn.click()
    page.wait_for_timeout(100)
    if not page.evaluate("window.__bubbels.letters.peeking()"):
        problems.append("letters t1 build: a tap on the picture did not show the word again")
    # two quick wrong taps while the word shows must not keep it on screen for good
    page.evaluate("window.__bubbels.letters.start('build-t1-2')")
    page.wait_for_timeout(200)
    st = page.evaluate("window.__bubbels.letters.state()")
    wrong = [k for k, l in enumerate(st["q"]["tiles"]) if l != st["q"]["word"][0]]
    for _ in range(2):
        page.locator(f"#letters-options .letters-tile[data-k='{wrong[0]}']").click()
        page.wait_for_timeout(120)
    page.wait_for_timeout(2400)
    if page.evaluate("window.__bubbels.letters.peeking()") or not page.is_visible("#letters-pic .letters-peek"):
        problems.append("letters t1 build: after two quick wrong taps the word stayed or the eye did not come")
    # a round of four-letter words built by real taps with the sound on: the 4th letter used to
    # throw in the plink (PENTA[0.1]) and was never drawn, so the word never finished
    letters_build_by_taps(page, "build-t2-3", problems, "t2")
    for tier in ("t2", "t3"):
        page.evaluate(f"window.__bubbels.letters.start('build-{tier}-1')")
        page.wait_for_timeout(250)
        if page.is_visible("#overlay"):
            page.click("#ov-buttons button")
            page.wait_for_timeout(150)
        if page.locator("#letters-slots .ghost").count() or page.locator("#letters-pic button.letters-peekbtn").count():
            problems.append(f"letters {tier} build: the word is shown or can be peeked, want the picture only")
        st = page.evaluate("window.__bubbels.letters.state()")
        if len(st["q"]["tiles"]) <= len(st["q"]["word"]):
            problems.append(f"letters {tier} build: no extra tiles ({st['q']['tiles']})")
        page.screenshot(path=str(SHOTS / f"letters-390x844-nl-build-{tier}.png"))
    # middle letter in tier 3: the gap inside a long word fits the screen
    page.evaluate("window.__bubbels.letters.start('middle-t3-1')")
    page.wait_for_timeout(250)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    r = page.locator("#letters-word").bounding_box()
    if not r or r["x"] < -0.5 or r["x"] + r["width"] > 390.5:
        problems.append(f"letters t3 middle: the word is off screen ({r})")
    page.screenshot(path=str(SHOTS / "letters-390x844-nl-middle-t3.png"))
    ctx.close()
    # tier 3 sideways (full version): six tiles in 3x2, each at least 44 px, nothing off screen
    for w, h in ((568, 320), (640, 360)):
        ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        page.click("#tile-letters")
        for mode in ("tap", "first", "middle", "build"):
            page.evaluate(f"window.__bubbels.letters.start('{mode}-t3-1')")
            page.wait_for_timeout(250)
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(200)
            boxes = page.evaluate("[...document.querySelectorAll('#letters-options .letters-tile')].map((b) => { const r = b.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })")
            for x, y, bw, bh in boxes:
                if min(bw, bh) < 44 or x < -0.5 or y < -0.5 or x + bw > w + 0.5 or y + bh > h + 0.5:
                    problems.append(f"letters t3 {w}x{h} {mode}: tile {round(bw)}x{round(bh)} at {round(x)},{round(y)}")
                    break
            for sel in ("#letters-pic", "#letters-slots") if mode != "tap" else ():
                r = page.locator(sel).bounding_box()
                if r and (r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5):
                    problems.append(f"letters t3 {w}x{h} {mode}: {sel} off screen ({r})")
            page.screenshot(path=str(SHOTS / f"letters-t3-{w}x{h}-{mode}.png"))
        ctx.close()


# ---------- Dammen ----------

DH_KEYS = {"up": "ArrowUp", "down": "ArrowDown", "left": "ArrowLeft", "right": "ArrowRight"}


def dh_state(page):
    return page.evaluate("window.__bubbels.doolhof.state()")


def dh_idle(page, timeout=6000):
    """Wait until the hedgehog stands still (not walking)."""
    page.wait_for_function("(() => { const s = window.__bubbels.doolhof.state(); return s && (s.done || !s.walking); })()", timeout=timeout)
    return dh_state(page)


def dh_play_to_end(page, label, problems, swipe_first=False):
    """Play the round on screen to its end by real input: the hook's guide says which way, the arrow
    pad, the arrow keys (and one swipe) walk the hedgehog, the crows keep walking."""
    for k in range(400):
        st = dh_idle(page)
        if st["done"]:
            break
        d = page.evaluate("window.__bubbels.doolhof.autopilot()")
        if not d:
            problems.append(f"{label}: no way to {st['expected']}")
            break
        if swipe_first and k == 0:
            b = page.locator("#doolhof-board").bounding_box()
            x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
            dx, dy = {"up": (0, -60), "down": (0, 60), "left": (-60, 0), "right": (60, 0)}[d]
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + dx, y + dy, steps=5)
            page.mouse.up()
        elif k % 2:
            page.keyboard.press(DH_KEYS[d])
        else:
            page.click(f"#doolhof-pad [data-dir={d}]")
        page.wait_for_timeout(120)
    st = dh_state(page)
    if not st["done"]:
        problems.append(f"{label}: the round did not end ({st['i']}/{st['total']})")
    return st


def dh_fits(page, w, h, label, problems):
    """The panel, the garden and the arrows on screen, the arrows 48 px or more, no sideways scroll."""
    for sel in ("#doolhof-target", "#doolhof-canvas", "#doolhof-pad"):
        r = page.locator(sel).bounding_box()
        if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
            problems.append(f"{label}: {sel} off screen ({r})")
    for k in range(4):
        r = page.locator("#doolhof-pad .pad-btn").nth(k).bounding_box()
        if r["width"] < 48 or r["height"] < 48:
            problems.append(f"{label}: an arrow is only {r['width']:.0f}x{r['height']:.0f} px")
    if page.evaluate("document.documentElement.scrollWidth") > w:
        problems.append(f"{label}: sideways scroll")
    st = dh_state(page)
    if st["glyph"] < 14:
        problems.append(f"{label}: letters only {st['glyph']:.0f} px on a {st['cell']} px cell")
    canvas = page.locator("#doolhof-canvas").bounding_box()
    if min(canvas["width"], canvas["height"]) < 150:
        problems.append(f"{label}: the garden is only {canvas['width']:.0f}x{canvas['height']:.0f} px")


def doolhof_play(browser, base, problems):
    """Egeltje (Little Hedgehog): the tile in Leren, a locked tier offers only OK on the web; the
    alphabet a-e played to the end by real input (a swipe, the arrow pad and the arrow keys) with a
    wrong letter bumped (it stays, one mistake, 2 stars saved) and a crow walked into (it flutters
    off, the hedgehog stays, nothing lost, the next step walks on); the waiting garden draws no frames; back + keep playing; the Android
    back button; the end of the free part offers only OK and lands on the list; no voice; the layout
    at 390x844 (Dutch and English), 320x568, 844x390, 568x320 and desktop."""
    title = {"nl": "Egeltje", "en": "Little Hedgehog"}
    group = {"nl": "Leren", "en": "Learning"}
    for lang, w, h, full in (("nl", 390, 844, True), ("en", 390, 844, False), ("nl", 320, 568, False), ("en", 844, 390, False), ("nl", 568, 320, False), ("en", 1280, 800, False)):
        label = f"doolhof {w}x{h} {lang}"
        mobile = w < 1000
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if lang == "en" else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if page.inner_text("#tile-doolhof .tile-name").strip() != title[lang]:
            problems.append(f"{label}: the tile says {page.inner_text('#tile-doolhof .tile-name')!r}")
        heading = page.evaluate("document.querySelector('#tile-doolhof').closest('.tile-group').querySelector('.group-name').textContent")
        if heading.strip() != group[lang]:
            problems.append(f"{label}: the tile is in {heading!r}, not with Letters")
        if w == 390 and lang == "nl":
            page.locator("#tile-doolhof").scroll_into_view_if_needed()
            page.locator("#tile-doolhof").screenshot(path=str(SHOTS / "doolhof-tile.png"))
        page.click("#tile-doolhof")
        page.wait_for_timeout(200)
        if page.locator("#doolhof-menu .option-card").count() != 3:
            problems.append(f"{label}: {page.locator('#doolhof-menu .option-card').count()} kinds of round")
        page.screenshot(path=str(SHOTS / f"doolhof-{w}x{h}-{lang}-menu.png"))
        page.click("#doolhof-menu .option-card[data-mode=abc]")
        page.wait_for_timeout(200)
        choose(page, ".level-cell[data-round='abc-t2-1']")
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != [TEXT[lang]["ok"]]:
            problems.append(f"{label}: a locked round offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
        choose(page, ".level-cell[data-round='abc-t1-1']")
        page.wait_for_selector("#screen-doolhof.active")
        if not close_card_if_any(page, 2000):
            problems.append(f"{label}: no how-to card the first time")
        page.wait_for_timeout(250)
        dh_fits(page, w, h, label, problems)
        page.screenshot(path=str(SHOTS / f"doolhof-{w}x{h}-{lang}-abc.png"))
        if page.locator("audio").count():
            problems.append(f"{label}: an audio element (no voice in this game)")
        if not full:
            for rid in ("word-t1-1", "count-t1-1"):
                page.evaluate(f"window.__bubbels.doolhof.start('{rid}')")
                page.wait_for_timeout(200)
                close_card_if_any(page)
                dh_fits(page, w, h, f"{label} {rid}", problems)
                page.screenshot(path=str(SHOTS / f"doolhof-{w}x{h}-{lang}-{rid.split('-')[0]}.png"))
            if errors:
                problems.append(f"{label}: page errors {errors}")
            ctx.close()
            continue

        # waiting for the first step: no animation frames, the crows stand still
        page.evaluate("""(() => { window.__raf = 0; const o = window.requestAnimationFrame.bind(window);
            window.requestAnimationFrame = (f) => { window.__raf++; return o(f); }; })()""")
        crows = dh_state(page)["crows"]
        page.wait_for_timeout(1000)
        if page.evaluate("window.__raf") > 3:
            problems.append(f"{label}: {page.evaluate('window.__raf')} frames in 1 s while the garden waits")
        if dh_state(page)["crows"] != crows:
            problems.append(f"{label}: the crows walked before the first step")

        # a wrong letter: a bump, it stays, one mistake
        d = None
        for _ in range(6):  # a wrong tile next to the hedgehog where it fits (else a step on first)
            d = page.evaluate("window.__bubbels.doolhof.wrongBeside()")
            if d:
                break
            page.click(f"#doolhof-pad [data-dir={page.evaluate('window.__bubbels.doolhof.autopilot()')}]")
            dh_idle(page)
        before = dh_state(page)
        page.click(f"#doolhof-pad [data-dir={d}]")
        st = dh_idle(page)
        if st["hog"] != before["hog"] or st["mistakes"] != 1 or len(st["tiles"]) != len(before["tiles"]) or st["i"] != before["i"]:
            problems.append(f"{label}: a wrong letter was not a soft bump: {before} -> {st}")
        page.screenshot(path=str(SHOTS / f"doolhof-{w}x{h}-{lang}-wrong.png"))

        # a crow: walked into it by an arrow key, it flutters off; the hedgehog stays, nothing is lost
        page.evaluate("window.__bubbels.doolhof.freeze(true)")
        d = page.evaluate("window.__bubbels.doolhof.crowBeside()")
        before = dh_state(page)
        page.keyboard.press(DH_KEYS[d])
        page.wait_for_function("window.__bubbels.doolhof.state().touches === 1", timeout=3000)
        page.wait_for_timeout(250)
        st = dh_state(page)
        page.screenshot(path=str(SHOTS / f"doolhof-{w}x{h}-{lang}-crow.png"))
        if st["hog"] != before["hog"] or st["i"] != before["i"] or st["mistakes"] != before["mistakes"] or st["tiles"] != before["tiles"]:
            problems.append(f"{label}: a crow cost something (moved back, a letter or a mistake): {st}")
        if st["crows"][0] == before["crows"][0]:
            problems.append(f"{label}: the crow did not fly off")
        if not st["flying"] and not page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches"):
            problems.append(f"{label}: no flutter drawn for the crow")
        st = dh_idle(page)
        # the same way is free now: the next step walks on at once
        page.keyboard.press(DH_KEYS[d])
        page.wait_for_function(f"window.__bubbels.doolhof.state().hog !== {before['hog']}", timeout=3000)
        st = dh_idle(page)
        if st["mistakes"] != before["mistakes"] or st["touches"] != 1:
            problems.append(f"{label}: walking on after the crow went wrong: {st}")
        page.evaluate("window.__bubbels.doolhof.freeze(false)")

        # the rest of the round by real input, crows walking
        st = dh_play_to_end(page, label, problems, swipe_first=True)
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
        page.screenshot(path=str(SHOTS / f"doolhof-{w}x{h}-{lang}-win.png"))
        got = page.evaluate("window.__bubbels.doolhof.stars()")
        if got.get("abc-t1-1") != 2:
            problems.append(f"{label}: one wrong letter should save 2 stars, saved {got}")
        page.click(f"#ov-buttons button >> nth=-1")  # Rounds
        page.wait_for_timeout(200)

        # back + keep playing: the garden waits for the next step; the Android back button
        choose(page, ".level-cell[data-round='abc-t1-2']")
        page.wait_for_selector("#screen-doolhof.active")
        dh_idle(page)
        d = page.evaluate("window.__bubbels.doolhof.autopilot()")
        page.click(f"#doolhof-pad [data-dir={d}]")
        page.wait_for_timeout(300)
        page.click("#doolhof-back")
        page.wait_for_timeout(200)
        if not page.is_visible("#doolhof-continue") or page.inner_text("#doolhof-continue").strip() != TEXT[lang]["keep"]:
            problems.append(f"{label}: no 'keep playing' for an unfinished round")
        page.click("#doolhof-continue")
        page.wait_for_timeout(300)
        a = dh_state(page)
        page.wait_for_timeout(1300)
        b = dh_state(page)
        if a["started"] or a["crows"] != b["crows"] or a["hog"] != b["hog"]:
            problems.append(f"{label}: after 'keep playing' something moved before a step")
        page.evaluate("window.__bubbels.back()")
        page.wait_for_timeout(200)
        if not page.is_visible("#screen-doolhof-menu"):
            problems.append(f"{label}: the Android back button did not go to the menu")
        page.evaluate("window.__bubbels.back()")  # from the alphabet's rounds to the kinds
        page.wait_for_timeout(150)
        if page.locator("#doolhof-menu .option-card").count() != 3:
            problems.append(f"{label}: back from the rounds did not show the kinds")

        # the end of the free part: "More rounds" offers only OK over the list
        page.click("#doolhof-menu .option-card[data-mode=count]")
        page.wait_for_timeout(150)
        choose(page, ".level-cell[data-round='count-t1-3']")
        page.wait_for_selector("#screen-doolhof.active")
        close_card_if_any(page)
        dh_play_to_end(page, f"{label} count-t1-3", problems)
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
        page.click(f"#ov-buttons button >> text={'Meer rondes' if lang == 'nl' else 'More rounds'}")
        page.wait_for_timeout(250)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != [TEXT[lang]["ok"]]:
            problems.append(f"{label}: the end of the free part offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(200)
        if not page.is_visible("#screen-doolhof-menu") or page.evaluate("window.__bubbels.doolhof.stars()").get("count-t1-3") != 3:
            problems.append(f"{label}: the offer did not land on the list with the stars kept")
        foreign = [u for u in requests if not u.startswith(base)]
        if foreign:
            problems.append(f"{label}: requests outside the app: {foreign[:3]}")
        if errors:
            problems.append(f"{label}: page errors {errors}")
        ctx.close()


def dam_wait(page, timeout=15000):
    """Until no piece is moving and the computer is not thinking."""
    page.wait_for_function("(() => { const s = window.__bubbels.dam.state(); return s && !s.busy; })()", timeout=timeout)


def dam_play(page, move):
    """Play one move by tapping its piece and then each landing square, as a child does."""
    st = page.evaluate("window.__bubbels.dam.state()")
    before = st["history"]
    if not st["sel"] or st["sel"]["from"] != move["from"]:
        page.click(f".dsq[data-i='{move['from']}']")
    for sq in move["path"]:
        if page.evaluate("window.__bubbels.dam.state()")["history"] != before or page.evaluate("window.__bubbels.dam.state().busy"):
            break
        page.click(f".dsq[data-i='{sq}']")
    page.wait_for_function(f"(() => {{ const s = window.__bubbels.dam.state(); return s.history !== {before} || s.over; }})()", timeout=5000)
    dam_wait(page)


def dam_fits(page, w, h, label, problems, min_cell=None):
    """The board, the turn chips and the HUD buttons stay on screen; no sideways scroll."""
    for sel in ("#dammen-board", "#dammen-turn", "#dammen-back", "#dammen-undo"):
        r = page.locator(sel).bounding_box()
        if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
            problems.append(f"dammen {label}: {sel} off screen ({r})")
    for sel in ("#dammen-back", "#dammen-undo"):
        r = page.locator(sel).bounding_box()
        if r and min(r["width"], r["height"]) < 44:
            problems.append(f"dammen {label}: {sel} only {r['width']:.0f}x{r['height']:.0f}")
    if page.evaluate("document.documentElement.scrollWidth") > w:
        problems.append(f"dammen {label}: sideways scroll")
    cell = page.locator(".dsq.dark >> nth=0").bounding_box()
    if min_cell and cell["width"] < min_cell:
        problems.append(f"dammen {label}: squares only {cell['width']:.0f} px")
    return cell["width"]


def dammen_flow(browser, base, problems):
    """Dammen on the web build: locked parts offer only OK; a two-player game on 8x8 played to a
    win by taps (counter not saved for duo, end card); against easy: a move, the computer's answer,
    a take-back, back + keep playing; the glow on the pieces that must capture and a double jump
    by taps; a near tap goes to the nearest movable piece; the Android back button."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-dammen .tile-name").strip() != "Dammen":
        problems.append(f"dammen: tile says {page.inner_text('#tile-dammen .tile-name')!r}")
    page.click("#tile-dammen")
    page.wait_for_timeout(250)
    for sel in ("#dammen-menu .seg-card[data-level='2']", "#dammen-menu .seg-card[data-level='3']", "#dammen-menu .option-card.board-big"):
        choose(page, sel)
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"dammen: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "dammen-1-menu.png"), full_page=True)

    # two players on 8x8: both sides play their last legal move (a known 45-move game player 1 wins)
    choose(page, "#dammen-menu .option-card.board-small")
    choose(page, "#dammen-menu .option-card.mode-duo")
    page.click("#dammen-play")
    page.wait_for_timeout(400)
    page.screenshot(path=str(SHOTS / "dammen-2-start.png"))
    dam_fits(page, 390, 844, "390x844", problems, min_cell=44)
    for ply in range(120):
        st = page.evaluate("window.__bubbels.dam.state()")
        if st["over"]:
            break
        dam_play(page, st["moves"][-1])
        if ply == 20:
            page.screenshot(path=str(SHOTS / "dammen-3-duo.png"))
    st = page.evaluate("window.__bubbels.dam.state()")
    if not st["over"] or st["over"].get("winner") != 1:
        problems.append(f"dammen: the two-player game did not end in a win for player 1: {st['over']}")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "dammen-4-duo-win.png"))
    if page.inner_text("#ov-title").strip() != "Puppy wint!":
        problems.append(f"dammen: end card says {page.inner_text('#ov-title')!r}")
    if page.evaluate("(window.__bubbels.save().games.dammen || {}).stars || {}"):
        problems.append("dammen: a game played together was counted")
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(200)

    # against easy: one move, the computer answers, a take-back, back + keep playing
    choose(page, "#dammen-menu .seg-card[data-level='1']")
    page.click("#dammen-play")
    page.wait_for_timeout(300)
    st = page.evaluate("window.__bubbels.dam.state()")
    # a tap a little off the piece still picks the nearest piece that can move
    m = st["moves"][0]
    box = page.locator(f".dsq[data-i='{m['from']}']").bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 1.3)  # on the light square below it
    if (page.evaluate("window.__bubbels.dam.state().sel") or {}).get("from") is None:
        problems.append("dammen: a tap next to a movable piece did not pick it up")
    page.click(".dsq[data-i='" + str(m['from']) + "']")  # put it down again
    dam_play(page, m)
    st = page.evaluate("window.__bubbels.dam.state()")
    if st["history"] != 2 or st["turn"] != 1:
        problems.append(f"dammen: after one move against easy: {st['history']} moves, turn {st['turn']}")
    page.screenshot(path=str(SHOTS / "dammen-5-vs-easy.png"))
    dam_play(page, st["moves"][0])
    page.click("#dammen-undo")
    page.wait_for_timeout(150)
    st = page.evaluate("window.__bubbels.dam.state()")
    if st["history"] != 2 or st["turn"] != 1:
        problems.append(f"dammen: the take-back left {st['history']} moves, turn {st['turn']}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(200)
    if not page.is_visible("#dammen-continue"):
        problems.append("dammen: the back button did not lead to the menu with 'keep playing'")
    page.click("#dammen-continue")
    page.wait_for_timeout(200)

    # compulsory capture: the glow is on the pieces that can capture, and a double jump by taps
    board = [0] * 64
    for r, c, v in ((7, 0, 1), (6, 1, 2), (4, 3, 2), (5, 6, 1), (0, 7, 2), (1, 0, 2)):
        board[r * 8 + c] = v
    page.evaluate(f"window.__bubbels.dam.setBoard({board})")
    page.wait_for_timeout(200)
    glow = page.evaluate("[...document.querySelectorAll('.dsq.must')].map((e) => Number(e.dataset.i))")
    if glow != [56]:
        problems.append(f"dammen: the glow is on {glow}, expected only the capturing piece [56]")
    page.screenshot(path=str(SHOTS / "dammen-6-must.png"))
    page.click(".dsq[data-i='46']")  # a piece that cannot: a gentle message
    if "Slaan moet" not in page.inner_text("#dammen-status"):
        problems.append(f"dammen: tapping a piece that may not move says {page.inner_text('#dammen-status')!r}")
    page.click(".dsq[data-i='56']")
    page.click(".dsq[data-i='42']")  # the first landing square: the rest of the double jump goes by itself
    page.wait_for_timeout(100)
    page.screenshot(path=str(SHOTS / "dammen-7-jump.png"))
    dam_wait(page)
    st = page.evaluate("window.__bubbels.dam.state()")
    if st["board"][28] != 1 or st["board"][49] or st["board"][35]:
        problems.append("dammen: the double jump did not land on square 28 with both pieces taken")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    page.evaluate("document.querySelector('#screen-dammen-menu [data-go=home]').click()")
    if errors:
        problems.append(f"dammen: page errors {errors[:3]}")
    ctx.close()


def dammen_layouts(browser, base, problems):
    """Dammen at 320x568, sideways 844x390 and 568x320, and on desktop; the full version: the 10x10
    board on a small phone (a near tap reaches a piece), and the hard computer thinks in a worker
    without freezing the page."""
    for w, h, owned, variant in ((320, 568, False, "small"), (844, 390, False, "small"), (568, 320, False, "small"), (1280, 800, False, "small"),
                                 (320, 568, True, "big"), (568, 320, True, "big"), (390, 844, True, "big")):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h}{' full ' + variant if owned else ''}"
        if english and page.inner_text("#tile-dammen .tile-name").strip() != "Checkers":
            problems.append(f"dammen {label}: English tile says {page.inner_text('#tile-dammen .tile-name')!r}")
        page.click("#tile-dammen")
        page.wait_for_timeout(200)
        if (w, h) == (320, 568) and not owned:
            choose(page, "#dammen-menu .option-card.look-classic")  # the classic look
            page.wait_for_timeout(100)
        page.screenshot(path=str(SHOTS / f"dammen-menu-{w}x{h}{'-full' if owned else ''}.png"), full_page=True)
        page.evaluate(f"window.__bubbels.dam.choose({{ variant: '{variant}', mode: 'cpu', level: {3 if owned else 1} }})")
        page.click("#dammen-play")
        page.wait_for_timeout(400)
        cell = dam_fits(page, w, h, label, problems)
        print(f"[dammen {label}] square {cell:.0f} px")
        st = page.evaluate("window.__bubbels.dam.state()")
        if st["size"] != (10 if variant == "big" else 8):
            problems.append(f"dammen {label}: board size {st['size']}")
        if cell < 44:
            # small squares: a tap a third of a square off still reaches the piece
            m = st["moves"][0]
            box = page.locator(f".dsq[data-i='{m['from']}']").bounding_box()
            page.mouse.click(box["x"] + box["width"] * 1.25, box["y"] + box["height"] * 0.5)
            if (page.evaluate("window.__bubbels.dam.state().sel") or {}).get("from") != m["from"] and not any(x["from"] == (page.evaluate("window.__bubbels.dam.state().sel") or {}).get("from") for x in st["moves"]):
                problems.append(f"dammen {label}: a near tap reached no piece")
        st = page.evaluate("window.__bubbels.dam.state()")
        page.click(f".dsq[data-i='{st['moves'][-1]['from']}']")
        page.wait_for_timeout(150)
        page.screenshot(path=str(SHOTS / f"dammen-{w}x{h}{'-full' if owned else ''}.png"))
        if owned:
            # hard on the big board: the page keeps drawing frames while the computer thinks
            page.evaluate("window.__frames = 0; (function f() { window.__frames++; requestAnimationFrame(f); })()")
            dam_play(page, page.evaluate("window.__bubbels.dam.state()")["moves"][-1])
            st = page.evaluate("window.__bubbels.dam.state()")
            if st["turn"] != 1 or st["history"] != 2:
                problems.append(f"dammen {label}: hard did not answer ({st['history']} moves)")
            if page.evaluate("window.__frames") < 20:
                problems.append(f"dammen {label}: only {page.evaluate('window.__frames')} frames while the computer thought")
        if errors:
            problems.append(f"dammen {label}: page errors {errors[:2]}")
        ctx.close()


# ---------- Tijgers en geitjes (Bagh-Chal) ----------

def _bagh_lines():
    """The points one step away along a line, and the jumps (over, to), as in rules.js."""
    nbr, jumps = [], []
    for i in range(25):
        r, c = divmod(i, 5)
        ns, js = [], []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            if dr and dc and (r + c) % 2:
                continue
            if 0 <= r + dr < 5 and 0 <= c + dc < 5:
                ns.append((r + dr) * 5 + c + dc)
            if 0 <= r + 2 * dr < 5 and 0 <= c + 2 * dc < 5:
                js.append(((r + dr) * 5 + c + dc, (r + 2 * dr) * 5 + c + 2 * dc))
        nbr.append(ns)
        jumps.append(js)
    return nbr, jumps


BAGH_NBR, BAGH_JUMPS = _bagh_lines()


def bagh_state(page):
    return page.evaluate("window.__bubbels.bagh.state()")


def bagh_wait(page, timeout=20000):
    """Until no piece is moving and the computer is not thinking."""
    page.wait_for_function("(() => { const s = window.__bubbels.bagh.state(); return s && (!s.busy || s.over); })()", timeout=timeout)


def bagh_capturable(board):
    out = set()
    for i, v in enumerate(board):
        if v == 2:
            for over, to in BAGH_JUMPS[i]:
                if board[over] == 1 and not board[to]:
                    out.add(over)
    return out


def bagh_after(board, m):
    b = list(board)
    if m["from"] < 0:
        b[m["to"]] = 1
    else:
        b[m["to"]], b[m["from"]] = b[m["from"]], 0
    if m["over"] >= 0:
        b[m["over"]] = 0
    return b


def bagh_tiger_moves(board):
    n = 0
    for i, v in enumerate(board):
        if v == 2:
            n += sum(1 for j in BAGH_NBR[i] if not board[j])
            n += sum(1 for over, to in BAGH_JUMPS[i] if board[over] == 1 and not board[to])
    return n


def bagh_sensible_goat(st):
    """A child who plays the goats sensibly: keeps every goat safe when it can, and hems the tigers in."""
    moves = st["moves"]
    safe = [m for m in moves if not bagh_capturable(bagh_after(st["board"], m))] or moves
    return min(safe, key=lambda m: (bagh_tiger_moves(bagh_after(st["board"], m)), m["to"], m["from"]))


def bagh_play(page, m, how="tap"):
    """Play one move by real input: a tap on the point (placing), tap-tap, or a mouse drag."""
    before = bagh_state(page)["history"]
    if m["from"] < 0:
        page.click(f".bpt[data-i='{m['to']}']")
    elif how == "drag":
        a = page.locator(f".bpt[data-i='{m['from']}']").bounding_box()
        b = page.locator(f".bpt[data-i='{m['to']}']").bounding_box()
        page.mouse.move(a["x"] + a["width"] / 2, a["y"] + a["height"] / 2)
        page.mouse.down()
        for k in range(1, 9):
            page.mouse.move(a["x"] + a["width"] / 2 + (b["x"] - a["x"]) * k / 8, a["y"] + a["height"] / 2 + (b["y"] - a["y"]) * k / 8)
        page.mouse.up()
    else:
        if bagh_state(page)["sel"] != m["from"]:
            page.click(f".bpt[data-i='{m['from']}']")
        page.click(f".bpt[data-i='{m['to']}']")
    page.wait_for_function(f"(() => {{ const s = window.__bubbels.bagh.state(); return s.history !== {before} || s.over; }})()", timeout=6000)
    bagh_wait(page)


def bagh_fits(page, w, h, label, problems):
    """The field, the chips, the meadow and the HUD buttons stay on screen; points 44 px or more; no sideways scroll."""
    for sel in ("#baghchal-board", "#baghchal-turn", "#baghchal-meadow", "#baghchal-back", "#baghchal-undo"):
        r = page.locator(sel).bounding_box()
        if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
            problems.append(f"baghchal {label}: {sel} off screen ({r})")
    for sel in ("#baghchal-back", "#baghchal-undo", ".bpt >> nth=0", ".bpt >> nth=24"):
        r = page.locator(sel).bounding_box()
        if r and min(r["width"], r["height"]) < 44:
            problems.append(f"baghchal {label}: {sel} only {r['width']:.0f}x{r['height']:.0f}")
    if page.evaluate("document.documentElement.scrollWidth") > w:
        problems.append(f"baghchal {label}: sideways scroll")
    return page.locator(".bpt >> nth=0").bounding_box()["width"]


def baghchal_flow(browser, base, problems):
    """Tijgers en geitjes on the web build: medium and hard offer only OK; two players: a goat
    placed next to a tiger is jumped by a real drag and hops off to the meadow, the take-back puts
    it back, then the tigers capture five and win (not counted); against easy as the goats: a whole
    game played to the end by real taps and drags (placing, tap-tap, a drag dropped off the field
    that keeps the piece picked up), a take-back, back + keep playing, the win counted; the Android
    back button."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion="reduce")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-baghchal .tile-name").strip() != "Tijgers en geitjes (Bagh\u2011Chal)":
        problems.append(f"baghchal: tile says {page.inner_text('#tile-baghchal .tile-name')!r}")
    group = page.evaluate("document.querySelector('#tile-baghchal').closest('.tile-group')?.contains(document.querySelector('#tile-dammen'))")
    if not group:
        problems.append("baghchal: the tile is not in the section with Dammen")
    page.click("#tile-baghchal")
    page.wait_for_timeout(250)
    for sel in (".bagh-level[data-level='2']", ".bagh-level[data-level='3']"):
        choose(page, sel)
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"baghchal: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "baghchal-1-menu.png"), full_page=True)

    # two players: a capture by a real drag, the meadow, a take-back, then the tigers win
    page.click(".bagh-opt.mode-duo")
    page.click("#baghchal-play")
    page.wait_for_timeout(300)
    bagh_fits(page, 390, 844, "390x844", problems)
    if "Tik op een leeg punt" not in page.inner_text("#baghchal-status"):
        problems.append(f"baghchal: the placing hint says {page.inner_text('#baghchal-status')!r}")
    if page.locator(".bpt.place").count() != 21:
        problems.append(f"baghchal: {page.locator('.bpt.place').count()} free points shown while placing, expected 21")
    bagh_play(page, {"from": -1, "to": 1, "over": -1})
    page.click(".bpt[data-i='0']")  # the corner tiger: its dots, and the goat it would jump
    page.wait_for_timeout(100)
    targets = page.evaluate("[...document.querySelectorAll('.bpt.target')].map((e) => Number(e.dataset.i)).sort((a, b) => a - b)")
    if targets != [2, 5, 6] or page.locator(".bpt.over").count() != 1:
        problems.append(f"baghchal: the corner tiger shows dots {targets} and {page.locator('.bpt.over').count()} goat to jump")
    page.screenshot(path=str(SHOTS / "baghchal-2-duo-dots.png"))
    bagh_play(page, {"from": 0, "to": 2, "over": 1}, how="drag")
    st = bagh_state(page)
    if st["captured"] != 1 or st["board"][1] or st["board"][2] != 2 or page.locator("#baghchal-meadow .bagh-spot[data-full='true']").count() != 1:
        problems.append(f"baghchal: the drag capture left captured={st['captured']}, board {st['board'][:3]}")
    page.screenshot(path=str(SHOTS / "baghchal-3-meadow.png"))
    if not st["canUndo"]:
        problems.append("baghchal: no take-back after a move in a game together")
    page.click("#baghchal-undo")
    page.wait_for_timeout(150)
    st = bagh_state(page)
    if st["captured"] != 0 or st["board"][1] != 1 or st["board"][0] != 2 or st["turn"] != 2:
        problems.append(f"baghchal: the take-back left captured={st['captured']}, board {st['board'][:3]}, turn {st['turn']}")
    for ply in range(80):
        st = bagh_state(page)
        if st["over"]:
            break
        if st["turn"] == 1:
            # the goats walk into the tigers' way: a goat that can be jumped at once
            m = next((m for m in st["moves"] if bagh_capturable(bagh_after(st["board"], m))), st["moves"][0])
        else:
            m = next((m for m in st["moves"] if m["over"] >= 0), st["moves"][0])
        bagh_play(page, m, how="drag" if ply % 4 == 3 and m["from"] >= 0 else "tap")
    st = bagh_state(page)
    if not st["over"] or st["over"].get("winner") != 2 or st["captured"] != 5:
        problems.append(f"baghchal: the game together did not end with five goats in the meadow: {st['over']}, {st['captured']}")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "baghchal-4-duo-win.png"))
    if page.inner_text("#ov-title").strip() != "De tijgers winnen!":
        problems.append(f"baghchal: end card says {page.inner_text('#ov-title')!r}")
    if page.evaluate("(window.__bubbels.save().games.baghchal || {}).stars || {}"):
        problems.append("baghchal: a game played together was counted")
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(200)

    # against easy as the goats: whole games by real input until the goats win (easy loses often)
    choose(page, ".bagh-level[data-level='1']")
    page.click(".bagh-opt.side-goats")
    won = False
    for attempt in range(4):
        page.click("#baghchal-play")
        page.wait_for_timeout(300)
        bagh_wait(page)
        dropped = took_back = kept = False
        for ply in range(400):
            st = bagh_state(page)
            if st["over"]:
                break
            if st["turn"] != 1 or not st["moves"]:
                bagh_wait(page)
                continue
            m = bagh_sensible_goat(st)
            if attempt == 0 and not took_back and st["history"] == 4:
                # a take-back: the child's move and the computer's answer
                bagh_play(page, m)
                if not bagh_state(page)["over"]:
                    page.click("#baghchal-undo")
                    page.wait_for_timeout(150)
                    after = bagh_state(page)
                    if after["history"] != 4 or after["turn"] != 1 or after["board"] != st["board"]:
                        problems.append(f"baghchal: the take-back against easy left {after['history']} moves")
                took_back = True
                continue
            if attempt == 0 and not kept and st["history"] == 8:
                page.evaluate("window.__bubbels.back()")  # the Android back button
                page.wait_for_timeout(200)
                if not page.is_visible("#baghchal-continue"):
                    problems.append("baghchal: the back button did not lead to the menu with 'keep playing'")
                page.click("#baghchal-continue")
                page.wait_for_timeout(200)
                kept = True
                continue
            if m["from"] >= 0 and not dropped:
                # a drag dropped off the field: the piece goes back and stays picked up
                a = page.locator(f".bpt[data-i='{m['from']}']").bounding_box()
                page.mouse.move(a["x"] + a["width"] / 2, a["y"] + a["height"] / 2)
                page.mouse.down()
                page.mouse.move(a["x"] + 20, a["y"] + 40)
                page.mouse.move(195, 40)
                page.mouse.up()
                page.wait_for_timeout(100)
                st2 = bagh_state(page)
                if st2["history"] != st["history"] or st2["sel"] != m["from"]:
                    problems.append(f"baghchal: a drag dropped off the field moved something or dropped the piece ({st2['sel']})")
                page.screenshot(path=str(SHOTS / "baghchal-6-picked-up.png"))
                dropped = True
            how = "drag" if m["from"] >= 0 and ply % 3 == 0 else "tap"
            bagh_play(page, m, how=how)
            if attempt == 0 and ply == 30:
                page.screenshot(path=str(SHOTS / "baghchal-5-vs-easy.png"))
        st = bagh_state(page)
        if not st["over"]:
            problems.append(f"baghchal: the game against easy did not end ({st['history']} moves)")
            break
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
        if st["over"].get("winner") == 1:
            won = True
            page.screenshot(path=str(SHOTS / "baghchal-7-goats-win.png"))
            if page.inner_text("#ov-title").strip() != "Jij wint!":
                problems.append(f"baghchal: the win card says {page.inner_text('#ov-title')!r}")
            stars = page.evaluate("(window.__bubbels.save().games.baghchal || {}).stars || {}")
            if stars.get("cpu-goats-1") != 1:
                problems.append(f"baghchal: the win was not counted: {stars}")
            page.click("#ov-buttons button >> text=Menu")
            break
        print(f"[baghchal] easy game {attempt + 1}: {st['over']}")
        page.click("#ov-buttons button >> text=Menu")
        page.wait_for_timeout(200)
    if not won:
        problems.append("baghchal: four games as sensible goats never beat easy")
    page.wait_for_timeout(200)
    if "1" not in page.inner_text(".bagh-level[data-level='1']"):
        problems.append("baghchal: the menu does not show the win on Easy")
    page.evaluate("document.querySelector('#screen-baghchal-menu [data-go=home]').click()")
    if errors:
        problems.append(f"baghchal: page errors {errors[:3]}")
    ctx.close()


def baghchal_back_mid_move(browser, base, problems):
    """Back while the winning move is still on its way: the game ends on the menu, and "keep
    playing" opens the finished field with its end card (animations on, unlike baghchal_flow)."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-baghchal")
    page.wait_for_timeout(200)
    page.click(".bagh-opt.mode-duo")
    page.click("#baghchal-play")
    page.wait_for_timeout(300)
    # four goats already in the meadow; the corner tiger can take the fifth
    board = [2, 1, 0, 0, 2] + [0] * 5 + [0, 0, 1, 0, 0] + [0] * 5 + [2, 0, 0, 0, 2]
    page.evaluate(f"window.__bubbels.bagh.setGame({board}, 2, 0, 4)")
    page.wait_for_timeout(150)
    page.click(".bpt[data-i='0']")
    page.click(".bpt[data-i='2']")
    page.evaluate("window.__bubbels.back()")  # the Android back button, while the tiger jumps
    page.wait_for_timeout(150)
    if not page.is_visible("#screen-baghchal-menu"):
        problems.append("baghchal back mid-move: not on the menu")
    page.wait_for_function("!!window.__bubbels.bagh.state().over", timeout=5000)
    page.wait_for_timeout(1200)
    if page.is_visible("#overlay"):
        problems.append("baghchal back mid-move: an end card over the menu")
    if page.is_visible("#baghchal-continue"):
        page.click("#baghchal-continue")
    else:
        page.click("#baghchal-play")  # the menu was redrawn without "keep playing": nothing to check
        problems.append("baghchal back mid-move: no 'keep playing' to open the finished game")
    page.wait_for_selector("#overlay:not([hidden])", timeout=3000)
    if page.inner_text("#ov-title").strip() != "De tijgers winnen!":
        problems.append(f"baghchal back mid-move: keep playing shows {page.inner_text('#ov-title')!r}")
    page.screenshot(path=str(SHOTS / "baghchal-8-back-mid-move.png"))
    if errors:
        problems.append(f"baghchal back mid-move: page errors {errors[:2]}")
    ctx.close()


def baghchal_layouts(browser, base, problems):
    """Tijgers en geitjes at 320x568, sideways 844x390 and 568x320, 390x844 in English and on
    desktop, every point 44 px or more; in the full version the hard computer (as the goats, it
    starts) thinks in a worker while the page keeps drawing."""
    for w, h, owned in ((320, 568, False), (844, 390, False), (568, 320, False), (390, 844, False), (1280, 800, False), (390, 844, True)):
        mobile = w < 1000
        english = (w, h) == (390, 844) and not owned
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h}{' full' if owned else ''}{' en' if english else ''}"
        if english and page.inner_text("#tile-baghchal .tile-name").strip() != "Tigers and Goats (Bagh\u2011Chal)":
            problems.append(f"baghchal {label}: English tile says {page.inner_text('#tile-baghchal .tile-name')!r}")
        page.click("#tile-baghchal")
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / f"baghchal-menu-{w}x{h}{'-full' if owned else ''}.png"), full_page=True)
        if owned:
            page.evaluate("window.__frames = 0; (function f() { window.__frames++; requestAnimationFrame(f); })()")
        page.evaluate(f"window.__bubbels.bagh.choose({{ mode: 'cpu', level: {3 if owned else 1}, side: '{'tigers' if owned else 'goats'}' }})")
        page.click("#baghchal-play")
        page.wait_for_timeout(400)
        cell = bagh_fits(page, w, h, label, problems)
        print(f"[baghchal {label}] point {cell:.0f} px")
        if owned:
            bagh_wait(page)
            st = bagh_state(page)
            if st["turn"] != 2 or st["history"] != 1 or st["toPlace"] != 19:
                problems.append(f"baghchal {label}: hard goats did not start ({st['history']} moves)")
            # a tiger move by taps, and hard answers in its worker while the page keeps drawing
            page.evaluate("window.__frames = 0")
            bagh_play(page, next(m for m in st["moves"] if m["over"] < 0))
            st = bagh_state(page)
            if st["turn"] != 2 or st["history"] != 3:
                problems.append(f"baghchal {label}: hard did not answer ({st['history']} moves)")
            if page.evaluate("window.__frames") < 20:
                problems.append(f"baghchal {label}: only {page.evaluate('window.__frames')} frames while the computer thought")
        else:
            # a few goats placed and one picked up, for the screenshot
            for k in range(3):
                st = bagh_state(page)
                bagh_play(page, bagh_sensible_goat(st))
        page.screenshot(path=str(SHOTS / f"baghchal-{w}x{h}{'-full' if owned else ''}.png"))
        if errors:
            problems.append(f"baghchal {label}: page errors {errors[:2]}")
        ctx.close()


# ---------- Schaken ----------

def sk_sq(name):
    """'e2' -> the square's index (a8 is 0, h1 63), as in rules.js."""
    return (8 - int(name[1])) * 8 + "abcdefgh".index(name[0])


def sk_state(page):
    return page.evaluate("window.__bubbels.schaak.state()")


def sk_wait(page, timeout=20000):
    """Until no piece is moving and the computer is not thinking."""
    page.wait_for_function("(() => { const s = window.__bubbels.schaak.state(); return s && (!s.busy || s.over); })()", timeout=timeout)


def sk_click(page, name):
    page.click(f".ssq[data-sq='{name}']")


def sk_drag(page, a, b, end=None):
    """A real mouse drag from square a to square b (or to a point `end`)."""
    ra = page.locator(f".ssq[data-sq='{a}']").bounding_box()
    x0, y0 = ra["x"] + ra["width"] / 2, ra["y"] + ra["height"] / 2
    if end is None:
        rb = page.locator(f".ssq[data-sq='{b}']").bounding_box()
        end = (rb["x"] + rb["width"] / 2, rb["y"] + rb["height"] / 2)
    page.mouse.move(x0, y0)
    page.mouse.down()
    for k in range(1, 9):
        page.mouse.move(x0 + (end[0] - x0) * k / 8, y0 + (end[1] - y0) * k / 8)
    page.mouse.up()


def sk_move(page, text, how="tap", promo_kind=None):
    """Play one move ('e2e4', 'c7c8n') by real input: tap-tap or a drag, and the picker for a promotion."""
    before = sk_state(page)["history"]
    a, b = text[:2], text[2:4]
    if how == "drag":
        sk_drag(page, a, b)
    else:
        if sk_state(page)["sel"] != sk_sq(a):
            sk_click(page, a)
        sk_click(page, b)
    if len(text) == 5:
        page.wait_for_selector(".schaak-promo")
        page.click(f".schaak-promo-btn[data-kind='{promo_kind or {'q': 5, 'r': 4, 'b': 3, 'n': 2}[text[4]]}']")
    page.wait_for_function(f"(() => {{ const s = window.__bubbels.schaak.state(); return s.history !== {before} || s.over; }})()", timeout=6000)
    sk_wait(page)


def sk_fits(page, w, h, label, problems):
    """The board, the chips, the status and the HUD buttons stay on screen; no sideways scroll."""
    for sel in ("#schaak-board", "#schaak-turn", "#schaak-status", "#schaak-back", "#schaak-undo"):
        r = page.locator(sel).bounding_box()
        if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
            problems.append(f"schaak {label}: {sel} off screen ({r})")
    for sel in ("#schaak-back", "#schaak-undo") + (("#schaak-hint",) if page.is_visible("#schaak-hint") else ()):
        r = page.locator(sel).bounding_box()
        if r and min(r["width"], r["height"]) < 44:
            problems.append(f"schaak {label}: {sel} only {r['width']:.0f}x{r['height']:.0f}")
        if r and (r["y"] + r["height"] > h + 0.5 or r["x"] + r["width"] > w + 0.5):
            problems.append(f"schaak {label}: {sel} off screen ({r})")
    if page.evaluate("document.documentElement.scrollWidth") > w:
        problems.append(f"schaak {label}: sideways scroll")
    board = page.locator("#schaak-board").bounding_box()
    cell = page.locator(".ssq >> nth=0").bounding_box()["width"]
    if w < 500 and board["width"] < w - 12:
        problems.append(f"schaak {label}: the board uses {board['width']:.0f} of {w} px")
    return cell


# a two-player game by real taps and drags: en passant, a promotion (to a knight), castling, mate
SK_DUO = ["e2e4", "a7a6", "e4e5", "d7d5", "e5d6", "c8d7", "d6c7", "a6a5", "c7c8n", "a8a6", "g1h3", "a5a4",
          "f1c4", "a6c6", "e1g1", "b7b6", "d1h5", "b6b5", "h5f7"]


def schaak_flow(browser, base, problems):
    """Schaken on the web build: the tile in Bordspellen, medium and hard offer only OK; two players
    by real taps and drags with en passant, a promotion (the picker, "not yet", then a knight),
    castling and Scholar's-mate style checkmate (not counted); the glow on a piece's squares, a
    ring on a capture, a drag dropped off the board that keeps the piece picked up; against easy: a
    move, the computer's answer, the take-back of both, a move by drag, the hint, back + keep
    playing, a king in check glowing with only its saving moves, and a mate that is counted."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion="reduce")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-schaak .tile-name").strip() != "Schaken":
        problems.append(f"schaak: tile says {page.inner_text('#tile-schaak .tile-name')!r}")
    if not page.evaluate("document.querySelector('#tile-schaak').closest('.tile-group')?.contains(document.querySelector('#tile-dammen'))"):
        problems.append("schaak: the tile is not in the section with Dammen")
    page.click("#tile-schaak")
    page.wait_for_timeout(250)
    for sel in (".schaak-level[data-level='2']", ".schaak-level[data-level='3']"):
        choose(page, sel)
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"schaak: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "schaak-1-menu.png"), full_page=True)

    # two players
    page.click(".schaak-opt.mode-duo")
    page.click("#schaak-play")
    page.wait_for_timeout(300)
    sk_fits(page, 390, 844, "390x844", problems)
    if page.is_visible("#schaak-hint"):
        problems.append("schaak: the hint button shows in a game together")
    sk_click(page, "g1")
    glow = sorted(page.evaluate("[...document.querySelectorAll('.ssq.target')].map((e) => e.dataset.sq)"))
    if glow != ["f3", "h3"]:
        problems.append(f"schaak: the knight on g1 shows {glow}")
    sk_click(page, "e7")  # a black piece is no target: the knight is put down, nothing moves
    if sk_state(page)["sel"] is not None or sk_state(page)["history"] != 0:
        problems.append("schaak: a tap on the other side's piece did something")
    for ply, mv in enumerate(SK_DUO):
        if mv == "e5d6":
            sk_click(page, "e5")
            caps = page.evaluate("[...document.querySelectorAll('.ssq.capture')].map((e) => e.dataset.sq)")
            if caps != ["d6"]:
                problems.append(f"schaak: en passant is not shown as a capture on d6: {caps}")
            page.screenshot(path=str(SHOTS / "schaak-2-en-passant.png"))
        if mv == "c7c8n":
            sk_click(page, "c7")
            sk_click(page, "c8")
            page.wait_for_selector(".schaak-promo")
            kinds = page.evaluate("[...document.querySelectorAll('.schaak-promo-btn')].map((e) => Number(e.dataset.kind))")
            if kinds != [5, 4, 3, 2] or "first" not in (page.get_attribute(".schaak-promo-btn >> nth=0", "class") or ""):
                problems.append(f"schaak: the promotion picker offers {kinds}")
            for sel in (".schaak-promo-btn >> nth=0", ".schaak-promo-cancel"):
                r = page.locator(sel).bounding_box()
                if min(r["width"], r["height"]) < 44:
                    problems.append(f"schaak: {sel} in the picker is only {r['width']:.0f}x{r['height']:.0f}")
            page.screenshot(path=str(SHOTS / "schaak-3-promotion.png"))
            page.click(".schaak-promo-cancel")  # not yet: the pawn stays picked up
            page.wait_for_timeout(100)
            st = sk_state(page)
            if st["promo"] or st["sel"] != sk_sq("c7") or st["history"] != ply:
                problems.append(f"schaak: 'not yet' left promo {st['promo']}, sel {st['sel']}")
            sk_click(page, "c8")
            page.wait_for_selector(".schaak-promo")
            before = sk_state(page)["history"]
            page.click(".schaak-promo-btn[data-kind='2']")
            page.wait_for_function(f"window.__bubbels.schaak.state().history !== {before}", timeout=5000)
            sk_wait(page)
            if sk_state(page)["board"][sk_sq("c8")] != 2:
                problems.append("schaak: the pawn did not become a knight on c8")
            continue
        if mv == "d1h5":
            # a drag dropped off the board: nothing moves, the queen stays picked up
            sk_drag(page, "d1", None, end=(195, 40))
            page.wait_for_timeout(100)
            st = sk_state(page)
            if st["history"] != ply or st["sel"] != sk_sq("d1"):
                problems.append(f"schaak: a drag dropped off the board moved something or dropped the piece ({st['sel']})")
        sk_move(page, mv, how="drag" if mv in ("g1h3", "f1c4", "a6c6") else "tap")
        st = sk_state(page)
        if mv == "e5d6" and st["board"][sk_sq("d5")]:
            problems.append("schaak: en passant left the pawn on d5")
        if mv == "e1g1":
            if st["board"][sk_sq("g1")] != 6 or st["board"][sk_sq("f1")] != 4 or st["board"][sk_sq("h1")]:
                problems.append("schaak: castling did not put the king on g1 and the rook on f1")
            page.screenshot(path=str(SHOTS / "schaak-4-castled.png"))
    st = sk_state(page)
    if st["over"] != {"winner": 1, "reason": "mate"}:
        problems.append(f"schaak: the two-player game did not end in mate: {st['over']}")
    if st["check"] != sk_sq("e8") or page.locator(".ssq.check").count() != 1:
        problems.append(f"schaak: the mated king does not glow ({st['check']})")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "schaak-5-mate.png"))
    if page.inner_text("#ov-title").strip() != "Schaakmat! Wit wint!":
        problems.append(f"schaak: end card says {page.inner_text('#ov-title')!r}")
    if page.evaluate("(window.__bubbels.save().games.schaak || {}).stars || {}"):
        problems.append("schaak: a game played together was counted")
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(200)

    # against easy: a move, the answer, the take-back, a drag, the hint, back + keep playing
    choose(page, ".schaak-level[data-level='1']")
    page.click("#schaak-play")
    page.wait_for_timeout(300)
    if not page.is_visible("#schaak-hint"):
        problems.append("schaak: no hint button against easy")
    sk_move(page, "e2e4")
    sk_wait(page)
    st = sk_state(page)
    if st["history"] != 2 or st["turn"] != 1:
        problems.append(f"schaak: after one move against easy: {st['history']} moves, turn {st['turn']}")
    page.screenshot(path=str(SHOTS / "schaak-6-vs-easy.png"))
    page.click("#schaak-undo")
    page.wait_for_timeout(150)
    st = sk_state(page)
    if st["history"] != 0 or st["turn"] != 1 or st["board"][sk_sq("e2")] != 1:
        problems.append(f"schaak: the take-back left {st['history']} moves, turn {st['turn']}")
    sk_move(page, "d2d4", how="drag")
    sk_wait(page)
    if sk_state(page)["history"] != 2:
        problems.append("schaak: a drag against easy did not play")
    page.click("#schaak-hint")
    page.wait_for_timeout(150)
    st = sk_state(page)
    if not st["hint"] or page.locator(".ssq.hint").count() != 2 or st["sel"] != st["hint"]["from"]:
        problems.append(f"schaak: the hint shows {st['hint']} on {page.locator('.ssq.hint').count()} squares")
    page.screenshot(path=str(SHOTS / "schaak-7-hint.png"))
    to = st["hint"]["to"]
    before = st["history"]
    page.click(f".ssq[data-i='{to}']")
    if page.is_visible(".schaak-promo"):
        page.click(".schaak-promo-btn >> nth=0")
    page.wait_for_function(f"window.__bubbels.schaak.state().history !== {before}", timeout=5000)
    sk_wait(page)
    page.evaluate("window.__bubbels.back()")  # the Android back button
    page.wait_for_timeout(200)
    if not page.is_visible("#schaak-continue"):
        problems.append("schaak: the back button did not lead to the menu with 'keep playing'")
    page.click("#schaak-continue")
    page.wait_for_timeout(200)
    if sk_state(page)["history"] != 4:
        problems.append(f"schaak: keep playing lost moves ({sk_state(page)['history']})")

    # a king in check: it glows, only saving moves count, a piece that cannot help says so
    page.evaluate("window.__bubbels.schaak.setFen('4k3/8/8/8/8/8/4q3/R3K3 w - - 0 1')")
    page.wait_for_timeout(150)
    if sk_state(page)["check"] != sk_sq("e1") or "Schaak" not in page.inner_text("#schaak-status"):
        problems.append(f"schaak: check shows {sk_state(page)['check']}, status {page.inner_text('#schaak-status')!r}")
    sk_click(page, "a1")
    if "schaak" not in page.inner_text("#schaak-status").lower() or sk_state(page)["sel"] is not None:
        problems.append(f"schaak: a rook that cannot help says {page.inner_text('#schaak-status')!r}")
    sk_click(page, "e1")
    if page.evaluate("[...document.querySelectorAll('.ssq.capture')].map((e) => e.dataset.sq)") != ["e2"]:
        problems.append("schaak: the king in check does not show the capture on e2")
    page.screenshot(path=str(SHOTS / "schaak-8-check.png"))

    # a mate against easy is counted
    page.evaluate("window.__bubbels.schaak.setFen('6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1')")
    page.wait_for_timeout(150)
    sk_move(page, "a1a8")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    if page.inner_text("#ov-title").strip() != "Schaakmat! Jij wint!":
        problems.append(f"schaak: the win card says {page.inner_text('#ov-title')!r}")
    stars = page.evaluate("(window.__bubbels.save().games.schaak || {}).stars || {}")
    if stars.get("cpu-1") != 1:
        problems.append(f"schaak: the win was not counted: {stars}")
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(200)
    if "1" not in page.inner_text(".schaak-level[data-level='1']"):
        problems.append("schaak: the menu does not show the win on Easy")
    page.evaluate("document.querySelector('#screen-schaak-menu [data-go=home]').click()")
    if errors:
        problems.append(f"schaak: page errors {errors[:3]}")
    ctx.close()


def schaak_layouts(browser, base, problems):
    """Schaken at 320x568, 568x320, 390x844 in English, 844x390 and on desktop: everything on
    screen, the board as wide as the phone, a near tap reaching a piece where squares are under 44
    px; in the full version the hard computer thinks in a worker while the page keeps drawing
    (animations on)."""
    for w, h, owned in ((320, 568, False), (568, 320, False), (390, 844, False), (844, 390, False), (1280, 800, False), (390, 844, True)):
        mobile = w < 1000
        english = (w, h) == (390, 844) and not owned
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h}{' full' if owned else ''}{' en' if english else ''}"
        if english and page.inner_text("#tile-schaak .tile-name").strip() != "Chess":
            problems.append(f"schaak {label}: English tile says {page.inner_text('#tile-schaak .tile-name')!r}")
        page.click("#tile-schaak")
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / f"schaak-menu-{w}x{h}{'-full' if owned else ''}.png"), full_page=True)
        page.evaluate(f"window.__bubbels.schaak.choose({{ mode: 'cpu', level: {3 if owned else 1} }})")
        page.click("#schaak-play")
        page.wait_for_timeout(400)
        cell = sk_fits(page, w, h, label, problems)
        print(f"[schaak {label}] square {cell:.0f} px")
        if english and page.inner_text("#schaak-status").strip() != "Your turn":
            problems.append(f"schaak {label}: the status says {page.inner_text('#schaak-status')!r}")
        if cell < 44:
            # small squares: a tap just over the edge of the e2 pawn's square (on the empty e3) still picks the pawn up
            r = page.locator(".ssq[data-sq='e2']").bounding_box()
            page.mouse.click(r["x"] + r["width"] / 2, r["y"] - 3)
            if sk_state(page)["sel"] != sk_sq("e2"):
                problems.append(f"schaak {label}: a near tap reached {sk_state(page)['sel']}, not the e2 pawn")
            sk_click(page, "e2")  # put it down
        # a piece picked up: a tap inside the empty g3, right next to the glowing f3, plays nothing
        sk_click(page, "g1")
        r = page.locator(".ssq[data-sq='g3']").bounding_box()
        page.mouse.click(r["x"] + 3, r["y"] + r["height"] / 2)
        page.wait_for_timeout(150)
        st = sk_state(page)
        if st["history"] != 0 or st["sel"] is not None:
            problems.append(f"schaak {label}: a tap on g3 next to a target played or kept the knight ({st['history']} moves, sel {st['sel']})")
        if owned:
            page.evaluate("window.__frames = 0; (function f() { window.__frames++; requestAnimationFrame(f); })()")
            sk_move(page, "e2e4")
            sk_wait(page)
            st = sk_state(page)
            if st["turn"] != 1 or st["history"] != 2:
                problems.append(f"schaak {label}: hard did not answer ({st['history']} moves)")
            if page.evaluate("window.__frames") < 20:
                problems.append(f"schaak {label}: only {page.evaluate('window.__frames')} frames while the computer thought")
        else:
            sk_click(page, "g1")
        page.screenshot(path=str(SHOTS / f"schaak-{w}x{h}{'-full' if owned else ''}.png"))
        if errors:
            problems.append(f"schaak {label}: page errors {errors[:2]}")
        ctx.close()


# ---------- Ganzenbord ----------

def gans_state(page):
    return page.evaluate("window.__bubbels.gans.state()")


def gans_wait(page, phases=("roll", "count", "over"), timeout=20000):
    """Until the game waits for a child (a throw or a tap) or is over."""
    js = "(() => { const s = window.__bubbels.gans.state(); return s && %s.includes(s.phase) && (s.phase !== 'roll' || s.setup.players[s.turn] === 'kid'); })()" % json.dumps(list(phases))
    page.wait_for_function(js, timeout=timeout)


def ganzen_flow(browser, base, problems):
    """Ganzenbord on the web build: the winter and sea boards and a 3rd goose offer only OK; a game
    against the computer goose played to a win by taps with "count yourself" (every square tapped,
    one wrong tap that only shows where), the goose chain, the bridge, the win card and the counter;
    back + keep playing; the Android back button; no voice is ever asked for."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors, audio = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: "/voice/" in r.url and audio.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-ganzen .tile-name").strip() != "Ganzenbord":
        problems.append(f"ganzen: tile says {page.inner_text('#tile-ganzen .tile-name')!r}")
    page.click("#tile-ganzen")
    page.wait_for_timeout(250)
    for sel in (".ganzen-boardopt.board-winter", ".ganzen-boardopt.board-sea", ".ganzen-slot.slot-2", ".ganzen-slot.slot-3"):
        choose(page, sel)
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"ganzen: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "ganzen-1-menu.png"), full_page=True)

    # a child against the computer goose, counting yourself; the two dice are set for a short game
    page.click(".ganzen-count.count-on")
    page.evaluate("window.__bubbels.gans.fast(true)")
    page.evaluate("window.__bubbels.gans.rolls([[2, 3], [1, 1], [2, 2], [1, 1], [1, 4], [1, 1], [2, 2], [1, 1], [3, 3], [1, 1], [2, 2]])")
    page.click("#ganzen-play")
    page.wait_for_timeout(400)
    page.screenshot(path=str(SHOTS / "ganzen-2-start.png"))
    taps = wrong = 0
    for turn in range(40):
        gans_wait(page)
        st = gans_state(page)
        if st["phase"] == "over":
            break
        if st["phase"] == "roll":
            page.click("#ganzen-die")
            continue
        # counting: tap the glowing square (once, first, a wrong one that must change nothing)
        if wrong == 0:
            off = 0 if st["next"] != 0 else 2
            page.click(f".gsq[data-sq='{(st['next'] + 3) % 63 or 2}']")
            page.wait_for_timeout(150)
            after = gans_state(page)
            if after["next"] != st["next"] or after["shown"] != st["shown"]:
                problems.append("ganzen: a wrong tap moved the goose")
            if "gloeit" not in after["msg"]:
                problems.append(f"ganzen: a wrong tap says {after['msg']!r}")
            wrong = 1
        if st["next"] < 0:
            problems.append(f"ganzen: counting with nothing left to tap: {st}")
            break
        page.click(f".gsq[data-sq='{st['next']}']")
        taps += 1
        pops = page.evaluate("document.querySelectorAll('#ganzen-board .count-pop').length")
        if pops > 1:
            problems.append(f"ganzen: {pops} count badges at once")
        if taps == 2:
            page.wait_for_timeout(120)
            page.screenshot(path=str(SHOTS / "ganzen-3-count.png"))
        if taps == 8:
            # leave halfway and come back: the throw is finished at once, the game goes on
            page.click("#ganzen-back")
            page.wait_for_timeout(200)
            if not page.is_visible("#ganzen-continue"):
                problems.append("ganzen: no 'keep playing' halfway a game")
            page.click("#ganzen-continue")
            page.wait_for_timeout(300)
    st = gans_state(page)
    if st["winner"] != 0:
        problems.append(f"ganzen: the child's goose did not win: {st}")
    page.wait_for_selector("#overlay:not([hidden])", timeout=6000)
    page.screenshot(path=str(SHOTS / "ganzen-4-win.png"))
    if page.inner_text("#ov-title").strip() != "Jij wint!":
        problems.append(f"ganzen: end card says {page.inner_text('#ov-title')!r}")
    if page.evaluate("window.__bubbels.gans.wins()").get("won-classic") != 1:
        problems.append(f"ganzen: the win was not counted: {page.evaluate('window.__bubbels.gans.wins()')}")
    if taps < 12:
        problems.append(f"ganzen: only {taps} squares were counted by tapping")
    page.click("#ov-buttons button >> text=Nog een keer")
    page.wait_for_timeout(300)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(200)
    if not page.is_visible("#screen-ganzen-menu"):
        problems.append("ganzen: the back button did not lead to the menu")

    # leaving during the winning throw still wins: the counter goes up and the card shows
    page.click(".ganzen-count.count-off")
    page.evaluate("window.__bubbels.gans.rolls([[2, 3], [1, 1], [2, 2], [1, 1], [1, 4], [1, 1], [2, 2], [1, 1], [3, 3], [1, 1], [2, 2]])")
    page.click("#ganzen-play")
    left = False
    for turn in range(30):
        gans_wait(page, ("roll", "over"))
        st = gans_state(page)
        if st["phase"] == "over":
            break
        last = st["players"][0]["pos"] == 55
        page.click("#ganzen-die")
        if last:
            page.wait_for_function("window.__bubbels.gans.state().phase === 'moving'", timeout=5000, polling=20)
            page.click("#ganzen-back")
            left = True
            break
    page.wait_for_timeout(300)
    if not left:
        problems.append("ganzen: never reached the winning throw to leave during it")
    elif not page.is_visible("#overlay") or page.inner_text("#ov-title").strip() != "Jij wint!":
        problems.append("ganzen: leaving during the winning throw showed no win card")
    elif page.locator("#ganzen-continue").count():
        problems.append("ganzen: 'keep playing' offered for a game that was won")
    if page.evaluate("window.__bubbels.gans.wins()").get("won-classic") != 2:
        problems.append(f"ganzen: a win left halfway was not counted: {page.evaluate('window.__bubbels.gans.wins()')}")
    page.screenshot(path=str(SHOTS / "ganzen-5-left-win.png"))
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(150)
    if audio:
        problems.append(f"ganzen: a voice clip was loaded: {audio[:2]}")
    if errors:
        problems.append(f"ganzen: page errors {errors[:3]}")
    ctx.close()


def ganzen_layouts(browser, base, problems):
    """Ganzenbord at 320x568, sideways 844x390 and 568x320, desktop; the full version with four
    geese on the winter and sea boards; the die and the squares stay on screen; a near tap counts, a
    tap on the next stone does not."""
    for w, h, owned, board in ((320, 568, False, "classic"), (844, 390, False, "classic"), (568, 320, False, "classic"), (1280, 800, False, "classic"),
                               (390, 844, True, "winter"), (568, 320, True, "sea"), (320, 568, True, "sea")):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h}{' full ' + board if owned else ''}"
        if english and page.inner_text("#tile-ganzen .tile-name").strip() != "Game of the Goose":
            problems.append(f"ganzen {label}: English tile says {page.inner_text('#tile-ganzen .tile-name')!r}")
        page.click("#tile-ganzen")
        page.wait_for_timeout(200)
        players = "['kid', 'cpu', 'kid', 'cpu']" if owned else "['kid', 'kid']"
        page.evaluate(f"window.__bubbels.gans.choose({{ board: '{board}', players: {players}, count: true }})")
        page.wait_for_timeout(150)
        page.screenshot(path=str(SHOTS / f"ganzen-menu-{w}x{h}{'-full' if owned else ''}.png"), full_page=True)
        # every player button keeps its texts and its swap icon inside, without overlap
        bad = page.evaluate("""[...document.querySelectorAll('.ganzen-slot')].filter((b) => {
            const r = b.getBoundingClientRect();
            const swap = b.querySelector('.swap, .lock');
            const s = swap ? swap.getBoundingClientRect() : null;
            return [...b.querySelectorAll('.slot-name, .slot-kind > span')].some((t) => {
                const range = document.createRange();
                range.selectNodeContents(t);
                return [...range.getClientRects()].some((q) => q.right > r.right - 2 || (s && !b.classList.contains('locked') && q.right > s.left && q.left < s.right && q.top < s.bottom && q.bottom > s.top));
            }) || [...b.querySelectorAll('.slot-kind > span')].some((t) => t.getClientRects().length > 2); // "een kind" broken over 3+ lines
        }).map((b) => b.dataset.slot)""")
        if bad:
            problems.append(f"ganzen {label}: menu slots {bad} overflow or overlap the swap icon")
        page.evaluate("window.__bubbels.gans.fast(true)")
        page.evaluate("window.__bubbels.gans.rolls([[1, 2]])")
        page.click("#ganzen-play")
        page.wait_for_timeout(400)
        for sel in ("#ganzen-board", "#ganzen-die", "#ganzen-turn", "#ganzen-status", "#ganzen-back"):
            r = page.locator(sel).bounding_box()
            if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"ganzen {label}: {sel} off screen ({r})")
        for sel in ("#ganzen-die", "#ganzen-back"):
            r = page.locator(sel).bounding_box()
            if r and min(r["width"], r["height"]) < 44:
                problems.append(f"ganzen {label}: {sel} only {r['width']:.0f}x{r['height']:.0f}")
        if page.evaluate("document.documentElement.scrollWidth") > w:
            problems.append(f"ganzen {label}: sideways scroll")
        cell = page.locator(".gsq >> nth=1").bounding_box()["width"]
        print(f"[ganzen {label}] square {cell:.0f} px")
        page.click("#ganzen-die")
        gans_wait(page, ("count",))
        st = gans_state(page)
        # a tap on the middle of the next stone is that stone, never the glowing one (it only wiggles)
        nb = page.locator(f".gsq[data-sq='{st['next'] + 1}']").bounding_box()
        page.mouse.click(nb["x"] + nb["width"] / 2, nb["y"] + nb["height"] / 2)
        page.wait_for_timeout(150)
        if gans_state(page)["next"] != st["next"]:
            problems.append(f"ganzen {label}: a tap on stone {st['next'] + 1} counted for {st['next']}")
        # a tap half a square away from the glowing square still counts
        box = page.locator(f".gsq[data-sq='{st['next']}']").bounding_box()
        page.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 1.0)
        page.wait_for_timeout(150)
        if gans_state(page)["next"] == st["next"]:
            problems.append(f"ganzen {label}: a near tap did not count")
        page.screenshot(path=str(SHOTS / f"ganzen-{w}x{h}{'-full' if owned else ''}.png"))
        if errors:
            problems.append(f"ganzen {label}: page errors {errors[:2]}")
        ctx.close()


# A stand-in for the app's store plugin for the offer tests: nothing is owned until a purchase, and
# `window.__storeNext` says what the next purchase does: 'cancel' (the child or parent backs out in
# the store's own sheet), 'error', 'pending' (paid later) or 'buy'. A restore finds nothing.
STORE_APP = """
window.Capacitor = { isNativePlatform: () => true, getPlatform: () => 'android', Plugins: {} };
(() => {
  let owned = false;
  const done = [];
  window.__storeNext = 'cancel';
  window.CdvPurchase = { LogLevel: {WARNING: 1}, Platform: {GOOGLE_PLAY: 'gp', APPLE_APPSTORE: 'as'},
    ProductType: {NON_CONSUMABLE: 'nc'}, ErrorCode: {PAYMENT_CANCELLED: 1},
    store: { verbosity: 0, register() {},
      when() { const o = { approved: () => o, finished: (fn) => (done.push(fn), o), receiptUpdated: () => o }; return o; },
      initialize: async () => [], owned: () => owned, get: () => ({ pricing: { price: '€ 1,00' }, getOffer: () => ({}) }),
      order: async () => {
        const next = window.__storeNext;
        if (next === 'cancel') return { code: 1 };
        if (next === 'error') return { code: 99 };
        if (next === 'buy') { owned = true; done.forEach((fn) => fn()); }
        return null;
      },
      restorePurchases: async () => null } };
})();
"""


# ---------- Pachisi ----------

def _pa_paths():
    """Every seat's path (positions 1-83) as (row, col), as in rules.js."""
    def turn(r, c, seat):
        for _ in range(seat):
            r, c = 18 - c, r
        return (r, c)
    p = [None] + [(r, 9) for r in range(11, 19)] + [(r, 10) for r in range(18, 10, -1)]
    for seat in (1, 2, 3):
        p += [turn(r, 8, seat) for r in range(11, 19)] + [turn(18, 9, seat)] + [turn(r, 10, seat) for r in range(18, 10, -1)]
    p += [(r, 8) for r in range(11, 19)] + [(18, 9)] + [(r, 9) for r in range(17, 10, -1)]
    return [[None] + [turn(*p[i], seat) for i in range(1, 84)] for seat in range(4)]


PA_PATHS = _pa_paths()
PA_HOME = 84


def pa_state(page):
    return page.evaluate("window.__bubbels.pachisi.state()")


def pa_wait(page, timeout=20000):
    """Until the game waits for a child (a throw, a count or a move) or is over."""
    page.wait_for_function(
        "(() => { const s = window.__bubbels.pachisi.state(); if (!s) return false; if (s.over) return true;"
        " const kid = s.setup.players[s.turn] === 'kid'; return kid && ['roll', 'count', 'move'].includes(s.phase); })()",
        timeout=timeout,
    )


def pa_hit(page, kind, frm=None, pawn=None):
    """A real tap where the thing is drawn: on the pawn (its picture, not a hit centre) or on the
    glowing target."""
    st = pa_state(page)
    if kind == "target":
        box = page.locator("#pachisi-board .pp-target").bounding_box()
        if not box:
            raise AssertionError(f"pachisi: no glowing target: {st['hits']}")
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        return
    k = st["turn"]
    if pawn is None:
        pawn = next((i for i, pos in enumerate(st["pawns"][k]) if pos == frm), None)
    if pawn is None:
        raise AssertionError(f"pachisi: no pawn on {frm}: {st['pawns'][k]}")
    box = page.locator(f"#pachisi-board .ppawn[data-player='{k}'][data-pawn='{pawn}']").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.62)


def pa_count(page, problems=None, wrong=False):
    """Count yourself: tap every open shell (first a closed one, when `wrong`); in Ludo tap the die
    once per pip (a real tap where a pip not counted yet is drawn)."""
    st = pa_state(page)
    if st["mode"] == "ludo":
        for _ in range(st["pending"]["value"]):
            box = page.locator("#pachisi-tray .pdie-pip:not(.counted)").first.bounding_box()
            page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        return
    shells = st["pending"]["shells"]
    if wrong and not all(shells):
        page.click(f"#pachisi-tray .pshell[data-i='{shells.index(False)}']")
        page.wait_for_timeout(100)
        after = pa_state(page)
        if problems is not None and (after["counted"] or "dicht" not in after["msg"]):
            problems.append(f"pachisi: a closed shell counted or said nothing: {after['counted']}, {after['msg']!r}")
    for i, open_ in enumerate(shells):
        if open_:
            page.click(f"#pachisi-tray .pshell[data-i='{i}']")


def pa_pick(st):
    """A sensible child: a capture, else home, else (Ludo) a new pawn out, else the pawn furthest along."""
    moves = st["moves"]
    if st["mode"] == "ludo":
        return max(moves, key=lambda m: (bool(m["captures"]), m["to"] > 40 >= m["from"], m["from"] == 0, m["to"]))
    return max(moves, key=lambda m: (bool(m["captures"]), m["to"] >= PA_HOME, m["to"]))


def pa_play_move(page, m):
    """Tap the pawn (unless it is picked already), then the glowing square; wait for the next turn."""
    before = (None, pa_state(page)["history"])
    if pa_state(page)["sel"] != m["from"]:
        pa_hit(page, "pawn", m["from"])
        page.wait_for_timeout(60)
    pa_hit(page, "target")
    page.wait_for_function(f"(() => {{ const s = window.__bubbels.pachisi.state(); return (s.history !== {before[1]} && s.phase !== 'moving') || s.over; }})()", timeout=8000)


def pa_fits(page, w, h, label, problems):
    """The cloth, the chips, the shells, the line and the HUD buttons on screen; every target 44 px or more; no sideways scroll."""
    for sel in ("#pachisi-board", "#pachisi-turn", "#pachisi-tray", "#pachisi-status", "#pachisi-back", "#pachisi-undo"):
        r = page.locator(sel).bounding_box()
        if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
            problems.append(f"{label}: {sel} off screen ({r})")
    sizes = page.evaluate("[...document.querySelectorAll('#pachisi-back, #pachisi-undo, #pachisi-tray .pshell, #pachisi-tray .pdie, #pachisi-board .pp-hit')].map((e) => { const r = e.getBoundingClientRect(); return [e.id || e.className, Math.min(r.width, r.height)]; })")
    for name, size in sizes:
        if size < 44:
            problems.append(f"{label}: {name} only {size:.0f} px")
    if page.evaluate("document.documentElement.scrollWidth") > w:
        problems.append(f"{label}: sideways scroll")
    return len(sizes)


def pachisi_flow(browser, base, problems):
    """Pachisi, the second mode of the Ludo tile, on the web build: picked in the menu by a tap; a
    3rd player and medium offer only OK; two children: the shells thrown by a tap, counted by taps (a closed shell does not
    count), a pawn tapped and its square glowing, a capture that sends the other pawn walking home,
    taken back and played again; against easy with 2 pawns, a whole game by real taps (count
    yourself) to the child's win, with a take-back, back + keep playing and the Android back
    button, the win counted."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion="reduce")
    page = ctx.new_page()
    errors, audio = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: "/voice/" in r.url and audio.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-pachisi")
    page.wait_for_timeout(250)
    page.click(".pachisi-opt.mode-pachisi")  # the second mode
    page.wait_for_timeout(150)
    if page.get_attribute(".pachisi-opt.mode-pachisi", "aria-pressed") != "true" or "India" not in page.inner_text(".pachisi-opt.mode-pachisi"):
        problems.append("pachisi: the Pachisi mode was not picked in the menu")
    for sel in (".pachisi-slot.slot-2", ".pachisi-slot.slot-3", ".pachisi-level[data-level='2']"):
        choose(page, sel)
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"pachisi: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "pachisi-1-menu.png"), full_page=True)

    # two children: a capture by taps, taken back, made again
    choose(page, ".pachisi-slot.slot-1")  # the computer -> a child
    page.wait_for_timeout(100)
    if page.locator(".pachisi-level").count():
        problems.append("pachisi: the computer's levels show without a computer playing")
    page.evaluate("window.__bubbels.pachisi.fast(true)")
    page.click("#pachisi-play")
    page.wait_for_timeout(300)
    pa_fits(page, 390, 844, "pachisi 390x844 duo", problems)
    if "Zon mag gooien" not in page.inner_text("#pachisi-status"):
        problems.append(f"pachisi: the first line says {page.inner_text('#pachisi-status')!r}")
    cell = PA_PATHS[0][47]
    q = PA_PATHS[2].index(cell)
    page.evaluate(f"window.__bubbels.pachisi.setGame([[44, 0, 0, 0], [{q}, 0, 0, 0]], 0)")
    page.evaluate("window.__bubbels.pachisi.shells([[true, false, true, false, true, false], [true, false, true, false, true, false]])")
    page.click("#pachisi-tray")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'count'", timeout=4000)
    page.screenshot(path=str(SHOTS / "pachisi-2-thrown.png"))
    pa_count(page, problems, wrong=True)
    pa_wait(page)
    st = pa_state(page)
    if st["phase"] != "move" or st["roll"]["steps"] != 3 or page.inner_text("#pachisi-result").strip() != "3":
        problems.append(f"pachisi: after counting three open shells: {st['phase']}, {st['roll']}, result {page.inner_text('#pachisi-result')!r}")
    if st["sel"] is not None:
        problems.append("pachisi: a pawn was picked while two could move")
    pa_hit(page, "pawn", 44)
    page.wait_for_timeout(100)
    st = pa_state(page)
    if st["sel"] != 44 or page.locator(".pp-target").count() != 1 or page.locator(".pp-dot").count() != 2:
        problems.append(f"pachisi: the picked pawn shows {page.locator('.pp-target').count()} targets and {page.locator('.pp-dot').count()} dots")
    page.screenshot(path=str(SHOTS / "pachisi-3-target.png"))
    pa_hit(page, "target")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'roll'", timeout=6000)
    st = pa_state(page)
    if st["pawns"] != [[47, 0, 0, 0], [0, 0, 0, 0]] or st["turn"] != 1:
        problems.append(f"pachisi: the capture left {st['pawns']}, turn {st['turn']}")
    page.screenshot(path=str(SHOTS / "pachisi-4-captured.png"))
    if not st["canUndo"]:
        problems.append("pachisi: no take-back after a move together")
    page.click("#pachisi-undo")
    page.wait_for_timeout(150)
    st = pa_state(page)
    if st["pawns"] != [[44, 0, 0, 0], [q, 0, 0, 0]] or st["phase"] != "move" or st["roll"]["steps"] != 3:
        problems.append(f"pachisi: the take-back left {st['pawns']}, {st['phase']}, {st['roll']}")
    pa_play_move(page, {"from": 44})
    st = pa_state(page)
    if st["pawns"][1][0] != 0:
        problems.append(f"pachisi: the capture after the take-back left {st['pawns']}")
    # a pawn walks onto its own pawn: the glowing target wins over the pawn standing there
    page.evaluate("window.__bubbels.pachisi.setGame([[10, 13, 0, 0], [0, 0, 0, 0]], 0)")
    page.evaluate("window.__bubbels.pachisi.shells([[true, true, true, false, false, false]])")
    page.click("#pachisi-tray")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'count'", timeout=4000)
    pa_count(page)
    pa_wait(page)
    pa_hit(page, "pawn", 10)
    page.wait_for_timeout(80)
    if pa_state(page)["sel"] != 10:
        problems.append(f"pachisi: a tap on the pawn on 10 picked {pa_state(page)['sel']}")
    pa_hit(page, "target")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'roll'", timeout=6000)
    if pa_state(page)["pawns"][0][:2] != [13, 13]:
        problems.append(f"pachisi: the pawn on 10 did not walk onto its own pawn on 13: {pa_state(page)['pawns'][0]}")
    # two pawns on one square (8 on the way out, 76 on the way home): a tap on each picks that one
    page.evaluate("window.__bubbels.pachisi.setGame([[8, 76, 0, 0], [0, 0, 0, 0]], 0)")
    page.evaluate("window.__bubbels.pachisi.shells([[true, true, false, false, false, false]])")
    page.click("#pachisi-tray")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'count'", timeout=4000)
    pa_count(page)
    pa_wait(page)
    for pawn, frm in ((1, 76), (0, 8), (1, 76)):
        pa_hit(page, "pawn", pawn=pawn)
        page.wait_for_timeout(80)
        if pa_state(page)["sel"] != frm:
            problems.append(f"pachisi: a tap on the drawn pawn {pawn} (on {frm}) picked {pa_state(page)['sel']}")
    page.screenshot(path=str(SHOTS / "pachisi-4b-shared-square.png"))
    pa_hit(page, "target")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'roll'", timeout=6000)
    if pa_state(page)["pawns"][0][:2] != [8, 78]:
        problems.append(f"pachisi: the pawn on 76 did not walk on: {pa_state(page)['pawns'][0]}")
    if page.evaluate("(window.__bubbels.save().games.pachisi || {}).stars || {}"):
        problems.append("pachisi: a game together was counted")
    page.click("#pachisi-back")
    page.wait_for_timeout(200)

    # against easy with 2 pawns: whole games by real taps until the child wins
    choose(page, ".pachisi-slot.slot-1")  # a child -> the computer
    page.click(".pachisi-opt.pawns-2")
    page.click(".pachisi-opt.count-on")
    won = False
    for attempt, seed in enumerate((11, 12, 13, 14)):
        page.evaluate(f"window.__bubbels.pachisi.seed({seed})")
        page.click("#pachisi-play")
        page.wait_for_timeout(300)
        took_back = kept = False
        for turn in range(600):
            pa_wait(page)
            st = pa_state(page)
            if st["over"]:
                break
            if st["phase"] == "roll":
                page.click("#pachisi-tray")
                page.wait_for_function("['count', 'move', 'shown', 'roll', 'moving'].includes(window.__bubbels.pachisi.state().phase) && window.__bubbels.pachisi.state().phase !== 'rolling'", timeout=4000)
                continue
            if st["phase"] == "count":
                pa_count(page, problems, wrong=(turn == 0 and attempt == 0))
                continue
            m = pa_pick(st)
            if attempt == 0 and not took_back and st["history"] >= 3:
                pa_play_move(page, m)
                pa_wait(page)
                after = pa_state(page)
                if not after["over"] and after["canUndo"]:
                    page.click("#pachisi-undo")
                    page.wait_for_timeout(150)
                    back = pa_state(page)
                    if back["pawns"] != st["pawns"] or back["roll"] != st["roll"] or back["phase"] != "move":
                        problems.append(f"pachisi: the take-back against easy left {back['pawns']} (was {st['pawns']})")
                took_back = True
                continue
            if attempt == 0 and not kept and st["history"] >= 6:
                page.evaluate("window.__bubbels.back()")  # the Android back button
                page.wait_for_timeout(200)
                if not page.is_visible("#pachisi-continue"):
                    problems.append("pachisi: the back button did not lead to the menu with 'keep playing'")
                page.click("#pachisi-continue")
                page.wait_for_timeout(200)
                kept = True
                continue
            if attempt == 0 and st["history"] == 12:
                page.screenshot(path=str(SHOTS / "pachisi-5-vs-easy.png"))
            pa_play_move(page, m)
        st = pa_state(page)
        if not st["over"]:
            problems.append(f"pachisi: the game against easy did not end ({st['throws']} throws)")
            break
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
        if st["winner"] == 0:
            won = True
            page.screenshot(path=str(SHOTS / "pachisi-6-win.png"))
            if page.inner_text("#ov-title").strip() != "Jij wint!":
                problems.append(f"pachisi: the win card says {page.inner_text('#ov-title')!r}")
            stars = page.evaluate("(window.__bubbels.save().games.pachisi || {}).stars || {}")
            if stars.get("cpu-1") != 1 or stars.get("ludo-cpu-1"):
                problems.append(f"pachisi: the win was not counted (as Pachisi's): {stars}")
            page.click("#ov-buttons button >> text=Menu")
            break
        print(f"[pachisi] easy game {attempt + 1} (seed {seed}): the computer won after {st['throws']} throws")
        page.click("#ov-buttons button >> text=Menu")
        page.wait_for_timeout(200)
    if not won:
        problems.append("pachisi: four games by a sensible child never beat easy")
    page.wait_for_timeout(200)
    if "1 keer gewonnen" not in page.inner_text(".pachisi-level[data-level='1']"):
        problems.append("pachisi: the menu does not show the win on Easy")
    if audio:
        problems.append(f"pachisi: a voice clip was loaded: {audio[:1]}")
    if errors:
        problems.append(f"pachisi: page errors {errors[:3]}")
    ctx.close()


def pachisi_back_mid_walk(browser, base, problems, mode="pachisi"):
    """With animations on (Pachisi; Ludo in ludo_back_mid_walk): back while the winning pawn is still
    walking home ends the game with its card (still a win), and two computers play a whole short
    game to the end without errors."""
    ludo = mode == "ludo"
    pre = "ludo" if ludo else "pachisi"
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-pachisi")
    page.wait_for_timeout(200)
    page.evaluate(f"window.__bubbels.pachisi.choose({{ mode: '{mode}', players: ['kid', 'kid'], pawns: 2, count: false }})")
    page.click("#pachisi-play")
    page.wait_for_timeout(300)
    if ludo:
        page.evaluate("window.__bubbels.pachisi.setGame([[44, 38], [10, 0]], 0)")
        page.evaluate("window.__bubbels.pachisi.dice([5])")
    else:
        page.evaluate("window.__bubbels.pachisi.setGame([[84, 80], [10, 0]], 0)")
        page.evaluate("window.__bubbels.pachisi.shells([[true, true, true, true, true, false]])")
    page.click("#pachisi-tray")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'move'", timeout=8000)
    pa_hit(page, "target")  # one pawn can move: it is picked already
    page.wait_for_timeout(250)
    page.evaluate("window.__bubbels.back()")  # the Android back button, halfway the walk
    page.wait_for_timeout(300)
    st = pa_state(page)
    if not st["over"] or st["winner"] != 0:
        problems.append(f"{pre} back mid-walk: the winning move did not count ({st['over']}, {st['pawns']})")
    if not page.is_visible("#overlay") or page.inner_text("#ov-title").strip() != "Zon wint!":
        problems.append(f"{pre} back mid-walk: no win card")
    page.screenshot(path=str(SHOTS / f"{pre}-7-back-mid-walk.png"))
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(200)
    if page.is_visible("#pachisi-continue"):
        problems.append(f"{pre} back mid-walk: 'keep playing' behind a finished game")
    # two computers, 2 pawns, animations on (a little faster): a whole game
    page.evaluate(f"window.__bubbels.pachisi.choose({{ mode: '{mode}', players: ['cpu', 'cpu'], pawns: 2, count: true }}); window.__bubbels.pachisi.fast(true); window.__bubbels.pachisi.seed(3)")
    page.click("#pachisi-play")
    page.wait_for_function("window.__bubbels.pachisi.state().over", timeout=240000)
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    if errors:
        problems.append(f"{pre} back mid-walk: page errors {errors[:2]}")
    ctx.close()


def pachisi_layouts(browser, base, problems, mode="pachisi"):
    """Ludo (mode "ludo", ludo_layouts) and Pachisi at 320x568, 568x320, 390x844 in English, 844x390
    and desktop, and four players with medium in the full version: the board, the chips, the die or
    the shells and the line on screen, every tap area 44 px or more, a pawn picked by a real tap and
    its square glowing."""
    ludo = mode == "ludo"
    pre = "ludo" if ludo else "pachisi"
    sizes = ((320, 568, False), (568, 320, False), (390, 844, False), (844, 390, False), (1280, 800, False), (390, 844, True))
    if not ludo:
        # Pachisi's board and geometry are unchanged since PR #73: its smallest sizes and the full version keep it honest
        sizes = ((320, 568, False), (568, 320, False), (390, 844, True))
    for w, h, owned in sizes:
        mobile = w < 1000
        english = (w, h) == (390, 844) and not owned
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile, reduced_motion="reduce")
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{pre} {w}x{h}{' full' if owned else ''}{' en' if english else ''}"
        if english and (page.inner_text("#tile-pachisi .tile-name").strip(), page.inner_text("#tile-pachisi .tile-sub").strip()) != ("Ludo", "with one die"):
            problems.append(f"{label}: English tile says {page.inner_text('#tile-pachisi').strip()!r}")
        page.click("#tile-pachisi")
        page.wait_for_timeout(200)
        players = "['kid', 'cpu', 'cpu', 'kid']" if owned else "['kid', 'cpu']"
        page.evaluate(f"window.__bubbels.pachisi.choose({{ mode: '{mode}', players: {players}, level: {2 if owned else 1}, pawns: 4, count: true }}); window.__bubbels.pachisi.fast(true)")
        page.wait_for_timeout(100)
        page.screenshot(path=str(SHOTS / f"{pre}-menu-{w}x{h}{'-full' if owned else ''}.png"), full_page=True)
        page.click("#pachisi-play")
        page.wait_for_timeout(300)
        if ludo:
            pawns = "[[0, 5, 30, 44], [0, 12, 38, 0], [3, 0, 0, 0], [0, 0, 20, 0]]" if owned else "[[0, 5, 30, 44], [0, 12, 40, 0]]"
        else:
            pawns = "[[0, 5, 30, 84], [0, 12, 40, 0], [3, 3, 0, 0], [0, 0, 60, 70]]" if owned else "[[0, 5, 30, 84], [0, 12, 40, 0]]"
        page.evaluate(f"window.__bubbels.pachisi.setGame({pawns}, 0)")
        if ludo:
            page.evaluate("window.__bubbels.pachisi.dice([3])")
        else:
            page.evaluate("window.__bubbels.pachisi.shells([[true, true, false, true, false, false]])")
        page.click("#pachisi-tray")
        page.wait_for_function("window.__bubbels.pachisi.state().phase === 'count'", timeout=4000)
        pa_count(page)
        pa_wait(page)
        pa_hit(page, "pawn", 5)
        page.wait_for_timeout(150)
        n = pa_fits(page, w, h, label, problems)
        st = pa_state(page)
        if st["mode"] != mode or st["sel"] != 5 or not any(x["kind"] == "target" for x in st["hits"]):
            problems.append(f"{label}: the tapped pawn was not picked ({st['mode']}, {st['sel']})")
        print(f"[{label}] square {page.evaluate('window.__bubbels.pachisi.cell()')} px, {n} targets checked")
        page.screenshot(path=str(SHOTS / f"{pre}-{w}x{h}{'-full' if owned else ''}.png"))
        if errors:
            problems.append(f"{label}: page errors {errors[:2]}")
        ctx.close()


# ---------- Ludo (the tile; the game's id is still pachisi) ----------

def lu_other(pos):
    """The position of seat 2 (player 1 in a 2-player game) on the square seat 0 reaches at `pos`."""
    return (pos - 1 - 20) % 40 + 1


def lu_throw(page, value, count=True):
    """A real tap on the die with `value` coming, then (count yourself) a tap per pip."""
    page.evaluate(f"window.__bubbels.pachisi.dice([{value}])")
    page.click("#pachisi-tray")
    if count:
        page.wait_for_function("window.__bubbels.pachisi.state().phase === 'count'", timeout=4000)
        pa_count(page)


def ludo_flow(browser, base, problems):
    """Ludo on the web build: the tile with its subtitle in Bordspellen, Ludo picked by default, a
    3rd player and medium offer only OK; two children: three tries for a 6 (two misses keep the
    turn), a 6 counted by tapping the die's pips brings a pawn out by real taps and throws again,
    a pawn tapped and its square glowing with dots on the way, a capture by real taps (the other
    pawn walks back to its yard), taken back and made again, a kind word when a pawn would land on
    its own, not counted; against easy with 2 pawns whole seeded games by real taps with "count
    yourself" to the child's win, with a take-back, back + keep playing and the Android back button,
    the win counted as Ludo's."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion="reduce")
    page = ctx.new_page()
    errors, audio = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: "/voice/" in r.url and audio.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    name = page.inner_text("#tile-pachisi .tile-name").strip()
    sub = page.inner_text("#tile-pachisi .tile-sub").strip()
    if name != "Ludo" or sub != "met één dobbelsteen":
        problems.append(f"ludo: tile says {name!r} / {sub!r}")
    if not page.evaluate("document.querySelector('#tile-pachisi').closest('.tile-group')?.contains(document.querySelector('#tile-ganzen'))"):
        problems.append("ludo: the tile is not in the section with Ganzenbord")
    page.locator("#tile-pachisi").evaluate("e => e.closest('.tile-group').scrollIntoView()")
    page.screenshot(path=str(SHOTS / "ludo-0-tile.png"))
    page.click("#tile-pachisi")
    page.wait_for_timeout(250)
    if page.get_attribute(".pachisi-opt.mode-ludo", "aria-pressed") != "true":
        problems.append("ludo: Ludo is not the mode picked by default")
    for sel in (".pachisi-slot.slot-2", ".pachisi-slot.slot-3", ".pachisi-level[data-level='2']"):
        choose(page, sel)
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"ludo: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "ludo-1-menu.png"), full_page=True)

    # two children
    choose(page, ".pachisi-slot.slot-1")  # the computer -> a child
    page.wait_for_timeout(100)
    page.evaluate("window.__bubbels.pachisi.fast(true)")
    page.click("#pachisi-play")
    page.wait_for_timeout(300)
    pa_fits(page, 390, 844, "ludo 390x844 duo", problems)
    if "Zon mag gooien" not in page.inner_text("#pachisi-status") or pa_state(page)["mode"] != "ludo":
        problems.append(f"ludo: the first line says {page.inner_text('#pachisi-status')!r}")
    # everything in the yard: a 2 and a 4 cannot be used, the same child throws again (three tries)
    for value, left in ((2, 2), (4, 1)):
        lu_throw(page, value)
        pa_wait(page)
        st = pa_state(page)
        if st["turn"] != 0 or st["phase"] != "roll" or st["pawns"][0] != [0, 0, 0, 0]:
            problems.append(f"ludo: try with a {value}: turn {st['turn']}, {st['phase']}")
    # the third try: a 6, counted by tapping its six pips; the pawn comes out by real taps
    lu_throw(page, 6, count=False)
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'count'", timeout=4000)
    page.screenshot(path=str(SHOTS / "ludo-2-die.png"))
    if page.locator("#pachisi-tray .pdie-pip.can").count() != 6:
        problems.append(f"ludo: the die shows {page.locator('#pachisi-tray .pdie-pip').count()} pips to count")
    pa_count(page)
    pa_wait(page)
    st = pa_state(page)
    if st["phase"] != "move" or st["roll"]["value"] != 6 or page.inner_text("#pachisi-result").strip() != "6" or st["sel"] != 0:
        problems.append(f"ludo: after counting six pips: {st['phase']}, {st['roll']}, picked {st['sel']}")
    pa_hit(page, "pawn", 0)  # tapping a yard pawn keeps it picked
    pa_hit(page, "target")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'roll'", timeout=6000)
    st = pa_state(page)
    if sorted(st["pawns"][0]) != [0, 0, 0, 1] or st["turn"] != 0:
        problems.append(f"ludo: the 6 did not bring a pawn out with another throw: {st['pawns']}, turn {st['turn']}")
    lu_throw(page, 4)
    pa_wait(page)
    pa_hit(page, "target")  # one pawn can move: picked already
    page.wait_for_function("window.__bubbels.pachisi.state().turn === 1 && window.__bubbels.pachisi.state().phase === 'roll'", timeout=6000)
    if sorted(pa_state(page)["pawns"][0]) != [0, 0, 0, 5]:
        problems.append(f"ludo: the pawn did not walk 4: {pa_state(page)['pawns'][0]}")

    # a capture by real taps: two pawns can move, the child picks the one on 20
    q = lu_other(23)
    page.evaluate(f"window.__bubbels.pachisi.setGame([[20, 10, 0, 0], [{q}, 0, 0, 0]], 0)")
    lu_throw(page, 3)
    pa_wait(page)
    st = pa_state(page)
    if st["phase"] != "move" or st["sel"] is not None:
        problems.append(f"ludo: two pawns could move but {st['sel']} was picked")
    pa_hit(page, "pawn", 20)
    page.wait_for_timeout(100)
    st = pa_state(page)
    if st["sel"] != 20 or page.locator(".pp-target").count() != 1 or page.locator(".pp-dot").count() != 2:
        problems.append(f"ludo: the picked pawn shows {page.locator('.pp-target').count()} targets and {page.locator('.pp-dot').count()} dots")
    page.screenshot(path=str(SHOTS / "ludo-3-target.png"))
    pa_hit(page, "target")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'roll'", timeout=6000)
    st = pa_state(page)
    if st["pawns"] != [[23, 10, 0, 0], [0, 0, 0, 0]] or st["turn"] != 1:
        problems.append(f"ludo: the capture left {st['pawns']}, turn {st['turn']}")
    page.screenshot(path=str(SHOTS / "ludo-4-captured.png"))
    if not st["canUndo"]:
        problems.append("ludo: no take-back after a move together")
    page.click("#pachisi-undo")
    page.wait_for_timeout(150)
    st = pa_state(page)
    if st["pawns"] != [[20, 10, 0, 0], [q, 0, 0, 0]] or st["phase"] != "move" or st["roll"]["value"] != 3:
        problems.append(f"ludo: the take-back left {st['pawns']}, {st['phase']}, {st['roll']}")
    pa_play_move(page, {"from": 20})
    if pa_state(page)["pawns"][1][0] != 0:
        problems.append(f"ludo: the capture after the take-back left {pa_state(page)['pawns']}")
    # a pawn that would land on its own pawn does not glow; a tap on it says why
    page.evaluate("window.__bubbels.pachisi.setGame([[10, 12, 0, 0], [0, 0, 0, 0]], 0)")
    lu_throw(page, 2)
    pa_wait(page)
    st = pa_state(page)
    if [m["from"] for m in st["moves"]] != [12]:
        problems.append(f"ludo: with a 2 the pawn on 10 may move onto its own pawn: {st['moves']}")
    box = page.locator("#pachisi-board .ppawn[data-player='0'][data-pawn='0']").bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.62)
    page.wait_for_timeout(100)
    if "al een pion van jou" not in pa_state(page)["msg"]:
        problems.append(f"ludo: a tap on the blocked pawn says {pa_state(page)['msg']!r}")
    pa_hit(page, "target")
    page.wait_for_function("window.__bubbels.pachisi.state().phase === 'roll'", timeout=6000)
    if pa_state(page)["pawns"][0][:2] != [10, 14]:
        problems.append(f"ludo: the pawn on 12 did not walk: {pa_state(page)['pawns'][0]}")
    if page.evaluate("(window.__bubbels.save().games.pachisi || {}).stars || {}"):
        problems.append("ludo: a game together was counted")
    page.click("#pachisi-back")
    page.wait_for_timeout(200)

    # against easy with 2 pawns: whole games by real taps until the child wins
    choose(page, ".pachisi-slot.slot-1")  # a child -> the computer
    page.click(".pachisi-opt.pawns-2")
    page.click(".pachisi-opt.count-on")
    won = False
    for attempt, seed in enumerate((21, 22, 23, 24, 25)):
        page.evaluate(f"window.__bubbels.pachisi.seed({seed})")
        page.click("#pachisi-play")
        page.wait_for_timeout(300)
        took_back = kept = False
        for turn in range(900):
            pa_wait(page)
            st = pa_state(page)
            if st["over"]:
                break
            if st["phase"] == "roll":
                page.click("#pachisi-tray")
                page.wait_for_function("['count', 'move', 'shown', 'roll', 'moving'].includes(window.__bubbels.pachisi.state().phase) && window.__bubbels.pachisi.state().phase !== 'rolling'", timeout=4000)
                continue
            if st["phase"] == "count":
                pa_count(page)
                continue
            m = pa_pick(st)
            if attempt == 0 and not took_back and st["history"] >= 3:
                pa_play_move(page, m)
                pa_wait(page)
                after = pa_state(page)
                if not after["over"] and after["canUndo"]:
                    page.click("#pachisi-undo")
                    page.wait_for_timeout(150)
                    back = pa_state(page)
                    if back["pawns"] != st["pawns"] or back["roll"] != st["roll"] or back["phase"] != "move":
                        problems.append(f"ludo: the take-back against easy left {back['pawns']} (was {st['pawns']})")
                took_back = True
                continue
            if attempt == 0 and not kept and st["history"] >= 6:
                page.evaluate("window.__bubbels.back()")  # the Android back button
                page.wait_for_timeout(200)
                if not page.is_visible("#pachisi-continue"):
                    problems.append("ludo: the back button did not lead to the menu with 'keep playing'")
                page.click("#pachisi-continue")
                page.wait_for_timeout(200)
                kept = True
                continue
            if attempt == 0 and st["history"] == 10:
                page.screenshot(path=str(SHOTS / "ludo-5-vs-easy.png"))
            pa_play_move(page, m)
        st = pa_state(page)
        if not st["over"]:
            problems.append(f"ludo: the game against easy did not end ({st['throws']} throws)")
            break
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
        if st["winner"] == 0:
            won = True
            page.screenshot(path=str(SHOTS / "ludo-6-win.png"))
            if page.inner_text("#ov-title").strip() != "Jij wint!":
                problems.append(f"ludo: the win card says {page.inner_text('#ov-title')!r}")
            stars = page.evaluate("(window.__bubbels.save().games.pachisi || {}).stars || {}")
            if stars.get("ludo-cpu-1") != 1 or stars.get("cpu-1"):
                problems.append(f"ludo: the win was not counted as Ludo's: {stars}")
            page.click("#ov-buttons button >> text=Menu")
            break
        print(f"[ludo] easy game {attempt + 1} (seed {seed}): the computer won after {st['throws']} throws")
        page.click("#ov-buttons button >> text=Menu")
        page.wait_for_timeout(200)
    if not won:
        problems.append("ludo: five games by a sensible child never beat easy")
    page.wait_for_timeout(200)
    if "1 keer gewonnen" not in page.inner_text(".pachisi-level[data-level='1']"):
        problems.append("ludo: the menu does not show the win on Easy")
    if audio:
        problems.append(f"ludo: a voice clip was loaded: {audio[:1]}")
    if errors:
        problems.append(f"ludo: page errors {errors[:3]}")
    ctx.close()


def ludo_back_mid_walk(browser, base, problems):
    pachisi_back_mid_walk(browser, base, problems, mode="ludo")


def ludo_layouts(browser, base, problems):
    pachisi_layouts(browser, base, problems, mode="ludo")


def where(page):
    """[the screen being shown, is a card open]"""
    return page.evaluate("[document.querySelector('.screen.active').id.replace('screen-', ''), !document.querySelector('#overlay').hidden]")


def card_buttons(page):
    return page.locator("#ov-buttons button").all_inner_texts() if where(page)[1] else []


def landed(page, label, want, problems):
    """After the offer: on screen `want`, with no card left open."""
    try:
        page.wait_for_selector("#overlay", state="hidden", timeout=4000)
    except Exception:
        pass
    got = where(page)
    if got != [want, False]:
        problems.append(f"offers: {label}: landed on {got[0]} (card open: {got[1]}), expected the {want} screen")
        page.screenshot(path=str(SHOTS / f"offers-{re.sub(r'[^a-z0-9]+', '-', label.lower())}.png"))
        return False
    return True


def web_offer_ok(page, label, want, problems):
    """On a win card at the end of a free part: its first button is the offer; on the web that card
    has only OK; after OK the player is on the `want` list with no card."""
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=8000)
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(150)
    labels = card_buttons(page)
    if labels != ["Oké"]:
        problems.append(f"offers: {label}: the offer after the last free one is {labels}, not the web card")
    page.click("#ov-buttons button >> nth=0")
    return landed(page, label, want, problems)


def offer_context(browser, base, app=False, save=None):
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844},
                              device_scale_factor=2, is_mobile=True, has_touch=True)
    if app:
        ctx.add_init_script(STORE_APP)
    if save:
        ctx.add_init_script(seeded(save))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    return ctx, page, errors


# Levels 1-9 won before, so level 10 is the last one of the free part, as for Mark on 15 Nov 2026
BUBBELS_NINE = {"version": 1, "games": {"bubbels": {"stars": {str(i): 2 for i in range(1, 10)}}}, "settings": {"muted": True, "lang": "nl"}}


def bubbels_level10_won(page, label, problems):
    """Play level 10 and end it for real on the game screen (every bubble popped, the normal win
    path with its short wait), then wait for the win card. True when its first button is the offer."""
    page.evaluate("window.__bubbels.play(9)")
    page.wait_for_function("window.__bubbels.state().phase === 'aim'", timeout=4000)
    if where(page)[0] != "game" or page.inner_text("#hud-level") != "Level 10":
        problems.append(f"offers: bubbels {label}: level 10 did not start ({where(page)}, {page.inner_text('#hud-level')!r})")
    page.evaluate("window.__bubbels.clear()")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=6000)
    labels = card_buttons(page)
    if not labels or labels[0] != "Meer levels":
        problems.append(f"offers: bubbels {label}: the level 10 win card offers {labels}")
        return False
    return True


def bubbels_list(page, label, problems, owned=False):
    """The level list after the offer: level 10 won with 3 stars, the save kept, and level 11 locked
    (or, once bought, open and the next one to play); the board's loop has stopped."""
    stars = (page.evaluate("window.__bubbels.save()").get("games", {}).get("bubbels") or {}).get("stars", {})
    if stars.get("10") != 3 or any(stars.get(str(i)) != 2 for i in range(1, 10)):
        problems.append(f"offers: bubbels {label}: save after level 10 is {stars}")
    ten = page.locator("#levels-free .level-cell >> nth=9").get_attribute("aria-label") or ""
    if "10" not in ten or "3 van 3" not in ten:
        problems.append(f"offers: bubbels {label}: level 10 on the list reads {ten!r}")
    full = page.locator("#screen-levels .full-fold .level-cell").count()
    nxt = page.locator("#levels-free .level-cell.next .num").all_inner_texts()
    if owned and (full or nxt != ["11"]):
        problems.append(f"offers: bubbels {label}: after the purchase {full} levels still locked, next {nxt}")
    if not owned and ((page.locator("#screen-levels .full-fold .level-cell >> nth=0").text_content() or "").split()[:1] != ["11"] or nxt):
        problems.append(f"offers: bubbels {label}: level 11 is not the first locked one (next: {nxt})")
    if page.evaluate("window.__bubbels.state().loop"):
        problems.append(f"offers: bubbels {label}: the game loop still runs on the level list")
    if owned:
        # bought on this very screen: the fold is gone and what it emptied is back (the random
        # boards and their heading), and "Willekeurig" scrolls to them
        left = page.evaluate("[document.querySelectorAll('#screen-levels .full-fold').length, document.querySelectorAll('#screen-levels .fold-emptied').length]")
        if left != [0, 0]:
            problems.append(f"offers: bubbels {label}: after the purchase fold/emptied parts {left}")
        if not page.is_visible("#levels-random-head") or page.locator("#levels-random .random-btn:not(.locked):visible").count() != 3:
            problems.append(f"offers: bubbels {label}: after the purchase the random boards or their heading are not shown")
        page.click("#btn-random-jump")
        page.wait_for_timeout(700)
        top = page.evaluate("document.querySelector('#levels-random-head').getBoundingClientRect().top")
        if not (0 <= top < 844):
            problems.append(f"offers: bubbels {label}: Willekeurig did not scroll to the random boards (heading at {top:.0f})")


def offers_bubbels(browser, base, problems):
    """Mark's report (15 Nov 2026): after the offer at the end of level 10 the player was left on the
    finished board, where even the pause button did nothing. Every way the offer can end must land
    on the level list with level 10 done and level 11 locked (or open, once bought)."""
    t0 = time.time()
    # the website: the offer only has OK
    ctx, page, errors = offer_context(browser, base, save=BUBBELS_NINE)
    page.click("#tile-bubbels")
    if bubbels_level10_won(page, "web", problems):
        page.screenshot(path=str(SHOTS / "offers-bubbels-1-win.png"))
        if web_offer_ok(page, "bubbels web OK", "levels", problems):
            page.screenshot(path=str(SHOTS / "offers-bubbels-2-list.png"))
            bubbels_list(page, "web", problems)
    # a finished board whose card is gone some other way: the pause button leads to the list
    page.evaluate("window.__bubbels.play(9)")
    page.wait_for_function("window.__bubbels.state().phase === 'aim'", timeout=4000)
    page.evaluate("window.__bubbels.clear()")
    page.wait_for_selector("#overlay:not([hidden])", timeout=6000)
    page.evaluate("document.querySelector('#overlay').hidden = true")
    page.click("#btn-pause")
    landed(page, "bubbels pause on a finished board", "levels", problems)
    if errors:
        problems.append(f"offers: bubbels web: page errors {errors[:2]}")
    ctx.close()

    # the app: every way out of the offer card (buttons: buy, restore, later)
    ctx, page, errors = offer_context(browser, base, app=True, save=BUBBELS_NINE)
    # Dogudoku seen once before the purchase, with its fold (checked again once bought, below)
    page.click("#tile-dogudoku")
    page.wait_for_timeout(250)
    if not page.locator("#dogu-levels .full-fold").count():
        problems.append("offers: dogudoku app: no Volledige versie fold before the purchase")
    page.evaluate("document.querySelector('#screen-dogudoku-levels [data-go=home]').click()")
    page.wait_for_timeout(150)
    page.click("#tile-bubbels")

    def to_offer(label):
        if not bubbels_level10_won(page, label, problems):
            return False
        page.click("#ov-buttons button >> nth=0")
        page.wait_for_timeout(150)
        labels = card_buttons(page)
        if len(labels) != 3:
            problems.append(f"offers: bubbels app {label}: the offer card shows {labels}")
            return False
        return True

    def gate_pass():
        # by the gate's OK button: an Enter key would also press the button of the card that the
        # quick stand-in store puts up before the key is let go
        page.wait_for_selector(".gate-input")
        m = re.search(TEXT["nl"]["ask"], page.inner_text("#ov-text"))
        page.fill(".gate-input", str(WORDS["nl"].index(m.group(1)) * WORDS["nl"].index(m.group(2))))
        page.click("#ov-buttons button >> nth=0")

    def gate_wrong_until_closed():
        for _ in range(3):
            page.wait_for_selector(".gate-input")
            page.fill(".gate-input", "999")
            page.click("#ov-buttons button >> nth=0")
            page.wait_for_timeout(80)

    steps = [
        ("later", lambda: page.click("#ov-buttons button >> nth=2")),
        ("gate cancelled", lambda: (page.click("#ov-buttons button >> nth=0"), page.wait_for_selector(".gate-input"), page.click("#ov-buttons button >> nth=1"))),
        ("gate failed", lambda: (page.click("#ov-buttons button >> nth=0"), gate_wrong_until_closed())),
        ("purchase cancelled", lambda: (page.evaluate("window.__storeNext = 'cancel'"), page.click("#ov-buttons button >> nth=0"), gate_pass())),
        # the Android app's problem cards offer the code first ("Code invullen", then "Later"): leave by the last button
        ("store error", lambda: (page.evaluate("window.__storeNext = 'error'"), page.click("#ov-buttons button >> nth=0"), gate_pass(),
                                 page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button"), page.click("#ov-buttons button >> nth=-1"))),
        ("purchase pending", lambda: (page.evaluate("window.__storeNext = 'pending'"), page.click("#ov-buttons button >> nth=0"), gate_pass(),
                                      page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button"), page.click("#ov-buttons button >> nth=0"))),
        ("restore finds nothing", lambda: (page.click("#ov-buttons button >> nth=1"), gate_pass(),
                                           page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button"), page.click("#ov-buttons button >> nth=-1"))),
    ]
    for label, act in steps:
        if not to_offer(label):
            continue
        act()
        if landed(page, f"bubbels app {label}", "levels", problems):
            bubbels_list(page, f"app {label}", problems)
    # bought: the "unlocked" card, then the list with level 11 open and next
    if to_offer("bought"):
        page.evaluate("window.__storeNext = 'buy'")
        page.click("#ov-buttons button >> nth=0")
        gate_pass()
        page.wait_for_function("!!window.__bubbels.full()", timeout=4000)
        page.wait_for_timeout(150)
        page.click("#ov-buttons button >> nth=0")
        if landed(page, "bubbels app bought", "levels", problems):
            page.screenshot(path=str(SHOTS / "offers-bubbels-3-bought.png"))
            bubbels_list(page, "app bought", problems, owned=True)
        # Dogudoku after the purchase in the same session: no fold, every size back with its puzzles
        page.evaluate("document.querySelector('#screen-levels [data-go=home]').click()")
        page.wait_for_timeout(150)
        page.click("#tile-dogudoku")
        page.wait_for_timeout(250)
        got = page.evaluate("""[document.querySelectorAll('#dogu-levels .full-fold, #dogu-levels .fold-emptied, #dogu-levels .locked').length,
            [...document.querySelectorAll('#dogu-levels .menu-head')].filter((h) => h.getClientRects().length).length,
            [...document.querySelectorAll('#dogu-levels .level-cell:not(.random-btn)')].filter((b) => b.getClientRects().length).length]""")
        if got[0] or got[1] != 5 or got[2] != 60:
            problems.append(f"offers: dogudoku app bought: [fold/emptied/locked, sizes shown, puzzles shown] = {got}, want [0, 5, 60]")
    if errors:
        problems.append(f"offers: bubbels app: page errors {errors[:2]}")
    ctx.close()
    print(f"[offers] bubbels: {time.time() - t0:.1f}s")


def offers_others(browser, base, problems):
    """The same at the end of the free part of every other game with a win card (the offer over the
    list, so OK lands there with the save kept), and for the games whose locked parts sit in a
    menu: OK leaves the player on that menu."""
    t0 = time.time()
    ctx, page, errors = offer_context(browser, base)

    def reload_home():  # the save stays; a fresh page is the shortest way home from any screen
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
    # Dogudoku and Picturedoku: puzzle 4 is the last free 4×4, solved by taps
    page.click("#tile-dogudoku")
    choose(page, "#dogu-levels .level-cell[data-puzzle='4']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    pz = page.evaluate("window.__bubbels.dogu.puzzle()")
    for r, c in enumerate(pz["solution"]):
        page.click(f"#dogu-board .dcell[data-r='{r}'][data-c='{c}']")
    if web_offer_ok(page, "dogudoku puzzle 4", "dogudoku-levels", problems):
        stars = page.evaluate("window.__bubbels.save().games.dogudoku.stars")
        locked = "locked" in (page.get_attribute("#dogu-levels .level-cell[data-puzzle='5']", "class") or "")
        if stars.get("4") != 3 or not locked:
            problems.append(f"offers: dogudoku: after puzzle 4 the save is {stars}, puzzle 5 locked: {locked}")
    reload_home()

    page.click("#tile-picturedoku")
    choose(page, "#pdoku-levels .level-cell[data-puzzle='4']")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    pz = page.evaluate("window.__bubbels.pdoku.puzzle()")
    for i, ch in enumerate(pz["givens"]):
        if ch == ".":
            page.click(f"#pdoku-board .pcell[data-i='{i}']")
            page.click(f"#pdoku-palette .pick[data-v='{pz['solution'][i]}']")
    if web_offer_ok(page, "picturedoku puzzle 4", "picturedoku-levels", problems):
        stars = page.evaluate("window.__bubbels.save().games.picturedoku.stars")
        locked = "locked" in (page.get_attribute("#pdoku-levels .level-cell[data-puzzle='5']", "class") or "")
        if stars.get("4") != 3 or not locked:
            problems.append(f"offers: picturedoku: after puzzle 4 the save is {stars}, puzzle 5 locked: {locked}")
    reload_home()

    # Slangetje: counting level 4 is the last free one of its kind
    page.click("#tile-slang")
    choose(page, ".slang-grid .level-cell[data-level='4']")
    close_card_if_any(page)
    slang_round(page, "offers", problems)
    if web_offer_ok(page, "slang level 4", "slang-menu", problems):
        stars = page.evaluate("window.__bubbels.save().games.slang.stars")
        if not stars.get("4"):
            problems.append(f"offers: slang: level 4 not saved ({stars})")
    reload_home()

    # Klok kijken: read-t2-3 is the last free "what time is it" round
    page.click("#tile-klok")
    page.evaluate("window.__bubbels.klok.start('read-t2-3')")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    for i in range(10):
        klok_answer(page)
        klok_next(page, i)
    if web_offer_ok(page, "klok read-t2-3", "klok-menu", problems):
        if page.evaluate("window.__bubbels.klok.stars()").get("read-t2-3") != 3:
            problems.append(f"offers: klok: read-t2-3 not saved ({page.evaluate('window.__bubbels.klok.stars()')})")
    reload_home()

    # Letters: tap-t1-3 is the last free round of its kind
    page.click("#tile-letters")
    page.evaluate("window.__bubbels.letters.start('tap-t1-3')")
    page.wait_for_timeout(300)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
    for _ in range(12):
        st = page.evaluate("window.__bubbels.letters.state()")
        if st["done"]:
            break
        page.locator(f"#letters-options .letters-tile[data-letter='{st['q']['letter']}']").click()
        page.wait_for_function(f"window.__bubbels.letters.state().i > {st['i']} || window.__bubbels.letters.state().done", timeout=5000)
    if web_offer_ok(page, "letters tap-t1-3", "letters-menu", problems):
        if page.evaluate("window.__bubbels.letters.stars()").get("tap-t1-3") != 3:
            problems.append(f"offers: letters: tap-t1-3 not saved ({page.evaluate('window.__bubbels.letters.stars()')})")
    reload_home()

    # locked parts in a menu: OK leaves the player where they were
    for tile, sel, screen in (("vier", ".seg-card[data-level='3']", "vier-menu"),
                              ("dammen", "#dammen-menu .option-card.board-big", "dammen-menu"),
                              ("baghchal", ".bagh-level[data-level='2']", "baghchal-menu"),
                              ("schaak", ".schaak-level[data-level='3']", "schaak-menu"),
                              ("ganzen", ".ganzen-boardopt.board-winter", "ganzen-menu"),
                              ("pachisi", ".pachisi-level[data-level='2']", "pachisi-menu"),
                              ("kleuren", "#kleur-list .kleur-card.locked >> nth=0", "kleuren-list"),
                              ("tekenen", "#teken-mirror", "tekenen")):
        page.click(f"#tile-{tile}")
        page.wait_for_timeout(200)
        if tile == "tekenen":
            page.evaluate("window.__bubbels.teken.open()")
            page.wait_for_timeout(200)
        elif not page.locator(sel).first.evaluate("el => !!el.closest('.full-fold')"):
            problems.append(f"offers: {tile}: the locked {sel} is not in the Volledige versie fold")
        choose(page, sel)
        page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button")
        if card_buttons(page) != ["Oké"]:
            problems.append(f"offers: {tile}: the locked {sel} offers {card_buttons(page)}")
        page.click("#ov-buttons button >> nth=0")
        landed(page, f"{tile} locked part", screen, problems)
        reload_home()
    if errors:
        problems.append(f"offers: page errors {errors[:2]}")
    ctx.close()
    print(f"[offers] other games: {time.time() - t0:.1f}s")


def mem_state(page):
    return page.evaluate("window.__bubbels.memory.state()")


def mem_pairs(st):
    """Index pairs of the cards still in play, by picture."""
    where = {}
    for i, f in enumerate(st["faces"]):
        if not st["found"][i]:
            where.setdefault(f, []).append(i)
    return list(where.values())


def mem_wait(page, timeout=8000):
    """Until nothing happens by itself any more: no miss on show, not the computer's turn."""
    page.wait_for_function("(() => { const s = window.__bubbels.memory.state(); return s && !s.busy && (s.over || s.setup.mode !== 'cpu' || s.turn === 0) && s.open.length < 2; })()", timeout=timeout)


def mem_tap(page, i):
    page.click(f".mcard[data-i='{i}']")


def memory_flow(browser, base, problems):
    """Paartjes (Memory) on the web build: the bigger boards and the other pictures offer only OK; a
    game alone on 2×3 with one miss (the cards stay up for a moment, a third tap changes nothing)
    played to a win with 3 stars saved; a game together on 3×4 won by player 1, with back + keep
    playing during a miss, nothing counted, and "More cards" at the end of the free part; a game
    against the computer whose turn is visible and slow, won by the child and counted; the Android
    back button."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-memory .tile-name").strip() != "Paartjes":
        problems.append(f"memory: tile says {page.inner_text('#tile-memory .tile-name')!r}")
    group = page.evaluate("document.querySelector('#tile-memory').closest('.tile-group').querySelector('.group-name').textContent")
    if group != "Puzzels":
        problems.append(f"memory: tile sits under {group!r}")
    page.click("#tile-memory")
    page.wait_for_timeout(250)
    for sel in (".memory-opt.size-4x4", ".memory-opt.size-4x5", ".memory-opt.theme-book", ".memory-opt.theme-shapes"):
        choose(page, sel)
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"memory: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "memory-1-menu.png"), full_page=True)

    # alone, 2×3, real timing: one miss first, then every pair
    choose(page, ".memory-opt.size-2x3")
    choose(page, ".memory-opt.theme-fruit")
    choose(page, ".memory-opt.mode-solo")
    page.click("#memory-play")
    page.wait_for_timeout(400)
    st = mem_state(page)
    pairs = mem_pairs(st)
    a, b = pairs[0][0], pairs[1][0]
    mem_tap(page, a)
    page.wait_for_timeout(500)
    page.screenshot(path=str(SHOTS / "memory-2-first.png"))
    mem_tap(page, b)
    page.wait_for_timeout(300)
    mem_tap(page, pairs[2][0])  # a third card while two are shown: nothing happens
    page.wait_for_timeout(200)
    st = mem_state(page)
    if not (st["up"][a] and st["up"][b]) or st["up"][pairs[2][0]] or st["turns"] != 1:
        problems.append(f"memory: after a miss the cards are {st['up']}, turns {st['turns']}")
    page.screenshot(path=str(SHOTS / "memory-3-miss.png"))
    mem_wait(page)
    st = mem_state(page)
    if any(st["up"]):
        problems.append("memory: the missed cards were not turned back")
    for p in mem_pairs(st):
        mem_tap(page, p[0])
        page.wait_for_timeout(120)
        mem_tap(page, p[1])
        page.wait_for_timeout(250)
        if not mem_state(page)["over"]:
            page.screenshot(path=str(SHOTS / "memory-4-pair.png"))
    page.wait_for_selector("#overlay:not([hidden])", timeout=5000)
    page.screenshot(path=str(SHOTS / "memory-5-solo-win.png"))
    if page.inner_text("#ov-title").strip() != "Alle paartjes!":
        problems.append(f"memory: solo end card says {page.inner_text('#ov-title')!r}")
    if page.evaluate("window.__bubbels.memory.progress()").get("2x3-fruit") != 3:
        problems.append(f"memory: 3 stars not saved: {page.evaluate('window.__bubbels.memory.progress()')}")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Nog een keer", "Menu"]:
        problems.append(f"memory: solo end card on 2×3 offers {labels}")
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(200)

    # together, 3×4: player 1 finds two pairs, misses; back + keep playing during the miss passes the turn
    page.evaluate("window.__bubbels.memory.fast(true)")
    choose(page, ".memory-opt.size-3x4")
    choose(page, ".memory-opt.mode-duo")
    page.click("#memory-play")
    page.wait_for_timeout(300)
    st = mem_state(page)
    if st["turn"] != 0:
        problems.append(f"memory: the first game together starts with player {st['turn'] + 1}")
    pairs = mem_pairs(st)
    for p in pairs[:2]:
        mem_tap(page, p[0])
        mem_tap(page, p[1])
        page.wait_for_timeout(80)
    page.evaluate("window.__bubbels.memory.fast(false)")
    mem_tap(page, pairs[2][0])
    mem_tap(page, pairs[3][0])
    page.wait_for_timeout(100)
    page.click("#memory-back")
    page.wait_for_timeout(200)
    if not page.is_visible("#memory-continue"):
        problems.append("memory: no 'keep playing' halfway a game")
    page.click("#memory-continue")
    page.wait_for_timeout(200)
    st = mem_state(page)
    if any(st["up"][i] and not st["found"][i] for i in range(len(st["up"]))) or st["turn"] != 1:
        problems.append(f"memory: keep playing after a miss: turn {st['turn']}, up {st['up']}")
    page.evaluate("window.__bubbels.memory.fast(true)")
    page.screenshot(path=str(SHOTS / "memory-6-duo.png"))
    # player 2 finds one pair and misses; player 1 finds the rest
    pairs = mem_pairs(st)
    mem_tap(page, pairs[0][0])
    mem_tap(page, pairs[0][1])
    page.wait_for_timeout(80)
    mem_tap(page, pairs[1][0])
    mem_tap(page, pairs[2][0])
    mem_wait(page)
    for p in mem_pairs(mem_state(page)):
        mem_tap(page, p[0])
        mem_tap(page, p[1])
        page.wait_for_timeout(80)
    st = mem_state(page)
    if not st["over"] or st["over"]["winners"] != [0] or st["scores"] != [5, 1]:
        problems.append(f"memory: the game together ended {st['over']} with {st['scores']}")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "memory-7-duo-win.png"))
    if page.inner_text("#ov-title").strip() != "Speler 1 wint!":
        problems.append(f"memory: duo end card says {page.inner_text('#ov-title')!r}")
    if [k for k in page.evaluate("window.__bubbels.memory.progress()") if k.startswith("cpu") or k.startswith("3x4")]:
        problems.append(f"memory: a game together was counted: {page.evaluate('window.__bubbels.memory.progress()')}")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Nog een keer", "Meer kaarten", "Menu"]:
        problems.append(f"memory: the end of the free part offers {labels}")
    page.click("#ov-buttons button >> text=Meer kaarten")
    page.wait_for_timeout(200)
    if page.locator("#ov-buttons button").all_inner_texts() != ["Oké"]:
        problems.append("memory: 'More cards' on the web offers more than OK")
    page.click("#ov-buttons button")
    page.wait_for_timeout(200)
    if not page.is_visible("#screen-memory-menu"):
        problems.append("memory: OK on the offer did not land on the menu")
    if page.locator("#memory-continue").count():
        problems.append("memory: 'keep playing' offered for a game that is over")

    # against the computer, 3×4: four pairs, a miss, the computer's turn (visible, slow), then the rest
    choose(page, ".memory-opt.mode-cpu")
    page.click("#memory-play")
    page.wait_for_timeout(300)
    st = mem_state(page)
    if st["turn"] != 0:
        problems.append("memory: the first game against the computer does not start with the child")
    pairs = mem_pairs(st)
    for p in pairs[:4]:
        mem_tap(page, p[0])
        mem_tap(page, p[1])
        page.wait_for_timeout(80)
    page.evaluate("window.__bubbels.memory.fast(false)")
    mem_tap(page, pairs[4][0])
    mem_tap(page, pairs[5][0])
    t0 = time.time()
    page.wait_for_function("(() => { const s = window.__bubbels.memory.state(); return s.turn === 1 && s.open.length === 1; })()", timeout=8000, polling=20)
    waited = time.time() - t0
    if waited < 1.5:
        problems.append(f"memory: the computer's first card came after only {waited:.1f} s")
    if not page.locator(".memory-chip.thinking").count() or "computer" not in page.inner_text("#memory-status").lower():
        problems.append(f"memory: the computer's turn is not shown: {page.inner_text('#memory-status')!r}")
    page.screenshot(path=str(SHOTS / "memory-8-cpu-turn.png"))
    mem_tap(page, mem_pairs(mem_state(page))[0][0])  # a tap during the computer's turn: nothing
    page.evaluate("window.__bubbels.memory.fast(true)")
    for _ in range(12):
        mem_wait(page, 15000)
        st = mem_state(page)
        if st["over"]:
            break
        p = mem_pairs(st)[0]
        mem_tap(page, p[0])
        mem_tap(page, p[1])
        page.wait_for_timeout(60)
    st = mem_state(page)
    if not st["over"] or st["over"]["winners"] != [0]:
        problems.append(f"memory: the child did not win against the computer: {st['over']} {st['scores']}")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "memory-9-cpu-win.png"))
    if page.inner_text("#ov-title").strip() != "Jij wint!":
        problems.append(f"memory: end card against the computer says {page.inner_text('#ov-title')!r}")
    if page.evaluate("window.__bubbels.memory.progress()").get("cpu-3x4") != 1:
        problems.append(f"memory: the win was not counted: {page.evaluate('window.__bubbels.memory.progress()')}")
    page.click("#ov-buttons button >> text=Nog een keer")
    page.wait_for_timeout(300)
    if mem_state(page)["starter"] != 1:
        problems.append("memory: the computer does not start the second game")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(200)
    if not page.is_visible("#screen-memory-menu"):
        problems.append("memory: the back button did not lead to the menu")
    page.screenshot(path=str(SHOTS / "memory-10-menu-after.png"), full_page=True)
    if errors:
        problems.append(f"memory: page errors {errors[:3]}")
    ctx.close()


def memory_layouts(browser, base, problems):
    """Paartjes at 320x568, sideways 568x320 and 844x390, desktop; the full version with 20 cards on
    small and sideways phones and in English: every card on screen and 44 px or more, the players
    and the back button on screen, no sideways scroll, menu texts inside their buttons."""
    for w, h, owned, size, mode in ((320, 568, False, "3x4", "duo"), (568, 320, False, "3x4", "cpu"), (844, 390, False, "3x4", "solo"), (1280, 800, False, "3x4", "duo"),
                                    (320, 568, True, "4x5", "cpu"), (568, 320, True, "4x5", "duo"), (390, 844, True, "4x5", "solo"), (1280, 800, True, "4x5", "cpu")):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h} {size} {mode}"
        if english and page.inner_text("#tile-memory .tile-name").strip() != "Pairs":
            problems.append(f"memory {label}: English tile says {page.inner_text('#tile-memory .tile-name')!r}")
        page.click("#tile-memory")
        page.wait_for_timeout(200)
        theme = "shapes" if owned and english else "book" if owned else "fruit"
        page.evaluate(f"window.__bubbels.memory.choose({{ size: '{size}', theme: '{theme}', mode: '{mode}' }})")
        page.wait_for_timeout(150)
        page.screenshot(path=str(SHOTS / f"memory-menu-{w}x{h}{'-full' if owned else ''}.png"), full_page=True)
        bad = page.evaluate("""[...document.querySelectorAll('.memory-opt')].filter((b) => {
            const r = b.getBoundingClientRect();
            return [...b.querySelectorAll('.option-title, .option-sub')].some((t) => {
                const range = document.createRange();
                range.selectNodeContents(t);
                return [...range.getClientRects()].some((q) => q.right > r.right - 2);
            }) || r.height < 48;
        }).map((b) => b.className)""")
        if bad:
            problems.append(f"memory {label}: menu options overflow {bad}")
        page.evaluate("window.__bubbels.memory.fast(true)")
        page.click("#memory-play")
        page.wait_for_timeout(500)
        st = mem_state(page)
        # turn two cards so the screenshot shows pictures
        p = mem_pairs(st)
        mem_tap(page, p[0][0])
        page.wait_for_timeout(450)
        for sel in ("#memory-board", "#memory-turn", "#memory-status", "#memory-back"):
            r = page.locator(sel).bounding_box()
            if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"memory {label}: {sel} off screen ({r})")
        boxes = page.evaluate("[...document.querySelectorAll('.mcard')].map((c) => { const r = c.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
        off = [i for i, (l, t_, r, b) in enumerate(boxes) if l < -0.5 or t_ < -0.5 or r > w + 0.5 or b > h + 0.5]
        if off:
            problems.append(f"memory {label}: cards {off} off screen")
        small = min(min(r - l, b - t_) for l, t_, r, b in boxes)
        if small < 44:
            problems.append(f"memory {label}: cards only {small:.0f} px")
        if page.evaluate("document.documentElement.scrollWidth") > w:
            problems.append(f"memory {label}: sideways scroll")
        print(f"[memory {label}] card {small:.0f} px, grid {st['grid']['cols']}x{st['grid']['rows']}")
        page.screenshot(path=str(SHOTS / f"memory-{w}x{h}{'-full' if owned else ''}.png"))
        if errors:
            problems.append(f"memory {label}: page errors {errors[:2]}")
        ctx.close()


def kw_state(page):
    return page.evaluate("window.__bubbels.kwartet.state()")


def kw_wait(page, phases=("ask", "pass", "over"), timeout=30000):
    """Until a child has to do something (ask, or take the phone), or the game is over."""
    page.wait_for_function("(() => { const s = window.__bubbels.kwartet.state(); return s && %s.includes(s.phase) && !s.busy; })()" % json.dumps(list(phases)), timeout=timeout)


def kw_holder(st, card):
    for p, h in enumerate(st["hands"]):
        if card in h:
            return p
    return -1


def kw_ask(page, target, card):
    if page.locator(f".kseat[data-player='{target}']:not([disabled])").count():
        page.click(f".kseat[data-player='{target}']")
    page.click(f"button.kcard.missing[data-card='{card}']")


def kwartet_flow(browser, base, problems):
    """Kwartet on the web build: 6 and 8 sets and a 4th player offer only OK; a game against two
    computers (seeded deal): a question that gets "no", the computers' turns visible and slow, then
    the child asks well and wins, the win counted, "More sets" offers only OK; back + keep playing
    while a question is on screen; two children: the pass-the-phone card hides each child's cards;
    the Android back button."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-kwartet .tile-name").strip() != "Kwartet":
        problems.append(f"kwartet: tile says {page.inner_text('#tile-kwartet .tile-name')!r}")
    group = page.evaluate("document.querySelector('#tile-kwartet').closest('.tile-group').querySelector('.group-name').textContent")
    if group != "Bordspellen":
        problems.append(f"kwartet: tile sits under {group!r}")
    page.click("#tile-kwartet")
    page.wait_for_timeout(250)
    for sel in (".kwartet-opt.sets-6", ".kwartet-opt.sets-8", ".kwartet-slot.slot-3"):
        choose(page, sel)
        page.wait_for_timeout(200)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"kwartet: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "kwartet-1-menu.png"), full_page=True)

    # against two computers, 4 sets, a seeded deal
    page.evaluate("window.__bubbels.kwartet.choose({ sets: 4, players: ['kid', 'cpu', 'cpu'] })")
    page.evaluate(f"window.__bubbels.kwartet.seed({KW_SEED})")
    page.click("#kwartet-play")
    kw_wait(page)
    st = kw_state(page)
    page.screenshot(path=str(SHOTS / "kwartet-2-start.png"))
    if st["phase"] != "ask" or st["viewer"] != 0:
        problems.append(f"kwartet: the game does not start with the child asking: {st['phase']} {st['viewer']}")
    rows = page.locator("#kwartet-hand .krow").count()
    if rows != len({c.rsplit(':', 1)[0] for c in st["hands"][0]}):
        problems.append(f"kwartet: {rows} rows for the child's hand {st['hands'][0]}")
    if page.locator("button.kcard.missing:not([disabled])").count() != len(st["askable"]):
        problems.append("kwartet: not every card the child may ask for is a button")
    # a question that gets "no": a card the chosen player does not have
    miss = next(((p, c) for c in st["askable"] for p in (1, 2) if kw_holder(st, c) not in (p, 0) and st["hands"][p]), None)
    kw_ask(page, miss[0], miss[1])
    page.wait_for_timeout(300)
    bubble = page.inner_text(".kwartet-own .kbubble") if page.locator(".kwartet-own .kbubble").count() else ""
    if "heb jij" not in bubble:
        problems.append(f"kwartet: the child's question bubble says {bubble!r}")
    page.screenshot(path=str(SHOTS / "kwartet-3-question.png"))
    page.wait_for_selector(f".kseat[data-player='{miss[0]}'] .kbubble.no", timeout=4000)
    page.screenshot(path=str(SHOTS / "kwartet-4-no.png"))
    t0 = time.time()
    page.wait_for_function("window.__bubbels.kwartet.state().phase === 'cpu'", timeout=6000, polling=20)
    if not page.locator(".kseat.thinking").count():
        problems.append("kwartet: the computer's turn is not shown")
    page.wait_for_function("window.__bubbels.kwartet.state().phase === 'question'", timeout=6000, polling=20)
    if time.time() - t0 < 0.8:
        problems.append(f"kwartet: the computer asked after only {time.time() - t0:.1f} s")
    page.wait_for_timeout(200)
    if not page.locator(".kseat .kbubble").count():
        problems.append("kwartet: the computer's question has no speech bubble")
    page.screenshot(path=str(SHOTS / "kwartet-5-cpu-asks.png"))

    # back + keep playing while a question is on screen: it is answered at once
    page.click("#kwartet-back")
    page.wait_for_timeout(200)
    if not page.is_visible("#kwartet-continue"):
        problems.append("kwartet: no 'keep playing' halfway a game")
    page.click("#kwartet-continue")
    page.wait_for_timeout(100)
    if kw_state(page)["phase"] == "question":
        problems.append("kwartet: the question was still waiting after keep playing")

    # the child asks well from now on
    page.evaluate("window.__bubbels.kwartet.fast(true)")
    asked = 0
    for _ in range(80):
        kw_wait(page)
        st = kw_state(page)
        if st["phase"] == "over":
            break
        card = st["askable"][0]
        kw_ask(page, kw_holder(st, card), card)
        asked += 1
        if asked == 3:
            page.wait_for_timeout(10)
            page.screenshot(path=str(SHOTS / "kwartet-6-yes.png"))
    st = kw_state(page)
    if not st["over"] or st["over"]["winners"] != [0]:
        problems.append(f"kwartet: the child did not win: {st['over']} {st['quartets']} (try another KW_SEED)")
    page.wait_for_selector("#overlay:not([hidden])", timeout=5000)
    page.screenshot(path=str(SHOTS / "kwartet-7-win.png"))
    if page.inner_text("#ov-title").strip() != "Jij wint!":
        problems.append(f"kwartet: end card says {page.inner_text('#ov-title')!r}")
    if page.evaluate("window.__bubbels.kwartet.wins()").get("won-4") != 1:
        problems.append(f"kwartet: the win was not counted: {page.evaluate('window.__bubbels.kwartet.wins()')}")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Nog een keer", "Meer kwartetten", "Menu"]:
        problems.append(f"kwartet: end card offers {labels}")
    page.click("#ov-buttons button >> text=Meer kwartetten")
    page.wait_for_timeout(200)
    if page.locator("#ov-buttons button").all_inner_texts() != ["Oké"]:
        problems.append("kwartet: 'More sets' on the web offers more than OK")
    page.click("#ov-buttons button")
    page.wait_for_timeout(200)
    if not page.is_visible("#screen-kwartet-menu"):
        problems.append("kwartet: OK on the offer did not land on the menu")

    # two children on one phone: the pass card hides each child's cards
    page.evaluate("window.__bubbels.kwartet.seed(null)")
    page.evaluate("window.__bubbels.kwartet.fast(false)")
    page.evaluate("window.__bubbels.kwartet.choose({ sets: 4, players: ['kid', 'kid'] })")
    page.click("#kwartet-play")
    page.wait_for_selector("#overlay:not([hidden])", timeout=3000)
    if page.inner_text("#ov-title").strip() != "Speler 1 is aan de beurt" or page.locator("#kwartet-hand .krow").count():
        problems.append(f"kwartet: two children: no pass card first, or the cards show: {page.inner_text('#ov-title')!r}")
    page.screenshot(path=str(SHOTS / "kwartet-8-pass.png"))
    page.click("#ov-buttons button >> text=Laat mijn kaarten zien")
    page.wait_for_timeout(200)
    st = kw_state(page)
    if st["viewer"] != 0 or not page.locator("#kwartet-hand .krow").count():
        problems.append("kwartet: two children: player 1's cards do not show")
    # a card player 2 has (the others may lie on the pile): a "yes"
    kw_ask(page, 1, next((c for c in st["askable"] if c in st["hands"][1]), st["askable"][0]))
    page.evaluate("window.__bubbels.kwartet.fast(true)")
    kw_wait(page, ("ask", "pass", "draw", "over"))
    st = kw_state(page)
    if st["viewer"] != 0 or st["turn"] != 0:
        problems.append(f"kwartet: two children: after a yes player 1 should ask again: {st['phase']} {st['turn']}")
    page.click("#kwartet-back")
    page.wait_for_timeout(200)
    page.click("#kwartet-continue")
    page.wait_for_timeout(300)
    if not page.is_visible("#overlay") or page.locator("#kwartet-hand .krow").count():
        problems.append("kwartet: two children: keep playing shows the cards without the pass card")
    page.click("#ov-buttons button >> text=Laat mijn kaarten zien")
    page.wait_for_timeout(150)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(200)
    if not page.is_visible("#screen-kwartet-menu"):
        problems.append("kwartet: the back button did not lead to the menu")

    # two children and a computer: after a "no" the asker's cards are hidden at once, while the
    # answer is still on screen
    page.evaluate("window.__bubbels.kwartet.fast(false)")
    page.evaluate("window.__bubbels.kwartet.choose({ sets: 4, players: ['kid', 'kid', 'cpu'] })")
    page.click("#kwartet-play")
    page.wait_for_selector("#overlay:not([hidden])", timeout=3000)
    page.click("#ov-buttons button >> text=Laat mijn kaarten zien")
    page.wait_for_timeout(200)
    st = kw_state(page)
    miss = next(((p, c) for c in st["askable"] for p in (1, 2) if kw_holder(st, c) not in (p, 0) and st["hands"][p]), None)
    if miss:
        kw_ask(page, miss[0], miss[1])
        page.wait_for_selector(f".kseat[data-player='{miss[0]}'] .kbubble.no", timeout=4000)
        if page.locator("#kwartet-hand .krow").count() or kw_state(page)["viewer"] != -1:
            problems.append("kwartet: two children: the asker's cards stay on screen after a no")
    else:
        problems.append("kwartet: two children and a computer: no card to ask that gets a no")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(200)
    kwartet_pile(page, problems)
    if errors:
        problems.append(f"kwartet: page errors {errors[:3]}")
    ctx.close()


KW_SEED = 3
KW_PILE_SEED = 7


def kwartet_pile(page, problems):
    """Two players play with a pile (Mark, 17 Nov): a child against the computer, 4 sets: 5 cards
    each and 6 on the pile. A "no" makes the pile glow and says "Pak een kaart van de stapel"; a
    tap on it brings its top card into the hand (a card back flies there) and passes the turn; the
    computer draws by itself, slowly and visibly. Then played to the end by the test hook, drawing
    whenever the answer is no, until the pile is empty and every set is down."""
    page.evaluate("window.__bubbels.kwartet.fast(false)")
    page.evaluate("window.__bubbels.kwartet.choose({ sets: 4, players: ['kid', 'cpu'] })")
    rule = page.inner_text(".kwartet-rule")
    if "ieder 5 kaarten" not in rule or "stapel" not in rule:
        problems.append(f"kwartet pile: the menu's rule says {rule!r}")
    page.screenshot(path=str(SHOTS / "kwartet-9-menu-2p.png"), full_page=True)
    page.evaluate(f"window.__bubbels.kwartet.seed({KW_PILE_SEED})")
    page.click("#kwartet-play")
    kw_wait(page, ("ask",))
    st = kw_state(page)
    held = [len(h) + 4 * len(q) for h, q in zip(st["hands"], st["quartets"])]
    if held != [5, 5] or len(st["pile"]) != 6:
        problems.append(f"kwartet pile: dealt {held} with {len(st['pile'])} on the pile")
    if page.inner_text("#kwartet-pile .kp-count").strip() != "6" or page.inner_text("#kwartet-pile .kp-name").strip() != "Stapel":
        problems.append(f"kwartet pile: the pile shows {page.inner_text('#kwartet-pile')!r}")
    if not page.locator("#kwartet-pile[disabled]").count():
        problems.append("kwartet pile: the pile can be tapped before a no")
    page.screenshot(path=str(SHOTS / "kwartet-10-pile.png"))
    # a "no": a card that lies on the pile
    card = next((c for c in st["askable"] if c in st["pile"]), None)
    if not card:
        problems.append(f"kwartet pile: no askable card on the pile (try another KW_PILE_SEED) {st}")
        return
    kw_ask(page, 1, card)
    page.wait_for_function("window.__bubbels.kwartet.state().phase === 'draw'", timeout=6000, polling=20)
    page.wait_for_timeout(300)
    status = page.inner_text("#kwartet-status")
    if "Pak een kaart van de stapel" not in status or not page.locator("#kwartet-pile.active:not([disabled])").count() or not page.locator(".kseat .kbubble.no").count():
        problems.append(f"kwartet pile: after a no: {status!r}, the pile not glowing, or no 'no' bubble")
    page.screenshot(path=str(SHOTS / "kwartet-11-no.png"))
    # the "no" goes after a moment; the pile keeps glowing until it is tapped
    kw_wait(page, ("draw",), timeout=6000)
    st = kw_state(page)
    if page.locator(".kbubble").count() or not page.locator("#kwartet-pile.active").count():
        problems.append("kwartet pile: the no bubble stays over the status, or the pile stops glowing")
    page.screenshot(path=str(SHOTS / "kwartet-11-draw.png"))
    top = st["pile"][0]
    box = page.locator("#kwartet-pile").bounding_box()
    if not box or min(box["width"], box["height"]) < 44:
        problems.append(f"kwartet pile: the pile is {box}")
    page.click("#kwartet-pile")
    page.wait_for_timeout(250)
    if not page.locator(".kfly").count():
        problems.append("kwartet pile: no card flies from the pile")
    page.screenshot(path=str(SHOTS / "kwartet-12-drawn.png"))
    st = kw_state(page)
    if top not in st["hands"][0] and not any(top.rsplit(":", 1)[0] == q for q in st["quartets"][0]):
        problems.append(f"kwartet pile: the top card {top} is not in the child's hand {st['hands'][0]}")
    if len(st["pile"]) != 5 or page.inner_text("#kwartet-pile .kp-count").strip() != "5":
        problems.append(f"kwartet pile: after the draw the pile has {len(st['pile'])}")
    if top != card and st["turn"] != 1:
        problems.append(f"kwartet pile: after drawing another card the turn stays with {st['turn']}")
    if not page.locator(f"#kwartet-hand .kcard.fresh[data-card='{top}']").count() and top in st["hands"][0]:
        problems.append("kwartet pile: the drawn card does not pop into the hand")
    # the computer's turn: it asks, and draws by itself after a no, slowly
    seen_cpu_draw = False
    if st["turn"] == 1:
        for _ in range(6):
            page.wait_for_function("(() => { const s = window.__bubbels.kwartet.state(); return s.turn === 0 || s.phase === 'draw' || s.over; })()", timeout=20000, polling=20)
            st = kw_state(page)
            if st["phase"] == "draw" and st["turn"] == 1:
                t0 = time.time()
                if "Robo pakt een kaart van de stapel" not in page.inner_text("#kwartet-status") or not page.locator(".kseat.thinking").count():
                    problems.append(f"kwartet pile: the computer's draw is not shown: {page.inner_text('#kwartet-status')!r}")
                page.screenshot(path=str(SHOTS / "kwartet-13-cpu-draws.png"))
                page.wait_for_function("window.__bubbels.kwartet.state().phase === 'drew'", timeout=5000, polling=20)
                if time.time() - t0 < 0.5:
                    problems.append(f"kwartet pile: the computer drew after only {time.time() - t0:.1f} s")
                seen_cpu_draw = True
                break
            if st["turn"] == 0 or st["over"]:
                break
    # back + keep playing while the child has to draw: the pile still waits for a tap
    # then the rest of the game by the test hook: ask a card the computer has, else one from the pile
    page.evaluate("window.__bubbels.kwartet.fast(true)")
    draws = 1
    left_while_drawing = False
    for _ in range(120):
        kw_wait(page, ("ask", "draw", "over"))
        st = kw_state(page)
        if st["phase"] == "over":
            break
        if st["phase"] == "draw":
            if not left_while_drawing:
                left_while_drawing = True
                page.click("#kwartet-back")
                page.wait_for_timeout(100)
                page.click("#kwartet-continue")
                page.wait_for_timeout(100)
                if kw_state(page)["phase"] != "draw" or not page.locator("#kwartet-pile.active").count():
                    problems.append("kwartet pile: keep playing lost the draw")
            page.click("#kwartet-pile")
            draws += 1
            continue
        has = [c for c in st["askable"] if c in st["hands"][1]]
        kw_ask(page, 1, has[0] if has and (draws > 2 or not [c for c in st["askable"] if c in st["pile"]]) else next((c for c in st["askable"] if c in st["pile"]), st["askable"][0]))
    st = kw_state(page)
    if not st["over"] or st["pile"]:
        problems.append(f"kwartet pile: the game did not end with an empty pile: {st['over']} {len(st['pile'])}")
    if draws < 2:
        problems.append(f"kwartet pile: the child drew only {draws} times")
    if not seen_cpu_draw:
        problems.append("kwartet pile: the computer never drew from the pile (try another KW_PILE_SEED)")
    page.wait_for_selector("#overlay:not([hidden])", timeout=5000)
    title = page.inner_text("#ov-title").strip()
    if title not in ("Jij wint!", "Robo wint!", "Gelijkspel!"):
        problems.append(f"kwartet pile: end card says {title!r}")
    if sum(len(q) for q in st["quartets"]) != 4:
        problems.append(f"kwartet pile: not every set is down {st['quartets']}")
    page.screenshot(path=str(SHOTS / "kwartet-14-pile-end.png"))
    print(f"[kwartet pile] child drew {draws}x, end: {title} {[len(q) for q in st['quartets']]}")
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(150)


def kwartet_layouts(browser, base, problems):
    """Kwartet at 320x568, sideways 568x320 and 844x390, desktop; the full version with 8 sets and
    four players on small and sideways phones, 6 sets in English: the players, the status, the hand
    and the back button on screen, the cards you may ask for 44 px or more, a speech bubble inside
    the screen, no sideways scroll, menu texts inside their buttons."""
    for w, h, owned, sets, players in ((320, 568, False, 4, "['kid', 'cpu', 'cpu']"), (320, 568, False, 4, "['kid', 'cpu']"), (568, 320, False, 4, "['kid', 'cpu', 'cpu']"), (844, 390, False, 4, "['kid', 'cpu']"), (1280, 800, False, 4, "['kid', 'cpu', 'cpu']"),
                                       (568, 320, True, 8, "['kid', 'cpu']"),
                                       (320, 568, True, 8, "['kid', 'cpu', 'cpu', 'cpu']"), (568, 320, True, 8, "['kid', 'cpu', 'cpu', 'cpu']"), (390, 844, True, 6, "['kid', 'cpu', 'cpu', 'cpu']")):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h} {sets} sets {players.count(',') + 1}p"
        two = players.count(",") == 1
        name = f"kwartet-{w}x{h}{'-full' if owned else ''}{'-2p' if two else ''}"
        if english and page.inner_text("#tile-kwartet .tile-name").strip() != "Quartets":
            problems.append(f"kwartet {label}: English tile says {page.inner_text('#tile-kwartet .tile-name')!r}")
        page.click("#tile-kwartet")
        page.wait_for_timeout(200)
        page.evaluate(f"window.__bubbels.kwartet.choose({{ sets: {sets}, players: {players} }})")
        page.wait_for_timeout(150)
        page.screenshot(path=str(SHOTS / f"kwartet-menu-{w}x{h}{'-full' if owned else ''}{'-2p' if two else ''}.png"), full_page=True)
        bad = page.evaluate("""[...document.querySelectorAll('.kwartet-opt, .kwartet-slot')].filter((b) => {
            const r = b.getBoundingClientRect();
            return [...b.querySelectorAll('.option-title, .option-sub, .slot-name, .slot-kind')].some((t) => {
                const range = document.createRange();
                range.selectNodeContents(t);
                return [...range.getClientRects()].some((q) => q.right > r.right - 2);
            });
        }).map((b) => b.className)""")
        if bad:
            problems.append(f"kwartet {label}: menu texts overflow {bad}")
        page.evaluate("window.__bubbels.kwartet.seed(5)")
        page.click("#kwartet-play")
        kw_wait(page, ("ask",))
        for sel in ("#kwartet-seats", "#kwartet-status", "#kwartet-hand", "#kwartet-back") + (("#kwartet-pile",) if two else ()):
            r = page.locator(sel).bounding_box()
            if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                # the hand may be taller than the screen: it scrolls inside the table
                if not (sel == "#kwartet-hand" and r and r["x"] >= -0.5 and r["x"] + r["width"] <= w + 0.5 and r["y"] < h):
                    problems.append(f"kwartet {label}: {sel} off screen ({r})")
        b = page.locator("button.kcard.missing:not([disabled]) >> nth=0").bounding_box()
        if not b or min(b["width"], b["height"]) < 44 or b["y"] + b["height"] > h + 0.5:
            problems.append(f"kwartet {label}: the first card to ask for is {b}")
        seats = page.evaluate("[...document.querySelectorAll('.kseat, .kpile')].map((s) => { const r = s.getBoundingClientRect(); return [r.left, r.right, r.width, r.height]; })")
        if two != (page.locator("#kwartet-pile").count() == 1):
            problems.append(f"kwartet {label}: a pile with {players}")
        if any(l < -0.5 or r > w + 0.5 or min(sw, sh) < 44 for l, r, sw, sh in seats):
            problems.append(f"kwartet {label}: seats {seats}")
        if page.evaluate("document.documentElement.scrollWidth") > w:
            problems.append(f"kwartet {label}: sideways scroll")
        print(f"[kwartet {label}] card {b['width']:.0f}x{b['height']:.0f} px")
        page.screenshot(path=str(SHOTS / f"{name}.png"))
        # a question to the last player: its answer bubble stays inside the screen
        st = kw_state(page)
        last = max(p for p in range(len(st["kinds"])) if p != 0 and st["hands"][p])
        kw_ask(page, last, st["askable"][-1])
        page.wait_for_selector(f".kseat[data-player='{last}'] .kbubble", timeout=5000)
        page.wait_for_timeout(300)
        for r in page.evaluate("[...document.querySelectorAll('.kbubble')].map((e) => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom]; })"):
            if r[0] < -0.5 or r[1] > w + 0.5 or r[3] > h + 0.5:
                problems.append(f"kwartet {label}: a speech bubble is off screen {r}")
        page.screenshot(path=str(SHOTS / f"{name}-answer.png"))
        if errors:
            problems.append(f"kwartet {label}: page errors {errors[:2]}")
        ctx.close()


def pz_state(page):
    return page.evaluate("window.__bubbels.puzzel.state()")


def pz_drag(page, a, b, steps=8):
    page.mouse.move(a["x"], a["y"])
    page.mouse.down()
    page.mouse.move(b["x"], b["y"], steps=steps)
    page.mouse.up()


def pz_finish(page, problems, label):
    """Lay every loose piece by the test hook but one, and that last one by a real drag."""
    st = pz_state(page)
    loose = [i for i, done in enumerate(st["placed"]) if not done]
    for i in loose[:-1]:
        if not page.evaluate(f"window.__bubbels.puzzel.place({i})"):
            problems.append(f"legpuzzel {label}: the hook could not lay piece {i}")
    page.wait_for_timeout(150)
    k = page.evaluate("window.__bubbels.puzzel.free()")[0]
    st = pz_state(page)
    pz_drag(page, st["at"][k], st["home"][k], steps=6)
    page.wait_for_timeout(200)
    if not pz_state(page)["over"]:
        problems.append(f"legpuzzel {label}: not done after the last real drag: {pz_state(page)['placed']}")


def legpuzzel_flow(browser, base, problems):
    """Legpuzzel on the web build (Mark, 17 Nov 2026: 9 pieces from 3, 16 from 4, 25 from 5): the
    menu shows 9, 16 and 25 pieces free with their age and 30, 48 and 60 "full version", and no 4, 6,
    12 or 20 any more; a save from before with stars on those sizes and the last size on 12 opens on
    9 and keeps those stars; 30, 48 and 60 pieces and the five other pictures offer only OK; the
    9-piece garden laid by real drags (a drop on another piece's place does not snap, a drop near
    its own does), saved and ticked off, the end card; the 16-piece sea with the example picture off
    and back + keep puzzling halfway, the rest by the hook and the last by a real drag; the 25-piece
    fruit bowl the same way, then "More puzzles" at the end of the free part; the Android back
    button."""
    old = {"garden-p4": 1, "sea-p6": 1, "fruit-p12": 1, "garden-p20": 1}
    save = {"version": 1, "games": {"legpuzzel": {"stars": dict(old), "size": "p12", "ghost": True}},
            "settings": {"muted": True, "lang": "nl"}, "purchase": {"owned": False}}
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(seeded(save))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-legpuzzel .tile-name").strip() != "Legpuzzel":
        problems.append(f"legpuzzel: tile says {page.inner_text('#tile-legpuzzel .tile-name')!r}")
    group = page.evaluate("document.querySelector('#tile-legpuzzel').closest('.tile-group').querySelector('.group-name').textContent")
    if group != "Puzzels":
        problems.append(f"legpuzzel: tile sits under {group!r}")
    page.click("#tile-legpuzzel")
    page.wait_for_timeout(250)
    # the sizes are level cells: the number of pieces and the age; 30, 48 and 60 locked, in the fold
    titles = page.evaluate("[...document.querySelectorAll('.puzzel-sizes .level-cell')].map((e) => e.querySelector('.num').textContent)")
    if titles != ["9", "16", "25", "30", "48", "60"]:
        problems.append(f"legpuzzel: the sizes are {titles}")
    labels = page.evaluate("[...document.querySelectorAll('.puzzel-sizes .level-cell')].map((e) => e.getAttribute('aria-label'))")
    if labels != ["9 stukjes, vanaf 3 jaar", "16 stukjes, vanaf 4 jaar", "25 stukjes, vanaf 5 jaar"] + [f"{n} stukjes, volledige versie" for n in (30, 48, 60)]:
        problems.append(f"legpuzzel: the size cells say {labels}")
    subs = page.evaluate("[...document.querySelectorAll('.puzzel-sizes .cell-sub')].map((e) => e.textContent)")
    if subs != ["vanaf 3 jaar", "vanaf 4 jaar", "vanaf 5 jaar", "vanaf 6 jaar", "vanaf 7 jaar", "vanaf 9 jaar"]:
        problems.append(f"legpuzzel: the size cells show {subs}")
    locks = page.evaluate("[...document.querySelectorAll('.puzzel-sizes .level-cell')].map((e) => e.classList.contains('locked') && !!e.closest('.full-fold'))")
    if locks != [False] * 3 + [True] * 3:
        problems.append(f"legpuzzel: locked sizes (in the fold) {locks}")
    # the saved last size (12 pieces, gone from the menu) falls back to 9; the old stars stay
    if page.get_attribute(".puzzel-opt.size-p9", "aria-pressed") != "true":
        problems.append("legpuzzel: a saved last size of 12 pieces did not fall back to 9")
    if page.locator(".puzzel-pic.done").count():
        problems.append("legpuzzel: stars of a size that left the menu tick off a picture")
    small = page.evaluate("Math.min(...[...document.querySelectorAll('.puzzel-sizes .level-cell')].filter((e) => !e.closest('.full-fold')).map((e) => e.getBoundingClientRect().height))")
    if small < 48:
        problems.append(f"legpuzzel: a size button is only {small:.0f} px high")
    for sel in (".puzzel-opt.size-p30", ".puzzel-opt.size-p48", ".puzzel-opt.size-p60", ".puzzel-pic.pic-space", ".puzzel-pic.pic-puppies"):
        choose(page, sel)
        page.wait_for_timeout(200)
        if sel == ".puzzel-opt.size-p30" and "9, 16 en 25 stukjes" not in page.inner_text("#ov-text"):
            problems.append(f"legpuzzel: the offer says {page.inner_text('#ov-text')!r}")
        labels = page.locator("#ov-buttons button").all_inner_texts()
        if labels != ["Oké"]:
            problems.append(f"legpuzzel: locked {sel} offers {labels}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "legpuzzel-1-menu.png"), full_page=True)

    # 9 pieces, the garden: one wrong drop, then every piece by a real drag
    choose(page, ".puzzel-opt.size-p9")
    choose(page, ".puzzel-pic.pic-garden")
    page.wait_for_function("window.__bubbels.puzzel.ready()", timeout=5000)
    page.wait_for_timeout(200)
    page.screenshot(path=str(SHOTS / "legpuzzel-2-start.png"))
    st = pz_state(page)
    pz_drag(page, st["at"][0], st["home"][4])
    page.wait_for_timeout(150)
    if pz_state(page)["placed"][0]:
        problems.append("legpuzzel: a piece snapped into another piece's place")
    for _ in range(9):
        st = pz_state(page)
        if st["over"]:
            break
        i = page.evaluate("window.__bubbels.puzzel.free()")[0]
        near = {"x": st["home"][i]["x"] + st["s"] * 0.2, "y": st["home"][i]["y"] - st["s"] * 0.15}  # a little off: it still snaps
        pz_drag(page, st["at"][i], near)
        page.wait_for_timeout(200)
        if not pz_state(page)["placed"][i]:
            problems.append(f"legpuzzel: piece {i} dropped near its place did not snap ({pz_state(page)['at'][i]} vs {pz_state(page)['home'][i]})")
        if sum(pz_state(page)["placed"]) == 4:
            page.screenshot(path=str(SHOTS / "legpuzzel-3-half.png"))
    st = pz_state(page)
    if not st["over"]:
        problems.append(f"legpuzzel: the 9-piece puzzle is not done: {st['placed']}")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "legpuzzel-4-done.png"))
    if page.inner_text("#ov-title").strip() != "Klaar!":
        problems.append(f"legpuzzel: end card says {page.inner_text('#ov-title')!r}")
    laid = page.evaluate("window.__bubbels.puzzel.done()")
    if laid.get("garden-p9") != 1 or any(laid.get(k) != 1 for k in old):
        problems.append(f"legpuzzel: the puzzle was not saved as laid, or old stars went: {laid}")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Volgende plaatje", "Nog een keer", "Menu"]:
        problems.append(f"legpuzzel: end card on 9 pieces offers {labels}")
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(200)
    if not page.locator(".puzzel-pic.pic-garden.done .check").count():
        problems.append("legpuzzel: the menu does not tick off the laid picture")

    # 16 pieces, the sea: the example picture off, back + keep puzzling halfway, the rest by the hook
    choose(page, ".puzzel-opt.size-p16")
    choose(page, ".puzzel-pic.pic-sea")
    page.wait_for_function("window.__bubbels.puzzel.ready()", timeout=5000)
    page.wait_for_timeout(200)
    st = pz_state(page)
    if len(st["placed"]) != 16 or st["zoomMax"] != 1 or page.is_visible("#legpuzzel-zoom"):
        problems.append(f"legpuzzel: 16 pieces: {len(st['placed'])} pieces, magnifier {st['zoomMax']}")
    page.screenshot(path=str(SHOTS / "legpuzzel-16-start.png"))
    page.click("#legpuzzel-ghost")
    page.wait_for_timeout(250)
    if page.evaluate("getComputedStyle(document.querySelector('#legpuzzel-board canvas')).opacity") != "0":
        problems.append("legpuzzel: the example picture did not turn off")
    for i in range(8):
        k = page.evaluate("window.__bubbels.puzzel.free()")[0]
        page.evaluate(f"window.__bubbels.puzzel.place({k})")
    page.click("#legpuzzel-back")
    page.wait_for_timeout(200)
    if not page.is_visible("#legpuzzel-continue"):
        problems.append("legpuzzel: no 'keep puzzling' halfway a puzzle")
    page.click("#legpuzzel-continue")
    page.wait_for_timeout(300)
    if sum(pz_state(page)["placed"]) != 8:
        problems.append(f"legpuzzel: keep puzzling lost pieces: {pz_state(page)['placed']}")
    # a browser toolbar slides in (the stage a little shorter): the loose pieces stay put
    before = pz_state(page)
    page.set_viewport_size({"width": 390, "height": 824})
    page.wait_for_timeout(400)
    after = pz_state(page)
    if after["s"] == before["s"]:
        moved = [k for k in range(16) if not before["placed"][k] and abs(after["at"][k]["x"] - before["at"][k]["x"]) + abs(after["at"][k]["y"] - before["at"][k]["y"]) > 1
                 and before["at"][k]["y"] + before["s"] < 790]
        if moved:
            problems.append(f"legpuzzel: a small resize moved loose pieces {moved}")
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(400)
    page.click("#legpuzzel-ghost")  # the example picture back on
    pz_finish(page, problems, "16 sea")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "legpuzzel-16-done.png"))
    if page.evaluate("window.__bubbels.puzzel.done()").get("sea-p16") != 1:
        problems.append("legpuzzel: the 16-piece sea was not saved as laid")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Volgende plaatje", "Nog een keer", "Menu"]:
        problems.append(f"legpuzzel: end card on 16 pieces offers {labels}")
    page.click("#ov-buttons button >> text=Menu")
    page.wait_for_timeout(200)

    # 25 pieces, the fruit bowl: the end of the free part
    choose(page, ".puzzel-opt.size-p25")
    choose(page, ".puzzel-pic.pic-fruit")
    page.wait_for_function("window.__bubbels.puzzel.ready()", timeout=5000)
    page.wait_for_timeout(200)
    st = pz_state(page)
    small = min(page.evaluate("[...document.querySelectorAll('.ppiece')].map((c) => c.getBoundingClientRect().width)"))
    if len(st["placed"]) != 25 or small < 44 or st["zoomMax"] != 1:
        problems.append(f"legpuzzel: 25 pieces at 390x844: {len(st['placed'])} pieces, {small:.0f} px, magnifier {st['zoomMax']}")
    page.screenshot(path=str(SHOTS / "legpuzzel-25-start.png"))
    pz_finish(page, problems, "25 fruit")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "legpuzzel-5-fruit-done.png"))
    if page.evaluate("window.__bubbels.puzzel.done()").get("fruit-p25") != 1:
        problems.append("legpuzzel: the 25-piece fruit bowl was not saved as laid")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Volgende plaatje", "Nog een keer", "Meer puzzels", "Menu"]:
        problems.append(f"legpuzzel: the end of the free part offers {labels}")
    page.click("#ov-buttons button >> text=Meer puzzels")
    page.wait_for_timeout(200)
    if page.locator("#ov-buttons button").all_inner_texts() != ["Oké"]:
        problems.append("legpuzzel: 'More puzzles' on the web offers more than OK")
    page.click("#ov-buttons button")
    page.wait_for_timeout(200)
    if not page.is_visible("#screen-legpuzzel-menu"):
        problems.append("legpuzzel: OK on the offer did not land on the menu")
    # the Android back button from a puzzle: its menu
    choose(page, ".puzzel-pic.pic-garden")
    page.wait_for_function("window.__bubbels.puzzel.ready()", timeout=5000)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(200)
    if not page.is_visible("#screen-legpuzzel-menu"):
        problems.append("legpuzzel: the back button did not lead to the menu")
    if errors:
        problems.append(f"legpuzzel: page errors {errors[:3]}")
    ctx.close()


def legpuzzel_layouts(browser, base, problems):
    """Legpuzzel at 320x568, sideways 568x320 and 844x390, desktop, in English at 390x844; free 16
    and 25 pieces (25 at 320x568 offers the magnifier), the full version with 16, 30, 48 and 60 pieces: the board, every piece and the back button on screen, a piece
    with its tabs 44 px or more, the board and the tray apart, no sideways scroll; the last piece
    laid by a drag on each."""
    for w, h, owned, size, pic in ((320, 568, False, "p25", "fruit"), (568, 320, False, "p16", "garden"), (844, 390, False, "p25", "sea"), (1280, 800, False, "p9", "fruit"),
                                   (320, 568, True, "p30", "puppies"), (568, 320, True, "p30", "space"), (390, 844, True, "p16", "zoo"), (1280, 800, True, "p25", "meadow"),
                                   (320, 568, True, "p60", "street"), (568, 320, True, "p48", "fruit"), (1280, 800, True, "p60", "meadow")):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h} {size} {pic}"
        if english and page.inner_text("#tile-legpuzzel .tile-name").strip() != "Jigsaw":
            problems.append(f"legpuzzel {label}: English tile says {page.inner_text('#tile-legpuzzel .tile-name')!r}")
        page.click("#tile-legpuzzel")
        page.wait_for_timeout(200)
        page.evaluate(f"window.__bubbels.puzzel.chooseSize('{size}')")
        page.wait_for_timeout(100)
        page.screenshot(path=str(SHOTS / f"legpuzzel-menu-{w}x{h}{'-full' if owned else ''}.png"), full_page=True)
        wrapped = page.evaluate("""[...document.querySelectorAll('.puzzel-sizes .num, .puzzel-sizes .cell-sub')]
            .filter((el) => el.offsetParent && !el.hidden).map((el) => { const r = document.createRange(); r.selectNodeContents(el);
            return [el.textContent, new Set([...r.getClientRects()].map((q) => Math.round(q.top))).size]; }).filter(([, n]) => n > 1)""")
        if wrapped:
            problems.append(f"legpuzzel {label}: size labels wrap over two lines: {wrapped}")
        choose(page, f".puzzel-pic.pic-{pic}")
        page.wait_for_function("window.__bubbels.puzzel.ready()", timeout=5000)
        page.wait_for_timeout(250)
        for sel in ("#legpuzzel-board", "#legpuzzel-back", "#legpuzzel-ghost", "#legpuzzel-status"):
            r = page.locator(sel).bounding_box()
            if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"legpuzzel {label}: {sel} off screen ({r})")
        boxes = page.evaluate("[...document.querySelectorAll('.ppiece')].map((c) => { const r = c.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
        off = [i for i, (l, t_, r, b) in enumerate(boxes) if l < -0.5 or t_ < -0.5 or r > w + 0.5 or b > h + 0.5]
        if off:
            problems.append(f"legpuzzel {label}: pieces {off} off screen")
        small = min(r - l for l, t_, r, b in boxes)
        if small < 44:
            problems.append(f"legpuzzel {label}: a piece is only {small:.0f} px")
        board = page.locator("#legpuzzel-board").bounding_box()
        st = pz_state(page)
        half = st["s"] / 2
        on_board = [i for i, p in enumerate(st["at"]) if board["x"] + 2 < p["x"] < board["x"] + board["width"] - 2 and board["y"] + 2 < p["y"] < board["y"] + board["height"] - 2]
        if on_board:
            problems.append(f"legpuzzel {label}: pieces {on_board} start on the board")
        if page.evaluate("document.documentElement.scrollWidth") > w:
            problems.append(f"legpuzzel {label}: sideways scroll")
        # the magnifier only when the pieces are small (never for 9 or 16 pieces, never on a desktop;
        # 25 pieces at 320x568 is the smallest free case)
        zoom_shown = page.is_visible("#legpuzzel-zoom")
        if zoom_shown != (st["zoomMax"] > 1) or (zoom_shown and (not mobile or size in ("p9", "p16"))) or ((w, h, size) == (320, 568, "p25") and not zoom_shown):
            problems.append(f"legpuzzel {label}: magnifier shown {zoom_shown} (zoom {st['zoomMax']})")
        print(f"[legpuzzel {label}] piece {st['s']} px ({small:.0f} with tabs), {'side' if st['side'] else 'upright'}, magnifier {st['zoomMax']:.2f}")
        page.screenshot(path=str(SHOTS / f"legpuzzel-{w}x{h}{'-full' if owned else ''}.png"))
        k = page.evaluate("window.__bubbels.puzzel.free()")[0]
        pz_drag(page, st["at"][k], st["home"][k])
        page.wait_for_timeout(200)
        if not pz_state(page)["placed"][k]:
            problems.append(f"legpuzzel {label}: a drag to its place did not snap")
        if errors:
            problems.append(f"legpuzzel {label}: page errors {errors[:2]}")
        ctx.close()


def pz_view(page):
    return page.locator("#legpuzzel-stage").bounding_box()


def pz_inside(r, p, pad=0):
    return r["x"] + pad < p["x"] < r["x"] + r["width"] - pad and r["y"] + pad < p["y"] < r["y"] + r["height"] - pad


def pz_drag_zoomed(page, i):
    """A real drag of piece i through the magnifier: a piece out of view is first brought in by a finger
    on an empty spot; when its place is out of view, the finger holds the piece at the edge of the
    view in that direction until the view has moved there."""
    r = pz_view(page)
    for _ in range(3):  # the piece out of view: a finger on an empty spot brings it in first
        a = pz_state(page)["at"][i]
        if pz_inside(r, a, 4):
            break
        spot = pz_empty_spot(page)
        if not spot:
            break
        c = {"x": r["x"] + r["width"] / 2, "y": r["y"] + r["height"] / 2}
        pz_drag(page, spot, {"x": spot["x"] + c["x"] - a["x"], "y": spot["y"] + c["y"] - a["y"]})
        page.wait_for_timeout(150)
    a = pz_state(page)["at"][i]
    page.mouse.move(a["x"], a["y"])
    page.mouse.down()
    glided = False
    for _ in range(80):
        h = pz_state(page)["home"][i]
        if pz_inside(r, h, 4):
            break
        glided = True
        page.mouse.move(min(max(h["x"], r["x"] + 6), r["x"] + r["width"] - 6), min(max(h["y"], r["y"] + 6), r["y"] + r["height"] - 6), steps=4)
        page.wait_for_timeout(100)
    for _ in range(30):  # a place near the edge may move the view a little more: follow it
        h = pz_state(page)["home"][i]
        page.mouse.move(h["x"], h["y"], steps=3)
        page.wait_for_timeout(120)
        h2 = pz_state(page)["home"][i]
        if abs(h2["x"] - h["x"]) + abs(h2["y"] - h["y"]) < 1:
            break
    page.mouse.up()
    return glided


def pz_empty_spot(page):
    """A point in the view with no loose piece under it (a finger there moves the zoomed view)."""
    return page.evaluate("""() => {
      const r = document.querySelector('#legpuzzel-stage').getBoundingClientRect();
      for (let y = r.top + 20; y < r.bottom - 20; y += 9)
        for (let x = r.left + 20; x < r.right - 20; x += 9)
          if (!document.elementsFromPoint(x, y).some((e) => e.classList.contains('ppiece') && !e.classList.contains('placed'))) return { x, y };
      return null;
    }""")


def legpuzzel_big(browser, base, problems):
    """Legpuzzel 48 and 60 pieces in the full version on a phone, upright 390x844 (Dutch) and
    sideways 844x390 (English): the age on every size button; every piece on screen and 44 px or
    more; a real drag snaps without the magnifier; the magnifier makes a piece 60 px or more, a
    finger on an empty spot moves the view, a real drag through the magnifier (holding the piece at
    the edge until its place comes into view) snaps; the rest laid by the test hook but the last,
    which a real drag finishes: the end card, the puzzle saved through recordStars and ticked off;
    the magnifier stays on for the next puzzle."""
    ages_nl = ["vanaf 3 jaar", "vanaf 4 jaar", "vanaf 5 jaar", "vanaf 6 jaar", "vanaf 7 jaar", "vanaf 9 jaar"]
    ages_en = ["age 3+", "age 4+", "age 5+", "age 6+", "age 7+", "age 9+"]
    for w, h, size, pic, english in ((390, 844, "p60", "meadow", False), (844, 390, "p48", "street", True), (844, 390, "p60", "zoo", False), (390, 844, "p48", "puppies", True)):
        n = int(size[1:])
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h} {size} {pic}"
        page.click("#tile-legpuzzel")
        page.wait_for_timeout(200)
        subs = page.evaluate("[...document.querySelectorAll('.puzzel-sizes .cell-sub')].map((e) => e.textContent)")
        if subs != (ages_en if english else ages_nl):
            problems.append(f"legpuzzel {label}: the size buttons say {subs}")
        choose(page, f".puzzel-opt.size-{size}")
        page.wait_for_timeout(100)
        if page.get_attribute(f".puzzel-opt.size-{size}", "aria-pressed") != "true":
            problems.append(f"legpuzzel {label}: {size} not chosen")
        page.screenshot(path=str(SHOTS / f"legpuzzel-big-menu-{w}x{h}-{size}.png"), full_page=True)
        choose(page, f".puzzel-pic.pic-{pic}")
        page.wait_for_function("window.__bubbels.puzzel.ready()", timeout=8000)
        page.wait_for_timeout(250)
        st = pz_state(page)
        if len(st["placed"]) != n:
            problems.append(f"legpuzzel {label}: {len(st['placed'])} pieces")
        boxes = page.evaluate("[...document.querySelectorAll('.ppiece')].map((c) => { const r = c.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })")
        off = [i for i, (l, t_, r, b) in enumerate(boxes) if l < -0.5 or t_ < -0.5 or r > w + 0.5 or b > h + 0.5]
        small = min(r - l for l, t_, r, b in boxes)
        if off or small < 44:
            problems.append(f"legpuzzel {label}: pieces off screen {off}, smallest {small:.0f} px")
        if not page.is_visible("#legpuzzel-zoom") or page.get_attribute("#legpuzzel-zoom", "aria-pressed") != "false":
            problems.append(f"legpuzzel {label}: no magnifier (or it starts on)")
        page.screenshot(path=str(SHOTS / f"legpuzzel-big-{w}x{h}-{size}.png"))
        # a real drag without the magnifier
        k = page.evaluate("window.__bubbels.puzzel.free()")[0]
        pz_drag(page, st["at"][k], st["home"][k])
        page.wait_for_timeout(200)
        if not pz_state(page)["placed"][k]:
            problems.append(f"legpuzzel {label}: a drag to its place did not snap")
        # the magnifier
        page.click("#legpuzzel-zoom")
        page.wait_for_timeout(400)
        st = pz_state(page)
        if st["zoom"] <= 1 or st["s"] < 60 or page.get_attribute("#legpuzzel-zoom", "aria-pressed") != "true":
            problems.append(f"legpuzzel {label}: the magnifier gives {st['zoom']:.2f}x, a piece of {st['s']:.0f} px")
        if page.evaluate("document.documentElement.scrollWidth") > w or page.evaluate("document.documentElement.scrollHeight") > h:
            problems.append(f"legpuzzel {label}: the zoomed board makes the page scroll")
        for sel in ("#legpuzzel-back", "#legpuzzel-zoom", "#legpuzzel-ghost"):
            r = page.locator(sel).bounding_box()
            if not r or page.evaluate(f"document.elementFromPoint({r['x'] + r['width'] / 2}, {r['y'] + r['height'] / 2})?.closest('{sel}') === null"):
                problems.append(f"legpuzzel {label}: {sel} covered with the magnifier on")
        page.screenshot(path=str(SHOTS / f"legpuzzel-big-{w}x{h}-{size}-zoom.png"))
        # a finger on an empty spot moves the view
        spot = pz_empty_spot(page)
        if not spot:
            problems.append(f"legpuzzel {label}: no empty spot to move the view")
        else:
            before = pz_state(page)["home"][0]
            r = pz_view(page)
            to = {"x": r["x"] + r["width"] - spot["x"] + r["x"], "y": r["y"] + r["height"] - spot["y"] + r["y"]}  # across the middle
            pz_drag(page, spot, to)
            page.wait_for_timeout(150)
            after = pz_state(page)["home"][0]
            if abs(after["x"] - before["x"]) + abs(after["y"] - before["y"]) < 20:
                problems.append(f"legpuzzel {label}: a finger on an empty spot did not move the view ({before} -> {after})")
            if sum(pz_state(page)["placed"]) != 1:
                problems.append(f"legpuzzel {label}: moving the view laid or lost a piece")
            # the magnifier off and on again: back to the middle of the stage, where the tray is
            page.click("#legpuzzel-zoom")
            page.wait_for_timeout(350)
            page.click("#legpuzzel-zoom")
            page.wait_for_timeout(350)
        # a real drag through the magnifier, to a place that may be out of view
        st = pz_state(page)
        r = pz_view(page)
        free = page.evaluate("window.__bubbels.puzzel.free()")
        far = [i for i in free if not pz_inside(r, st["home"][i], 4)]
        if not free:
            problems.append(f"legpuzzel {label}: no loose piece in view with the magnifier on")
            ctx.close()
            continue
        k = (far or free)[0]
        glided = pz_drag_zoomed(page, k)
        page.wait_for_timeout(250)
        if not pz_state(page)["placed"][k]:
            problems.append(f"legpuzzel {label}: a drag through the magnifier did not snap (view moved: {glided})")
        if far and not glided:
            problems.append(f"legpuzzel {label}: the view did not move to a place out of view")
        print(f"[legpuzzel {label}] magnifier {st['zoom']:.2f}x, piece {st['s']:.0f} px; a drag to a place {'out of' if far else 'in'} view, the view moved along: {glided}")
        page.screenshot(path=str(SHOTS / f"legpuzzel-big-{w}x{h}-{size}-zoom-drag.png"))
        # the rest by the test hook, all but one; the last by a real drag
        st = pz_state(page)
        rest = [i for i in range(n) if not st["placed"][i]]
        for i in rest[:-1]:
            if not page.evaluate(f"window.__bubbels.puzzel.place({i})"):
                problems.append(f"legpuzzel {label}: the hook could not lay piece {i}")
                break
        page.wait_for_timeout(200)
        last = rest[-1]
        pz_drag_zoomed(page, last)
        page.wait_for_timeout(250)
        st = pz_state(page)
        if not st["over"]:
            problems.append(f"legpuzzel {label}: not done after the last piece: {sum(st['placed'])} of {n}")
        else:
            page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
            page.screenshot(path=str(SHOTS / f"legpuzzel-big-{w}x{h}-{size}-done.png"))
            key = f"{pic}-{size}"
            if page.evaluate("window.__bubbels.puzzel.done()").get(key) != 1:
                problems.append(f"legpuzzel {label}: {key} not saved: {page.evaluate('window.__bubbels.puzzel.done()')}")
            want = (f"{'Play again' if english else 'Nog een keer'}")
            page.click(f"#ov-buttons button >> text={want}")
            page.wait_for_function("window.__bubbels.puzzel.ready()", timeout=8000)
            page.wait_for_timeout(300)
            if page.get_attribute("#legpuzzel-zoom", "aria-pressed") != "true" or pz_state(page)["zoom"] <= 1:
                problems.append(f"legpuzzel {label}: the magnifier did not stay on for the next puzzle")
            page.click("#legpuzzel-back")
            page.wait_for_timeout(250)
            if not page.locator(f".puzzel-pic.pic-{pic}.done .check").count():
                problems.append(f"legpuzzel {label}: the menu does not tick off {key}")
        if errors:
            problems.append(f"legpuzzel {label}: page errors {errors[:2]}")
        ctx.close()


# ---------- Piano ----------

# Counts the oscillators the page starts, so the test can tell a key made a sound (or, with the
# sound off, did not).
COUNT_OSC = """
(() => {
  window.__osc = 0;
  for (const AC of [window.AudioContext, window.webkitAudioContext]) {
    if (!AC || AC.prototype.__counted) continue;
    const make = AC.prototype.createOscillator;
    AC.prototype.createOscillator = function () { window.__osc++; return make.call(this); };
    AC.prototype.__counted = true;
  }
})();
"""


def pi_state(page):
    return page.evaluate("window.__bubbels.piano.state()")


def pi_key_point(page, key, black=False):
    box = page.locator(f".pkey[data-key='{key}']").bounding_box()
    # a white key low down (under the black keys), a black key in its middle
    return {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] * (0.5 if black else 0.85)}


def pi_touch(cdp, kind, points):
    cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [dict(p, id=i + 1) for i, p in enumerate(points)]})


def piano_flow(browser, base, problems):
    """Piano at 390x844 with real touch: free play (a tap sounds, two fingers hold two keys, a slide
    plays every key it passes, a black key), a locked song offers only OK on the web and leaves the
    child on the list, Vader Jacob played along by tapping the glowing key with one wrong key first
    (the song waits), the end card with 3 stars saved and "More songs" (offer over the list), the
    listen button lighting keys and stopped by a tap, the sound setting followed, the back arrows and
    the Android back button."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(COUNT_OSC)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-piano .tile-name").strip() != "Piano":
        problems.append(f"piano: tile says {page.inner_text('#tile-piano .tile-name')!r}")
    if page.evaluate("document.querySelector('#tile-piano').closest('.tile-group').querySelector('.group-name').textContent") != "Creatief":
        problems.append("piano: the tile is not in the Creatief section")
    page.click("#tile-piano")
    page.wait_for_timeout(250)
    st = pi_state(page)
    if where(page) != ["piano", False] or st["mode"] != "free" or page.inner_text("#piano-title") != "Vrij spelen":
        problems.append(f"piano: the tile opened {where(page)} in {st['mode']} ({page.inner_text('#piano-title')!r}), not free play")

    # a tap sounds
    osc = page.evaluate("window.__osc")
    page.locator(".pkey[data-key='e']").tap()
    page.wait_for_timeout(80)
    st = pi_state(page)
    if st["pressed"] != 1 or page.evaluate("window.__osc") <= osc:
        problems.append(f"piano: a tap on E pressed {st['pressed']} keys and started {page.evaluate('window.__osc') - osc} oscillators")
    # two fingers: two keys down at once, both sound
    pi_touch(cdp, "touchStart", [pi_key_point(page, "c"), pi_key_point(page, "g")])
    page.wait_for_timeout(60)
    st = pi_state(page)
    if sorted(st["down"]) != ["c", "g"] or st["pressed"] != 3:
        problems.append(f"piano: two fingers held {st['down']} ({st['pressed']} presses)")
    page.screenshot(path=str(SHOTS / "piano-flow-two-fingers.png"))
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(60)
    if pi_state(page)["down"]:
        problems.append(f"piano: keys still down after the fingers left: {pi_state(page)['down']}")
    # a slide from C to G plays C D E F G
    a, b = pi_key_point(page, "c"), pi_key_point(page, "g")
    pi_touch(cdp, "touchStart", [a])
    for k in range(1, 13):
        pi_touch(cdp, "touchMove", [{"x": a["x"] + (b["x"] - a["x"]) * k / 12, "y": a["y"]}])
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(60)
    st = pi_state(page)
    if st["pressed"] != 8 or st["down"]:
        problems.append(f"piano: a slide over five keys gave {st['pressed'] - 3} presses (down: {st['down']})")
    # a black key
    pi_touch(cdp, "touchStart", [pi_key_point(page, "fis", black=True)])
    page.wait_for_timeout(60)
    if pi_state(page)["down"] != ["fis"]:
        problems.append(f"piano: a touch on the black key between F and G held {pi_state(page)['down']}")
    pi_touch(cdp, "touchEnd", [])
    page.screenshot(path=str(SHOTS / "piano-flow-free-390x844.png"))

    # the song list; a locked song offers only OK on the web and stays on the list
    page.click("#piano-songs-btn")
    page.wait_for_timeout(200)
    page.screenshot(path=str(SHOTS / "piano-flow-songs-390x844.png"))
    locked = page.eval_on_selector_all(".piano-card.locked", "els => els.map(e => e.dataset.song)")
    if locked != ["kortjakje", "maan", "vreugde"]:
        problems.append(f"piano: locked songs on the web are {locked}")
    choose(page, ".piano-card[data-song='kortjakje']")
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"] or "Vader Jacob zijn gratis" not in page.inner_text("#ov-text"):
        problems.append(f"piano: a locked song offered {card_buttons(page)}: {page.inner_text('#ov-text')!r}")
    page.click("#ov-buttons button >> nth=0")
    landed(page, "piano locked song", "piano-songs", problems)

    # Vader Jacob: one wrong key first (the song waits), then every glowing key by a real tap
    choose(page, ".piano-card[data-song='jacob']")
    page.wait_for_timeout(200)
    st = pi_state(page)
    if st["mode"] != "song" or st["glow"] != ["c"] or page.inner_text("#piano-title") != "Vader Jacob":
        problems.append(f"piano: Vader Jacob opened as {st['mode']} with {st['glow']} glowing")
    page.locator(".pkey[data-key='a']").tap()
    page.wait_for_timeout(60)
    st = pi_state(page)
    if st["index"] != 0 or st["misses"] != 1 or st["glow"] != ["c"]:
        problems.append(f"piano: a wrong key moved the song to {st['index']} (misses {st['misses']}, glow {st['glow']})")
    n = st["length"]
    for i in range(n):
        st = pi_state(page)
        if len(st["glow"]) != 1 or st["glow"][0] != st["target"]:
            problems.append(f"piano: note {i}: glowing {st['glow']}, the song wants {st['target']}")
            break
        page.locator(".pkey.glow").tap()
        if i == 9:
            page.wait_for_timeout(120)
            page.screenshot(path=str(SHOTS / "piano-flow-song-390x844.png"))
    try:
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    except Exception:
        problems.append("piano: no end card after the last note of Vader Jacob")
    page.wait_for_timeout(600)  # the stars pop in one by one
    page.screenshot(path=str(SHOTS / "piano-song-done.png"))
    if page.inner_text("#ov-title") != "Super!" or card_buttons(page) != ["Meer liedjes", "Nog een keer", "Liedjes"]:
        problems.append(f"piano: end card {page.inner_text('#ov-title')!r} with {card_buttons(page)}")
    if page.evaluate("window.__bubbels.piano.stars()") != {"jacob": 3}:
        problems.append(f"piano: saved stars {page.evaluate('window.__bubbels.piano.stars()')}")
    if page.evaluate("window.__bubbels.save().games.piano") != {"stars": {"jacob": 3}}:
        problems.append(f"piano: the save has {page.evaluate('window.__bubbels.save().games.piano')}")
    # "More songs": the offer over the song list, OK lands on the list
    web_offer_ok(page, "piano more songs", "piano-songs", problems)
    if page.locator(".piano-card[data-song='jacob'] .piano-card-end svg.on").count() != 3:
        problems.append("piano: the list does not show Vader Jacob's 3 stars")

    # listen: the keys light up one after another, a tap stops it
    choose(page, ".piano-card[data-song='jacob']")
    page.wait_for_timeout(150)
    heard = pi_state(page)["heard"]
    page.click("#piano-listen")
    try:
        page.wait_for_function("window.__bubbels.piano.state().lit.length > 0", timeout=3000)
    except Exception:
        problems.append("piano: listen lit no key")
    page.wait_for_timeout(1500)
    st = pi_state(page)
    if not st["listening"] or st["heard"] - heard < 3 or st["glow"]:
        problems.append(f"piano: listening {st['listening']}, {st['heard'] - heard} notes heard, glow {st['glow']}")
    if page.get_attribute("#piano-listen", "aria-pressed") != "true":
        problems.append("piano: the listen button does not show Stop while it plays")
    page.wait_for_function("window.__bubbels.piano.state().lit.length > 0", timeout=3000)
    page.wait_for_timeout(60)  # the light comes on in a few frames
    page.screenshot(path=str(SHOTS / "piano-flow-listen-390x844.png"))
    # the app to the background: listening stops, no key stays lit or down
    hide = "Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange'))"
    back = "delete document.hidden; document.dispatchEvent(new Event('visibilitychange'))"
    page.evaluate(hide)
    page.wait_for_timeout(100)
    st = pi_state(page)
    if st["listening"] or st["lit"]:
        problems.append(f"piano: in the background still listening {st['listening']}, lit {st['lit']}")
    page.evaluate(back)
    pi_touch(cdp, "touchStart", [pi_key_point(page, "g")])
    page.wait_for_timeout(60)
    held = pi_state(page)["down"]
    page.evaluate(hide)
    page.wait_for_timeout(60)
    if held != ["g"] or pi_state(page)["down"]:
        problems.append(f"piano: a held key ({held}) stayed down in the background: {pi_state(page)['down']}")
    pi_touch(cdp, "touchEnd", [])
    page.evaluate(back)
    page.click("#piano-listen")
    page.wait_for_function("window.__bubbels.piano.state().lit.length > 0", timeout=3000)
    page.locator(".pkey[data-key='c']").tap()
    page.wait_for_timeout(100)
    st = pi_state(page)
    if st["listening"] or st["lit"] or st["index"] != 1:
        problems.append(f"piano: a tap during listening left listening {st['listening']}, lit {st['lit']}, the song at {st['index']}")

    # back: the song goes to the list, the list to free play, free play home; the Android back the same
    page.click("#piano-back")
    page.wait_for_timeout(100)
    if where(page) != ["piano-songs", False]:
        problems.append(f"piano: back from a song landed on {where(page)}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["piano", False] or pi_state(page)["mode"] != "free":
        problems.append(f"piano: Android back from the list landed on {where(page)} {pi_state(page)['mode']}")
    page.click("#piano-back")
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"piano: back from free play landed on {where(page)}")

    # the sound setting: off, the piano says so and plays nothing; its button turns it on again
    page.click("#btn-settings")
    page.click("[data-sound='off']")
    page.click("#screen-settings [data-go='home']")
    page.wait_for_timeout(150)
    page.click("#tile-piano")
    page.wait_for_timeout(150)
    if not page.is_visible("#piano-muted"):
        problems.append("piano: no word that the sound is off")
    page.screenshot(path=str(SHOTS / "piano-flow-muted-390x844.png"))
    osc = page.evaluate("window.__osc")
    page.locator(".pkey[data-key='d']").tap()
    page.wait_for_timeout(60)
    if page.evaluate("window.__osc") != osc:
        problems.append("piano: a key made a sound with the sound off")
    page.click("#piano-sound-on")
    page.wait_for_timeout(100)
    osc = page.evaluate("window.__osc")
    page.locator(".pkey[data-key='d']").tap()
    page.wait_for_timeout(60)
    if page.is_visible("#piano-muted") or page.evaluate("window.__osc") <= osc:
        problems.append("piano: 'Geluid aan' did not bring the sound back")
    if page.evaluate("window.__bubbels.save().settings.muted") is not False:
        problems.append("piano: 'Geluid aan' was not saved")
    if errors:
        problems.append(f"piano: page errors {errors[:2]}")
    if foreign:
        problems.append(f"piano: requests outside the app {foreign[:2]}")
    ctx.close()


def piano_layouts(browser, base, problems):
    """Piano on a small phone, sideways and on desktop, free play and a song: every key on screen,
    the coloured keys wide and tall enough for a small finger, no sideways scrolling; in English;
    and in the full version every song open."""
    for w, h, owned in ((320, 568, False), (360, 740, False), (568, 320, False), (844, 390, True), (390, 844, False), (1280, 800, False)):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h}{' full' if owned else ''}"
        page.click("#tile-piano")
        page.wait_for_timeout(250)
        song = "vreugde" if owned else "jacob"
        for mode in ("free", "song"):
            if mode == "song":
                page.click("#piano-songs-btn")
                page.wait_for_timeout(150)
                page.screenshot(path=str(SHOTS / f"piano-songs-{w}x{h}.png"), full_page=True)
                locked = page.locator(".piano-card.locked").count()
                if locked != (0 if owned else 3):
                    problems.append(f"piano {label}: {locked} songs locked")
                choose(page, f".piano-card[data-song='{song}']")
                page.wait_for_timeout(200)
                for k in range(3):
                    page.evaluate(f"window.__bubbels.piano.press(window.__bubbels.piano.state().target)")
                page.wait_for_timeout(150)
            keys = page.eval_on_selector_all(".pkey", "els => els.map(e => { const r = e.getBoundingClientRect(); return [e.dataset.key, e.classList.contains('white'), r.left, r.top, r.width, r.height]; })")
            for key, white, x, y, kw, kh in keys:
                if x < -0.5 or y < -0.5 or x + kw > w + 0.5 or y + kh > h + 0.5:
                    problems.append(f"piano {label} {mode}: key {key} off screen ({x:.0f},{y:.0f} {kw:.0f}x{kh:.0f})")
            whites = [k for k in keys if k[1]]
            narrow = min(k[4] for k in whites)
            short = min(k[5] for k in whites)
            print(f"[piano {label} {mode}] coloured keys {narrow:.0f}x{short:.0f} px, black {min(k[4] for k in keys if not k[1]):.0f} px")
            if narrow < (36 if w < 360 else (41 if w < 390 else 44)) or short < 120:
                problems.append(f"piano {label} {mode}: coloured keys only {narrow:.0f}x{short:.0f} px")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"piano {label} {mode}: the page scrolls sideways")
            for sel in ("#piano-back", "#piano-title") + (("#piano-listen", "#piano-strip") if mode == "song" else ("#piano-songs-btn",)):
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < 0 or r["y"] < 0 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"piano {label} {mode}: {sel} not on screen ({r})")
            if mode == "song":
                bar = page.locator("#piano-songbar").bounding_box()
                top = min(k[3] for k in keys)
                if bar["y"] + bar["height"] > top:
                    problems.append(f"piano {label}: the notes strip runs into the keys")
                if page.locator("#piano-strip .pnote").count() < 4:
                    problems.append(f"piano {label}: the strip shows only {page.locator('#piano-strip .pnote').count()} notes")
            if english:
                want = {"free": "Free play", "song": "Frère Jacques"}[mode]
                if page.inner_text("#piano-title") != want:
                    problems.append(f"piano {label}: English title {page.inner_text('#piano-title')!r}, expected {want!r}")
            page.screenshot(path=str(SHOTS / f"piano-{mode}-{w}x{h}.png"))
        if errors:
            problems.append(f"piano {label}: page errors {errors[:2]}")
        ctx.close()


PI_IN_VIEW = """(k) => {
  if (document.querySelector('#piano-view').scrollLeft) return false;  // only the transform may move the keys
  const v = document.querySelector('#piano-view').getBoundingClientRect();
  const r = document.querySelector(`.pkey[data-key='${k}']`).getBoundingClientRect();
  return r.left >= v.left - 0.5 && r.right <= v.right + 0.5 && r.left >= -0.5 && r.right <= innerWidth + 0.5 && r.top >= -0.5 && r.bottom <= innerHeight + 0.5;
}"""
PI_STILL = "!document.getAnimations().some((a) => a.effect && a.effect.target && a.effect.target.id === 'piano-keys')"


def pi_play_big(page, label, problems, shot=None):
    """Play the open 7-10 song to its end by real taps on the glowing key, checking before every tap
    that the key is in the window (the keyboard follows the song). Returns the windows seen."""
    views = set()
    n = pi_state(page)["length"]
    for i in range(n):
        page.wait_for_function(PI_STILL, timeout=3000)
        st = pi_state(page)
        views.add(st["view"])
        if len(st["glow"]) != 1 or st["glow"][0] != st["target"]:
            problems.append(f"piano {label}: note {i}: glowing {st['glow']}, the song wants {st['target']}")
            return views
        if not page.evaluate(PI_IN_VIEW, st["target"]):
            problems.append(f"piano {label}: note {i} ({st['target']}) is out of sight (window {st['view']}+{st['visible']})")
            return views
        page.locator(".pkey.glow").tap()
        if shot and i == shot[0]:
            page.wait_for_function(PI_STILL, timeout=3000)
            page.wait_for_timeout(150)
            page.screenshot(path=str(SHOTS / shot[1]))
    return views


def piano_big(browser, base, problems):
    """The 7-10 piano. 390x844 on the web with real touch: the age buttons on the song list, the
    locked songs offer only OK, free play shows a window of 8 of the 15 coloured keys with the map
    and the turn line, the map moves the window, the whole Ode to Joy (free, with F#) played to the
    end by taps while the window follows, 3 stars and "More songs", the age kept after a reload, back
    to 4-6. In the full version: Fur Elise played to the end on 390x844 (black keys, the window
    following both ways) and listened to, and on 844x390 every key in sight with no map; the
    window at 320x568 and 568x320."""
    # ---- the web, upright
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(COUNT_OSC)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-piano")
    page.wait_for_timeout(200)
    if pi_state(page)["level"] != "small" or pi_state(page)["keys"] != 13:
        problems.append(f"piano big: a new player starts on {pi_state(page)['level']} with {pi_state(page)['keys']} keys")
    page.click("#piano-songs-btn")
    page.wait_for_timeout(150)
    ages = page.eval_on_selector_all(".piano-level", "els => els.map(e => [e.textContent, e.getAttribute('aria-pressed')])")
    if ages != [["4-6 jaar", "true"], ["7-10 jaar", "false"]]:
        problems.append(f"piano big: the age buttons are {ages}")
    small = min(page.eval_on_selector_all(".piano-level", "els => els.map(e => e.getBoundingClientRect().height)"))
    if small < 56:
        problems.append(f"piano big: the age buttons are only {small:.0f} px high")
    choose(page, ".piano-level[data-level='big']", tap=True)
    page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "piano-big-songs-390x844.png"))
    songs = page.eval_on_selector_all(".piano-card", "els => els.map(e => e.dataset.song)")
    locked = page.eval_on_selector_all(".piano-card.locked", "els => els.map(e => e.dataset.song)")
    if songs != ["free", "ode", "wilhelmus", "bergkoning", "turks", "elise"] or locked != ["wilhelmus", "bergkoning", "turks", "elise"]:
        problems.append(f"piano big: the 7-10 list is {songs}, locked {locked}")
    choose(page, ".piano-card[data-song='elise']")
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"] or "Ode aan de vreugde zijn gratis" not in page.inner_text("#ov-text"):
        problems.append(f"piano big: a locked 7-10 song offered {card_buttons(page)}: {page.inner_text('#ov-text')!r}")
    page.click("#ov-buttons button >> nth=0")
    landed(page, "piano big locked song", "piano-songs", problems)

    # free play: a window of 8 coloured keys, the map, the line to turn the phone
    choose(page, ".piano-card[data-song='free']")
    page.wait_for_timeout(250)
    st = pi_state(page)
    if st["mode"] != "free" or st["keys"] != 25 or st["visible"] != 8 or st["view"] != 0:
        problems.append(f"piano big: free play has {st['keys']} keys, {st['visible']} in sight from {st['view']}")
    if page.inner_text("#piano-sub") != "7\u201110\u00a0jaar":
        problems.append(f"piano big: the free play header says {page.inner_text('#piano-sub')!r}")
    if not page.is_visible("#piano-map") or not page.is_visible("#piano-turn"):
        problems.append("piano big: no map or no line to turn the phone on an upright phone")
    widths = page.eval_on_selector_all(".pkey.white", "els => els.map(e => e.getBoundingClientRect().width)")
    if min(widths) < 44:
        problems.append(f"piano big: coloured keys only {min(widths):.0f} px")
    if page.evaluate("document.documentElement.scrollWidth") > 390:
        problems.append("piano big: the page scrolls sideways")
    page.screenshot(path=str(SHOTS / "piano-big-free-390x844.png"))
    # the map: a finger slid to its right end shows the top keys, and the top C plays
    m = page.locator("#piano-map").bounding_box()
    y = m["y"] + m["height"] / 2
    pi_touch(cdp, "touchStart", [{"x": m["x"] + 20, "y": y}])
    for k in range(1, 9):
        pi_touch(cdp, "touchMove", [{"x": m["x"] + 20 + (m["width"] - 25) * k / 8, "y": y}])
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(350)
    st = pi_state(page)
    if st["view"] != 7 or not page.evaluate(PI_IN_VIEW, "c6") or st["pressed"]:
        problems.append(f"piano big: the map slid to window {st['view']} (C6 in sight: {page.evaluate(PI_IN_VIEW, 'c6')}, keys pressed {st['pressed']})")
    osc = page.evaluate("window.__osc")
    page.locator(".pkey[data-key='c6']").tap()
    page.wait_for_timeout(60)
    if pi_state(page)["pressed"] != 1 or page.evaluate("window.__osc") <= osc:
        problems.append("piano big: the top C did not sound after sliding the map")
    page.screenshot(path=str(SHOTS / "piano-big-map-390x844.png"))
    # a finger holds the top C while another slides the map to the left end: the held finger lets
    # go of its key, and trembling on the key that slid under it plays nothing
    c6 = pi_key_point(page, "c6")
    pi_touch(cdp, "touchStart", [c6])
    page.wait_for_timeout(60)
    pi_touch(cdp, "touchStart", [c6, {"x": m["x"] + 4, "y": y}])
    page.wait_for_timeout(350)
    for dx in (3, -3, 2):
        pi_touch(cdp, "touchMove", [{"x": c6["x"] + dx, "y": c6["y"]}, {"x": m["x"] + 4, "y": y}])
        page.wait_for_timeout(30)
    st = pi_state(page)
    if st["view"] != 0 or st["pressed"] != 2 or st["down"]:
        problems.append(f"piano big: a finger held while the map moved: window {st['view']}, presses {st['pressed']} (want 2), down {st['down']}")
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(60)

    # the whole Ode to Joy by taps; the window follows down to the low A and back up
    page.click("#piano-songs-btn")
    page.wait_for_timeout(150)
    choose(page, ".piano-card[data-song='ode']")
    page.wait_for_timeout(250)
    if pi_state(page)["song"] != "ode" or page.inner_text("#piano-sub") != "Liedjes \u00b7 7\u201110\u00a0jaar":
        problems.append(f"piano big: the Ode opened as {pi_state(page)['song']} under {page.inner_text('#piano-sub')!r}")
    # the map slides the glowing F# out of sight; a wrong key held down brings it back, but only
    # once the finger is lifted (the keys never slide under a finger)
    m = page.locator("#piano-map").bounding_box()
    pi_touch(cdp, "touchStart", [{"x": m["x"] + 4, "y": m["y"] + m["height"] / 2}])
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_function(PI_STILL, timeout=3000)
    if pi_state(page)["view"] != 0 or page.evaluate(PI_IN_VIEW, "fis5"):
        problems.append(f"piano big: the map did not slide the Ode's first key away (window {pi_state(page)['view']})")
    c4 = pi_key_point(page, "c4")
    p0 = pi_state(page)["pressed"]
    pi_touch(cdp, "touchStart", [c4])
    page.wait_for_timeout(350)
    pi_touch(cdp, "touchMove", [{"x": c4["x"] + 3, "y": c4["y"]}])
    page.wait_for_timeout(30)
    st = pi_state(page)
    if st["misses"] != 1 or st["view"] != 0 or st["pressed"] != p0 + 1:
        problems.append(f"piano big: a held wrong key: misses {st['misses']}, window {st['view']} while held, presses {st['pressed'] - p0}")
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(60)
    page.wait_for_function(PI_STILL, timeout=3000)
    if not page.evaluate(PI_IN_VIEW, "fis5") or pi_state(page)["glow"] != ["fis5"]:
        problems.append(f"piano big: after a wrong key the glowing F# is not back in sight (window {pi_state(page)['view']})")
    views = pi_play_big(page, "big ode", problems, shot=(20, "piano-big-song-390x844.png"))
    if len(views) < 2:
        problems.append(f"piano big: the window never moved during the Ode ({views})")
    try:
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    except Exception:
        problems.append(f"piano big: no end card after the Ode ({pi_state(page)})")
        ctx.close()
        return
    page.wait_for_timeout(600)
    page.screenshot(path=str(SHOTS / "piano-big-done-390x844.png"))
    if page.inner_text("#ov-title") != "Super!" or card_buttons(page) != ["Meer liedjes", "Nog een keer", "Liedjes"]:
        problems.append(f"piano big: Ode end card {page.inner_text('#ov-title')!r} with {card_buttons(page)}")
    if page.evaluate("window.__bubbels.save().games.piano") != {"stars": {"ode": 3}, "level": "big"}:
        problems.append(f"piano big: the save has {page.evaluate('window.__bubbels.save().games.piano')}")
    if "Wilhelmus" not in page.inner_text("#ov-text") and "volledige versie" not in page.inner_text("#ov-text"):
        problems.append(f"piano big: the end card says {page.inner_text('#ov-text')!r}")
    web_offer_ok(page, "piano big more songs", "piano-songs", problems)
    if page.locator(".piano-card[data-song='ode'] .piano-card-end svg.on").count() != 3:
        problems.append("piano big: the list does not show the Ode's 3 stars")

    # the age is kept: after a reload the tile opens the 7-10 piano
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-piano")
    page.wait_for_timeout(250)
    st = pi_state(page)
    if st["level"] != "big" or st["keys"] != 25:
        problems.append(f"piano big: after a reload the piano is {st['level']} with {st['keys']} keys")
    # and back to 4-6: the toy piano as before, no map
    page.click("#piano-songs-btn")
    page.wait_for_timeout(150)
    choose(page, ".piano-level[data-level='small']", tap=True)
    page.wait_for_timeout(150)
    songs = page.eval_on_selector_all(".piano-card", "els => els.map(e => e.dataset.song)")
    choose(page, ".piano-card[data-song='free']")
    page.wait_for_timeout(250)
    st = pi_state(page)
    if songs != ["free", "jacob", "kortjakje", "maan", "vreugde"] or st["keys"] != 13 or page.is_visible("#piano-map") or page.is_visible("#piano-turn"):
        problems.append(f"piano big: back on 4-6 the list is {songs}, {st['keys']} keys, map {page.is_visible('#piano-map')}")
    if page.inner_text("#piano-sub") != "Piano" or page.evaluate("window.__bubbels.save().games.piano.level") != "small":
        problems.append(f"piano big: back on 4-6 the header says {page.inner_text('#piano-sub')!r}")
    if errors:
        problems.append(f"piano big: page errors {errors[:2]}")
    if foreign:
        problems.append(f"piano big: requests outside the app {foreign[:2]}")
    ctx.close()

    # ---- the full version: Fur Elise upright, then sideways and small screens
    for w, h in ((390, 844), (844, 390), (320, 568), (568, 320)):
        label = f"big {w}x{h} full"
        ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        page.click("#tile-piano")
        page.wait_for_timeout(200)
        page.click("#piano-songs-btn")
        page.wait_for_timeout(150)
        choose(page, ".piano-level[data-level='big']", tap=True)
        page.wait_for_timeout(150)
        if page.locator(".piano-card.locked").count():
            problems.append(f"piano {label}: songs locked in the full version")
        choose(page, ".piano-card[data-song='elise']")
        page.wait_for_timeout(250)
        st = pi_state(page)
        whites = page.eval_on_selector_all(".pkey.white", "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.width, r.height]; })")
        seen = [x for x in whites if x[0] >= -0.5 and x[1] <= w + 0.5]
        narrow = min(x[2] for x in whites)
        short = min(x[3] for x in whites)
        print(f"[piano {label}] {st['visible']} of 15 coloured keys in sight, {narrow:.0f}x{short:.0f} px, map {page.is_visible('#piano-map')}")
        if narrow < (41.5 if w < 360 else 44) or short < 120:
            problems.append(f"piano {label}: coloured keys only {narrow:.0f}x{short:.0f} px")
        if len(seen) != st["visible"]:
            problems.append(f"piano {label}: {len(seen)} coloured keys on screen, the window says {st['visible']}")
        if page.evaluate("document.documentElement.scrollWidth") > w:
            problems.append(f"piano {label}: the page scrolls sideways")
        if (w, h) == (844, 390):
            if st["visible"] != 15 or page.is_visible("#piano-map") or page.is_visible("#piano-turn"):
                problems.append(f"piano {label}: sideways {st['visible']} keys in sight, map {page.is_visible('#piano-map')}")
        elif not page.is_visible("#piano-map") or page.is_visible("#piano-turn") != (h > w):
            problems.append(f"piano {label}: map {page.is_visible('#piano-map')}, turn line {page.is_visible('#piano-turn')}")
        for sel in ("#piano-back", "#piano-title", "#piano-listen", "#piano-strip"):
            r = page.locator(sel).bounding_box()
            if not r or r["x"] < 0 or r["y"] < 0 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"piano {label}: {sel} not on screen ({r})")
        bar = page.locator("#piano-songbar").bounding_box()
        top = page.locator("#piano-view").bounding_box()["y"]
        if bar["y"] + bar["height"] > top:
            problems.append(f"piano {label}: the notes strip runs into the keys")
        if (w, h) in ((390, 844), (844, 390)):
            views = pi_play_big(page, label, problems, shot=(12, f"piano-big-elise-{w}x{h}.png"))
            try:
                page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
            except Exception:
                problems.append(f"piano {label}: no end card after Fur Elise")
            st = pi_state(page)
            if st["misses"] != 0 or page.evaluate("window.__bubbels.piano.stars()").get("elise") != 3:
                problems.append(f"piano {label}: Fur Elise ended with {st['misses']} misses, stars {page.evaluate('window.__bubbels.piano.stars()')}")
            if card_buttons(page) != ["Nog een keer", "Liedjes"]:
                problems.append(f"piano {label}: the last song's end card has {card_buttons(page)}")
            if w < h and len(views) < 2:
                problems.append(f"piano {label}: the window never moved during Fur Elise ({views})")
            page.click("#ov-buttons button >> nth=0")  # again
            page.wait_for_timeout(200)
            # listening: every key that lights up is in sight
            page.click("#piano-listen")
            outside = []
            for k in range(12):
                page.wait_for_timeout(180)
                page.wait_for_function(PI_STILL, timeout=3000)
                for key in pi_state(page)["lit"]:
                    if not page.evaluate(PI_IN_VIEW, key):
                        outside.append(key)
            if outside:
                problems.append(f"piano {label}: listening lit keys out of sight: {outside}")
            page.click("#piano-listen")
        else:
            page.screenshot(path=str(SHOTS / f"piano-big-{w}x{h}.png"))
        if errors:
            problems.append(f"piano {label}: page errors {errors[:2]}")
        ctx.close()


# ---------- Drumstel ----------


def dr_state(page):
    return page.evaluate("window.__bubbels.drums.state()")


def dr_point(page, pad):
    box = page.locator(f".dpad[data-pad='{pad}']").bounding_box()
    return {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] / 2}


def dr_wait(page, cond, timeout=6000):
    page.wait_for_function(f"(() => {{ const s = window.__bubbels.drums.state(); return {cond}; }})()", timeout=timeout)


def drums_flow(browser, base, problems):
    """Drumstel at 390x844 with real touch: the tile in Creatief opens free play, a tap sounds, two
    fingers hit two pads at once; a locked rhythm offers only OK on the web and leaves the child on
    the list; Rock (4-6) played to the end by tapping the glowing pad after the count-in, with one
    wrong pad first (the rhythm waits), 3 stars saved and "More rhythms" (the offer over the list);
    Rock (7-10) played on the beat with two fingers at once; Listen lights the pads and stops in the
    background, no pad stays down there; the back arrows and the Android back button; the sound
    setting followed."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(COUNT_OSC)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-drums .tile-name").strip() != "Drumstel":
        problems.append(f"drums: tile says {page.inner_text('#tile-drums .tile-name')!r}")
    if page.evaluate("document.querySelector('#tile-drums').closest('.tile-group').querySelector('.group-name').textContent") != "Creatief":
        problems.append("drums: the tile is not in the Creatief section")
    page.locator("#tile-drums").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "drums-flow-home-390x844.png"))
    page.click("#tile-drums")
    page.wait_for_timeout(250)
    st = dr_state(page)
    if where(page) != ["drums", False] or st["mode"] != "free" or page.inner_text("#drums-title") != "Vrij spelen":
        problems.append(f"drums: the tile opened {where(page)} in {st['mode']} ({page.inner_text('#drums-title')!r}), not free play")

    # a tap sounds
    osc = page.evaluate("window.__osc")
    page.locator(".dpad[data-pad='kick']").tap()
    page.wait_for_timeout(80)
    st = dr_state(page)
    if st["hits"] != 1 or page.evaluate("window.__osc") <= osc:
        problems.append(f"drums: a tap on the kick hit {st['hits']} pads and started {page.evaluate('window.__osc') - osc} oscillators")
    # two fingers: two pads down at once, both sound
    osc = page.evaluate("window.__osc")
    pi_touch(cdp, "touchStart", [dr_point(page, "snare"), dr_point(page, "hihat")])
    page.wait_for_timeout(60)
    st = dr_state(page)
    if sorted(st["down"]) != ["hihat", "snare"] or st["hits"] != 3 or page.evaluate("window.__osc") <= osc:
        problems.append(f"drums: two fingers held {st['down']} ({st['hits']} hits)")
    page.screenshot(path=str(SHOTS / "drums-flow-two-fingers.png"))
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(60)
    if dr_state(page)["down"]:
        problems.append(f"drums: pads still down after the fingers left: {dr_state(page)['down']}")
    page.screenshot(path=str(SHOTS / "drums-flow-free-390x844.png"))

    # the rhythm list; a locked rhythm offers only OK on the web and stays on the list
    page.click("#drums-list-btn")
    page.wait_for_timeout(200)
    page.screenshot(path=str(SHOTS / "drums-flow-list-390x844.png"), full_page=True)
    locked = page.eval_on_selector_all(".drums-card.locked", "els => els.map(e => e.dataset.rhythm)")
    if locked != ["mars1", "jacob1", "paard1", "mars2", "jacob2", "disco2"]:
        problems.append(f"drums: locked rhythms on the web are {locked}")
    choose(page, ".drums-card[data-rhythm='jacob1']")
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"] or "gratis" not in page.inner_text("#ov-text"):
        problems.append(f"drums: a locked rhythm offered {card_buttons(page)}: {page.inner_text('#ov-text')!r}")
    page.click("#ov-buttons button >> nth=0")
    landed(page, "drums locked rhythm", "drums-list", problems)

    # Rock (4-6): Begin, the count-in, one wrong pad (the rhythm waits), then every glowing pad by a tap
    choose(page, ".drums-card[data-rhythm='rock1']")
    page.wait_for_timeout(200)
    st = dr_state(page)
    if st["phase"] != "ready" or not page.is_visible("#drums-go") or page.inner_text("#drums-title") != "Rock":
        problems.append(f"drums: Rock opened in phase {st['phase']} (Begin shown: {page.is_visible('#drums-go')})")
    page.screenshot(path=str(SHOTS / "drums-flow-ready-390x844.png"))
    page.click("#drums-go")
    try:
        dr_wait(page, "s.count === 2", 3000)
        page.screenshot(path=str(SHOTS / "drums-flow-count-390x844.png"))
        dr_wait(page, "s.phase === 'play' && s.glow.length === 1", 4000)
    except Exception:
        problems.append(f"drums: no count-in and glow after Begin: {dr_state(page)}")
    page.locator(".dpad[data-pad='crash']").tap()
    page.wait_for_timeout(60)
    st = dr_state(page)
    if st["index"] != 0 or st["misses"] != 1 or st["glow"] != ["kick"]:
        problems.append(f"drums: a wrong pad moved the rhythm to {st['index']} (misses {st['misses']}, glow {st['glow']})")
    n = st["length"]
    for i in range(n):
        try:
            dr_wait(page, f"s.done || (s.index === {i} && s.glow.length === 1)", 4000)
        except Exception:
            problems.append(f"drums: step {i} never glowed: {dr_state(page)}")
            break
        st = dr_state(page)
        if st["glow"] != st["target"]:
            problems.append(f"drums: step {i}: glowing {st['glow']}, the rhythm wants {st['target']}")
            break
        page.locator(".dpad.glow").tap()
        if i == 5:
            page.wait_for_timeout(100)
            page.screenshot(path=str(SHOTS / "drums-flow-rhythm-390x844.png"))
    try:
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    except Exception:
        problems.append("drums: no end card after the last step of Rock")
    page.wait_for_timeout(600)
    page.screenshot(path=str(SHOTS / "drums-flow-done.png"))
    if page.inner_text("#ov-title") != "Super!" or card_buttons(page) != ["Meer ritmes", "Nog een keer", "Ritmes"]:
        problems.append(f"drums: end card {page.inner_text('#ov-title')!r} with {card_buttons(page)}")
    if page.evaluate("window.__bubbels.drums.stars()") != {"rock1": 3}:
        problems.append(f"drums: saved stars {page.evaluate('window.__bubbels.drums.stars()')}")
    web_offer_ok(page, "drums more rhythms", "drums-list", problems)
    if page.locator(".drums-card[data-rhythm='rock1'] .drums-card-end svg.on").count() != 3:
        problems.append("drums: the list does not show Rock's 3 stars")

    # Rock (7-10) on the beat: a ring closes in, both pads of a pair tapped at once with two fingers
    choose(page, ".drums-card[data-rhythm='rock2']")
    page.wait_for_timeout(150)
    page.click("#drums-go")
    shot = False
    t_end = time.time() + 25
    while time.time() < t_end:
        st = dr_state(page)
        if st["phase"] == "done" or where(page)[1]:
            break
        if st["glow"] and st["dueIn"] is not None and st["dueIn"] < 30:
            if not shot and len(st["glow"]) == 2:
                page.screenshot(path=str(SHOTS / "drums-flow-beat-390x844.png"))
                shot = True
            pi_touch(cdp, "touchStart", [dr_point(page, p) for p in st["glow"]])
            pi_touch(cdp, "touchEnd", [])
            page.wait_for_timeout(40)
        else:
            page.wait_for_timeout(8)
    try:
        page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    except Exception:
        problems.append(f"drums: no end card after Rock on the beat: {dr_state(page)}")
    page.wait_for_timeout(500)
    page.screenshot(path=str(SHOTS / "drums-flow-beat-done.png"))
    got = page.evaluate("window.__bubbels.drums.stars()").get("rock2", 0)
    print(f"[drums] Rock on the beat by real taps: {dr_state(page)['good']} of {dr_state(page)['length']} in time, {got} stars")
    if got < 2:
        problems.append(f"drums: Rock on the beat by taps on time gave {got} stars ({dr_state(page)['good']} of {dr_state(page)['length']})")
    if card_buttons(page) != ["Meer ritmes", "Nog een keer", "Ritmes"]:
        problems.append(f"drums: end card on the beat with {card_buttons(page)}")
    page.click("#ov-buttons button >> nth=2")  # Ritmes
    page.wait_for_timeout(150)

    # listen: the count-in, then the pads light up one after another; the background stops it
    choose(page, ".drums-card[data-rhythm='rock1']")
    page.wait_for_timeout(150)
    page.click("#drums-listen")
    try:
        dr_wait(page, "s.lit.length > 0", 5000)
    except Exception:
        problems.append("drums: listen lit no pad")
    page.wait_for_timeout(1200)
    st = dr_state(page)
    if not st["listening"] or st["heard"] < 2 or st["glow"] or page.is_visible("#drums-go"):
        problems.append(f"drums: listening {st['listening']}, {st['heard']} steps heard, glow {st['glow']}")
    if page.get_attribute("#drums-listen", "aria-pressed") != "true":
        problems.append("drums: the listen button does not show Stop while it plays")
    dr_wait(page, "s.lit.length > 0", 3000)
    page.wait_for_timeout(40)
    page.screenshot(path=str(SHOTS / "drums-flow-listen-390x844.png"))
    hide = "Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange'))"
    back = "delete document.hidden; document.dispatchEvent(new Event('visibilitychange'))"
    page.evaluate(hide)
    page.wait_for_timeout(100)
    st = dr_state(page)
    if st["listening"] or st["lit"]:
        problems.append(f"drums: in the background still listening {st['listening']}, lit {st['lit']}")
    page.evaluate(back)
    # playing along, then the background: back to Begin, and no pad stays down
    page.click("#drums-go")
    dr_wait(page, "s.phase === 'count'", 2000)
    pi_touch(cdp, "touchStart", [dr_point(page, "floor")])
    page.wait_for_timeout(60)
    held = dr_state(page)["down"]
    page.evaluate(hide)
    page.wait_for_timeout(60)
    st = dr_state(page)
    if held != ["floor"] or st["down"] or st["phase"] != "ready" or st["count"]:
        problems.append(f"drums: in the background a held pad ({held}) stayed down {st['down']}, phase {st['phase']}, count {st['count']}")
    pi_touch(cdp, "touchEnd", [])
    page.evaluate(back)
    page.wait_for_timeout(100)
    if not page.is_visible("#drums-go"):
        problems.append("drums: no Begin after coming back from the background")

    # back: the rhythm goes to the list, the list to free play, free play home; the Android back the same
    page.click("#drums-back")
    page.wait_for_timeout(100)
    if where(page) != ["drums-list", False]:
        problems.append(f"drums: back from a rhythm landed on {where(page)}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["drums", False] or dr_state(page)["mode"] != "free":
        problems.append(f"drums: Android back from the list landed on {where(page)} {dr_state(page)['mode']}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"drums: Android back from free play landed on {where(page)}")

    # the sound setting: off, the kit says so and plays nothing; its button turns it on again
    page.click("#btn-settings")
    page.click("[data-sound='off']")
    page.click("#screen-settings [data-go='home']")
    page.wait_for_timeout(150)
    page.click("#tile-drums")
    page.wait_for_timeout(150)
    if not page.is_visible("#drums-muted"):
        problems.append("drums: no word that the sound is off")
    page.screenshot(path=str(SHOTS / "drums-flow-muted-390x844.png"))
    osc = page.evaluate("window.__osc")
    page.locator(".dpad[data-pad='tom1']").tap()
    page.wait_for_timeout(60)
    if page.evaluate("window.__osc") != osc:
        problems.append("drums: a pad made a sound with the sound off")
    page.click("#drums-sound-on")
    page.wait_for_timeout(100)
    osc = page.evaluate("window.__osc")
    page.locator(".dpad[data-pad='tom1']").tap()
    page.wait_for_timeout(60)
    if page.is_visible("#drums-muted") or page.evaluate("window.__osc") <= osc:
        problems.append("drums: 'Geluid aan' did not bring the sound back")
    if errors:
        problems.append(f"drums: page errors {errors[:2]}")
    if foreign:
        problems.append(f"drums: requests outside the app {foreign[:2]}")
    ctx.close()


def music_bars(browser, base, problems, game):
    """Piano and Drumstel on the shell's bar (phase 2): with every song or rhythm (the longest
    names too) the bar stays 100 px or less at 320x568, in Dutch and English, so the keys and pads
    keep their room. Full version, so every one can be opened."""
    btn, card, key = {"piano": ("#piano-songs-btn", ".piano-card", "song"), "drums": ("#drums-list-btn", ".drums-card", "rhythm")}[game]
    for lang in ("nl", "en"):
        ctx = browser.new_context(bypass_csp=True, locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": 320, "height": 568}, has_touch=True, is_mobile=True)
        ctx.add_init_script(OWNED_APP)
        ctx.add_init_script("localStorage.setItem('bubbels.settings.v1', JSON.stringify({muted: true, lang: '%s'}))" % lang)
        page = ctx.new_page()
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        page.locator(f"#tile-{game}").scroll_into_view_if_needed()
        page.click(f"#tile-{game}")
        page.wait_for_timeout(300)
        page.click(btn)
        page.wait_for_timeout(200)
        levels = page.eval_on_selector_all(".piano-level", "els => els.map((e) => e.dataset.level)") or [None]
        worst = (0, "")
        for level in levels:
            if level:
                page.click(f".piano-level[data-level='{level}']")
                page.wait_for_timeout(150)
            ids = page.eval_on_selector_all(f"{card}:not(.lead)", f"els => els.map((e) => e.dataset.{key})")
            for rid in ids:
                page.click(f"{card}[data-{key}='{rid}']")
                page.wait_for_timeout(200)
                hud = page.locator(f".{game}-hud").bounding_box()
                title = page.inner_text(f"#{game}-title")
                if hud["height"] > worst[0]:
                    worst = (hud["height"], title)
                page.click(f"#{game}-back")
                page.wait_for_timeout(150)
                if not page.is_visible(card):
                    page.click(btn)
                    page.wait_for_timeout(150)
                if level and page.get_attribute(f".piano-level[data-level='{level}']", "aria-pressed") != "true":
                    page.click(f".piano-level[data-level='{level}']")
                    page.wait_for_timeout(150)
        if worst[0] > 100:
            problems.append(f"{game} 320x568 {lang}: the bar is {worst[0]:.0f} px high with {worst[1]!r} (100 at most)")
        print(f"[{game} 320x568 {lang}] highest bar {worst[0]:.0f} px ({worst[1]!r})")
        ctx.close()


def piano_bars(browser, base, problems):
    music_bars(browser, base, problems, "piano")


def drums_bars(browser, base, problems):
    music_bars(browser, base, problems, "drums")


def drums_layouts(browser, base, problems):
    """Drumstel on a small phone, an ordinary phone (in English), sideways and on desktop, free play
    and a rhythm: the pads stand like a real drum kit (never the plain grid at these sizes), every
    pad on screen, big enough for a small hand, none overlapping, the bar above the kit, Begin on
    screen, no sideways scrolling; in the full version every rhythm open."""
    for w, h, owned in ((320, 568, False), (390, 844, False), (844, 390, True), (568, 320, False), (1280, 800, False)):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h}{' full' if owned else ''}"
        page.click("#tile-drums")
        page.wait_for_timeout(250)
        rhythm = "jacob2" if owned else "rock1"
        for mode in ("free", "rhythm"):
            if mode == "rhythm":
                page.click("#drums-list-btn")
                page.wait_for_timeout(150)
                page.screenshot(path=str(SHOTS / f"drums-list-{w}x{h}.png"), full_page=True)
                locked = page.locator(".drums-card.locked").count()
                if locked != (0 if owned else 6):
                    problems.append(f"drums {label}: {locked} rhythms locked")
                choose(page, f".drums-card[data-rhythm='{rhythm}']")
                page.wait_for_timeout(200)
                go = page.locator("#drums-go").bounding_box()
                if not go or go["x"] < 0 or go["y"] < 0 or go["x"] + go["width"] > w or go["y"] + go["height"] > h:
                    problems.append(f"drums {label}: Begin not on screen ({go})")
                page.screenshot(path=str(SHOTS / f"drums-ready-{w}x{h}.png"))
                page.click("#drums-go")
                page.wait_for_function("window.__bubbels.drums.state().phase === 'play' && window.__bubbels.drums.state().glow.length > 0", timeout=6000)
                page.wait_for_timeout(120)
            pads = page.eval_on_selector_all(".dpad", "els => els.map(e => { const r = e.getBoundingClientRect(); const f = e.querySelector('.dpad-face').getBoundingClientRect(); return [e.dataset.pad, r.left, r.top, r.width, r.height, f.width, f.height]; })")
            for pad, x, y, pw, ph, fw, fh in pads:
                if x < -0.5 or y < -0.5 or x + pw > w + 0.5 or y + ph > h + 0.5:
                    problems.append(f"drums {label} {mode}: pad {pad} off screen ({x:.0f},{y:.0f} {pw:.0f}x{ph:.0f})")
                if fw > pw + 0.5 or fh > ph + 0.5:
                    problems.append(f"drums {label} {mode}: the drawn {pad} ({fw:.0f}) is bigger than its pad ({pw:.0f}x{ph:.0f})")
            for i in range(len(pads)):
                for j in range(i + 1, len(pads)):
                    a, b = pads[i], pads[j]
                    if not (a[1] + a[3] <= b[1] + 0.5 or b[1] + b[3] <= a[1] + 0.5 or a[2] + a[4] <= b[2] + 0.5 or b[2] + b[4] <= a[2] + 0.5):
                        problems.append(f"drums {label} {mode}: {a[0]} and {b[0]} overlap")
            small = min(min(p[3], p[4]) for p in pads)
            face = min(p[5] for p in pads)
            print(f"[drums {label} {mode}] {page.evaluate('window.__bubbels.drums.state().shape')}: pads at least {small:.0f} px, drawn {face:.0f} px")
            if small < 80 or face < 70:
                problems.append(f"drums {label} {mode}: pads only {small:.0f} px (drawn {face:.0f})")
            # it looks like a real kit: the kick lowest and in the middle, the toms on it, the cymbals
            # above, the hi-hat on the left and the floor tom on the right, with the stands drawn
            box = {p[0]: p[1:5] for p in pads}
            mx = lambda k: box[k][0] + box[k][2] / 2
            low = lambda k: box[k][1] + box[k][3]
            kit_ok = (
                all(low(k) <= low("kick") + 0.5 for k in box)
                and mx("tom1") < mx("kick") < mx("tom2")
                and max(low("tom1"), low("tom2")) <= box["kick"][1] + 0.5
                and box["crash"][1] < box["hihat"][1] and box["ride"][1] < box["floor"][1]
                and mx("hihat") == min(mx(k) for k in box)
                and mx("hihat") < mx("snare") <= mx("kick") < mx("floor")
            )
            if not kit_ok:
                problems.append(f"drums {label} {mode}: the pads do not stand like a drum kit: {box}")
            # the whole touch area hits, corners too (the kick's feet): no rounded button drops a tap
            missed = page.evaluate("""() => [...document.querySelectorAll('.dpad')].flatMap((el) => {
                const r = el.getBoundingClientRect();
                return [[r.left + 2, r.top + 2], [r.right - 2, r.top + 2], [r.left + 2, r.bottom - 2], [r.right - 2, r.bottom - 2]]
                    .filter(([x, y]) => document.elementFromPoint(x, y)?.closest('.dpad') !== el)
                    .map(([x, y]) => `${el.dataset.pad} ${Math.round(x)},${Math.round(y)}`);
            })""")
            if missed:
                problems.append(f"drums {label} {mode}: a tap in a pad's corner misses it: {missed[:4]}")
            kit_box = page.locator("#drums-kit").bounding_box()
            if abs(max(p[2] + p[4] for p in pads) - (kit_box["y"] + kit_box["height"])) > 1:
                problems.append(f"drums {label} {mode}: the kit does not stand on the bottom of its box")
            if page.locator(".drums-stands svg path").count() < 2:
                problems.append(f"drums {label} {mode}: no stands drawn behind the kit")
            want = "wide" if w > h else "tall"
            if page.evaluate("window.__bubbels.drums.state().shape") != want:
                problems.append(f"drums {label} {mode}: the kit is {page.evaluate('window.__bubbels.drums.state().shape')}, expected {want}")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"drums {label} {mode}: the page scrolls sideways")
            for sel in ("#drums-back", "#drums-title") + (("#drums-listen", "#drums-strip") if mode == "rhythm" else ("#drums-list-btn",)):
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < 0 or r["y"] < 0 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"drums {label} {mode}: {sel} not on screen ({r})")
            if mode == "rhythm":
                bar = page.locator("#drums-bar").bounding_box()
                top = min(p[2] for p in pads)
                if bar["y"] + bar["height"] > top + 0.5:
                    problems.append(f"drums {label}: the strip runs into the kit")
                if page.locator("#drums-strip .dstep").count() < 4:
                    problems.append(f"drums {label}: the strip shows only {page.locator('#drums-strip .dstep').count()} steps")
            if english:
                want = {"free": "Free play", "rhythm": "Rock"}[mode]
                if page.inner_text("#drums-title") != want or page.inner_text("#tile-drums .tile-name") != "Drums":
                    problems.append(f"drums {label}: English title {page.inner_text('#drums-title')!r}, expected {want!r}")
            page.screenshot(path=str(SHOTS / f"drums-{mode}-{w}x{h}.png"))
        if errors:
            problems.append(f"drums {label}: page errors {errors[:2]}")
        ctx.close()


def kg_state(page):
    return page.evaluate("window.__bubbels.kangoeroe.state()")


def kg_settle(page):
    """Wait until the kangaroo has made every hop on screen."""
    page.wait_for_function("(() => { const v = window.__bubbels.kangoeroe.view(); return v && !v.moving; })()", timeout=6000)


def kg_next(page, i):
    page.wait_for_function(f"(() => {{ const s = window.__bubbels.kangoeroe.state(); return s.i > {i} || s.done; }})()", timeout=8000)


def kg_tap(page, sel):
    """A real tap on a button that must be on screen and enabled."""
    loc = page.locator(sel)
    if loc.is_disabled():
        raise AssertionError(f"{sel} is disabled")
    loc.tap()


def kg_tap_line(page, n):
    """A real tap on the number line at number n (a little above the line, where a finger lands)."""
    x = page.evaluate(f"window.__bubbels.kangoeroe.x({n})")
    box = page.locator("#kg-linebox").bounding_box()
    page.touchscreen.tap(x, box["y"] + box["height"] * 0.6)


def kangoeroe_flow(browser, base, problems):
    """Kangoeroe op de getallenlijn at 390x844 with real taps: the tile in Leren opens the menu, a
    locked tier offers only OK on the web; round t1-1 played to the end: one wrong answer first (a
    gentle bounce back to the start, the way drawn as dashed arcs, counted once), "how many hops?"
    by tapping +1 to the flag (numbered arcs, +1 greyed at the flag) and then the number, "3 + 4"
    by +1 taps with the pips filling and then Hier!, one sum by a tap on the line; 2 stars saved;
    the next round with back (the Android back button) and "keep playing"; the end of the free part
    offers only OK and lands on the menu with the save kept; no voice, nothing from outside."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    name = page.inner_text("#tile-kangoeroe .tile-name").replace("­", "").replace("\n", " ").strip()
    if name != "Kangoeroe op de getallenlijn":
        problems.append(f"kangoeroe: the tile says {name!r}")
    if page.evaluate("document.querySelector('#tile-kangoeroe').closest('.tile-group').querySelector('.group-name').textContent") != "Leren":
        problems.append("kangoeroe: the tile is not in the Leren section")
    page.locator("#tile-kangoeroe").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "kangoeroe-home-390x844.png"))
    page.locator("#tile-kangoeroe").tap()
    page.wait_for_timeout(200)
    if where(page) != ["kangoeroe-menu", False]:
        problems.append(f"kangoeroe: the tile opened {where(page)}")
    locked = page.locator("#kangoeroe-menu .level-cell.locked:not(.random-btn)").count()
    if locked != 6:
        problems.append(f"kangoeroe: {locked} rounds locked on the web, expected 6 (tiers 2 and 3)")
    page.screenshot(path=str(SHOTS / "kangoeroe-menu-390x844.png"), full_page=True)
    choose(page, "#kangoeroe-menu .level-cell[data-round='t2-1']", tap=True)
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"kangoeroe: a locked round offers {card_buttons(page)}, not the web's OK")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if where(page) != ["kangoeroe-menu", False] or kg_state(page):
        problems.append(f"kangoeroe: after OK on a locked round: {where(page)}")

    # round t1-1 by real taps
    choose(page, "#kangoeroe-menu .level-cell[data-round='t1-1']", tap=True)
    page.wait_for_timeout(200)
    if not page.is_visible("#overlay"):
        problems.append("kangoeroe: no how-to card on the first round")
    else:
        page.screenshot(path=str(SHOTS / "kangoeroe-how-390x844.png"))
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    did = {"wrong": False, "count": False, "pips": False, "line": False}
    for i in range(8):
        st = kg_state(page)
        q = st["q"]
        label = f"kangoeroe t1-1 q{i + 1} {q['kind']} {q['start']}"
        if page.locator("#kg-pips").is_visible() != (q["kind"] == "add"):
            problems.append(f"{label}: pips shown {page.locator('#kg-pips').is_visible()}")
        if i == 0:
            # a wrong answer first: back to the start, the way drawn, counted once
            if q["ask"] == "count":
                wrong = next(o for o in q["options"] if o != q["answer"])
                kg_tap(page, f"#kg-hops .kg-hop[data-d='1']")
                kg_tap(page, f"#kg-answer .kg-option[data-n='{wrong}']")
            else:
                kg_tap(page, "#kg-here")  # still on the start: not the answer
            page.wait_for_timeout(120)
            st = kg_state(page)
            arcs = page.locator("#kg-over .kg-arc.hint").count()
            if not st["hint"] or st["mistakes"] != 1 or st["pos"] != q["start"] or st["trail"] or arcs != len(q["hint"]) or st["i"] != 0:
                problems.append(f"{label}: after a wrong answer hint={st['hint']} mistakes={st['mistakes']} pos={st['pos']} trail={st['trail']} arcs={arcs}/{len(q['hint'])}")
            if "Bijna" not in page.inner_text("#kg-status"):
                problems.append(f"{label}: the status after a wrong answer says {page.inner_text('#kg-status')!r}")
            kg_settle(page)
            page.screenshot(path=str(SHOTS / "kangoeroe-hint-390x844.png"))
            did["wrong"] = True
        if q["ask"] == "count":
            for k in range(q["answer"]):
                kg_tap(page, "#kg-hops .kg-hop[data-d='1']")
            st = kg_state(page)
            arcs = page.locator("#kg-static .kg-arc.on").count()
            if st["pos"] != q["to"] or len(st["trail"]) != q["answer"] or arcs != q["answer"]:
                problems.append(f"{label}: after {q['answer']} taps on +1 the kangaroo is on {st['pos']} with {arcs} arcs, not on the flag {q['to']}")
            if not page.locator("#kg-hops .kg-hop[data-d='1']").is_disabled():
                problems.append(f"{label}: +1 still works at the flag")
            nums = page.eval_on_selector_all("#kg-static .kg-arc-label.on", "els => els.map(e => e.textContent)")
            if nums and nums != [str(k + 1) for k in range(q["answer"])]:
                problems.append(f"{label}: the arcs are numbered {nums}")
            kg_settle(page)
            if not did["count"]:
                page.screenshot(path=str(SHOTS / "kangoeroe-count-390x844.png"))
            did["count"] = True
            kg_tap(page, f"#kg-answer .kg-option[data-n='{q['answer']}']")
        elif not did["line"] and i > 0:
            # one sum by a tap on the line: the kangaroo jumps there in one arc, then Hier!
            kg_tap_line(page, q["answer"])
            page.wait_for_timeout(60)
            st = kg_state(page)
            if st["pos"] != q["answer"] or len(st["trail"]) != 1:
                problems.append(f"{label}: a tap on {q['answer']} on the line put the kangaroo on {st['pos']} ({st['trail']})")
            kg_settle(page)
            did["line"] = True
            kg_tap(page, "#kg-here")
        else:
            for k in range(q["answer"] - st["pos"]):
                kg_tap(page, "#kg-hops .kg-hop[data-d='1']")
            pips = page.locator("#kg-pips .kg-pip.on").count()
            if pips != q["terms"][0]:
                problems.append(f"{label}: {pips} pips filled after {q['terms'][0]} hops")
            if not did["pips"]:
                kg_settle(page)
                page.screenshot(path=str(SHOTS / "kangoeroe-add-390x844.png"))
            did["pips"] = True
            kg_tap(page, "#kg-here")
        page.wait_for_timeout(80)
        if i < 7 and "Goed" not in page.inner_text("#kg-status"):
            problems.append(f"{label}: the right answer says {page.inner_text('#kg-status')!r}")
        kg_next(page, i)
    if not all(did.values()):
        problems.append(f"kangoeroe: round t1-1 did not cover every kind of answer: {did}")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    page.screenshot(path=str(SHOTS / "kangoeroe-win-390x844.png"))
    if page.inner_text("#ov-title").strip() != "Goed gedaan!" or page.evaluate("window.__bubbels.kangoeroe.stars()").get("t1-1") != 2:
        problems.append(f"kangoeroe: t1-1 with one mistake ended {page.inner_text('#ov-title')!r}, stars {page.evaluate('window.__bubbels.kangoeroe.stars()')}")
    if card_buttons(page) != ["Volgende ronde", "Nog een keer", "Rondes"]:
        problems.append(f"kangoeroe: the end card offers {card_buttons(page)}")

    # the next round; the Android back button halfway and "keep playing"
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(200)
    st = kg_state(page)
    if st["roundId"] != "t1-2" or st["i"] != 0:
        problems.append(f"kangoeroe: Volgende ronde started {st['roundId']}")
    q = st["q"]
    if q["ask"] == "count":
        page.evaluate(f"window.__bubbels.kangoeroe.pick({q['answer']})")
    else:
        page.evaluate(f"window.__bubbels.kangoeroe.tapLine({q['answer']})")
        page.evaluate("window.__bubbels.kangoeroe.here()")
    kg_next(page, 0)
    page.evaluate("window.__bubbels.kangoeroe.hop(1)")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    if where(page) != ["kangoeroe-menu", False] or not page.is_visible("#kangoeroe-continue") or page.inner_text("#kangoeroe-continue").strip() != "Verder spelen":
        problems.append(f"kangoeroe: back from a round went to {where(page)} without Verder spelen")
    page.locator("#kangoeroe-continue").tap()
    page.wait_for_timeout(150)
    st2 = kg_state(page)
    if where(page) != ["kangoeroe", False] or st2["i"] != 1 or st2["roundId"] != "t1-2":
        problems.append(f"kangoeroe: Verder spelen opened {where(page)} at question {st2['i'] + 1}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    page.evaluate("window.__bubbels.back()")  # the menu goes home
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"kangoeroe: back from the menu went to {where(page)}")

    # the end of the free part: "Meer rondes" offers only OK on the web, and lands on the menu
    page.locator("#tile-kangoeroe").click()
    page.evaluate("window.__bubbels.kangoeroe.start('t1-3')")
    page.wait_for_timeout(150)
    for i in range(8):
        q = kg_state(page)["q"]
        if q["ask"] == "count":
            page.evaluate(f"window.__bubbels.kangoeroe.pick({q['answer']})")
        else:
            page.evaluate(f"window.__bubbels.kangoeroe.tapLine({q['answer']})")
            page.evaluate("window.__bubbels.kangoeroe.here()")
        kg_next(page, i)
    if "laatste gratis" not in page.inner_text("#ov-text"):
        problems.append(f"kangoeroe: the end of t1-3 says {page.inner_text('#ov-text')!r}")
    if web_offer_ok(page, "kangoeroe t1-3", "kangoeroe-menu", problems):
        if page.evaluate("window.__bubbels.kangoeroe.stars()").get("t1-3") != 3:
            problems.append(f"kangoeroe: t1-3 not saved ({page.evaluate('window.__bubbels.kangoeroe.stars()')})")
    if page.locator("audio").count() or page.evaluate("typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking"):
        problems.append("kangoeroe: something speaks")
    if errors:
        problems.append(f"kangoeroe: page errors {errors[:3]}")
    if foreign:
        problems.append(f"kangoeroe: requests outside the app {foreign[:3]}")
    ctx.close()


def kangoeroe_layouts(browser, base, problems):
    """Kangoeroe on a small phone, an ordinary phone (in English), sideways and on desktop, tier 1
    and (full version) tier 3: every button on screen and 48 px or more, the line and the sum on
    screen, no sideways scrolling; on 0-100 a phone shows a window of the line with the map above
    it, and hopping +10 moves the window so the kangaroo stays in sight."""
    for w, h in ((320, 568), (390, 844), (568, 320), (844, 390), (1280, 800)):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        for rid in ("t1-1", "t2-1", "t3-1"):
            label = f"kangoeroe {w}x{h} {rid}"
            page.evaluate(f"window.__bubbels.kangoeroe.start('{rid}')")
            page.wait_for_timeout(200)
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            q = kg_state(page)["q"]
            if rid == "t3-1":
                # follow the way with the buttons: the kangaroo never leaves the window
                for a, b in q["hint"]:
                    d = b - a
                    step = d if d in q["buttons"] else (1 if d > 0 else -1)
                    for _ in range(abs(d // step)):
                        page.locator(f"#kg-hops .kg-hop[data-d='{step}']").click()
                    kg_settle(page)
                    page.wait_for_timeout(300)
                    v = page.evaluate("window.__bubbels.kangoeroe.view()")
                    pos = kg_state(page)["pos"]
                    if not (v["lo"] <= pos <= v["lo"] + v["size"]):
                        problems.append(f"{label}: the kangaroo on {pos} is out of the window {v['lo']}-{v['lo'] + v['size']}")
                    lb = page.locator("#kg-linebox").bounding_box()
                    x = page.evaluate(f"window.__bubbels.kangoeroe.x({pos})")
                    if not (lb["x"] <= x <= lb["x"] + lb["width"]):
                        problems.append(f"{label}: the kangaroo on {pos} is drawn outside the line ({x:.0f})")
                v = page.evaluate("window.__bubbels.kangoeroe.view()")
                if mobile and (not v["map"] or v["size"] >= 100):
                    problems.append(f"{label}: a phone shows {v['size']} numbers without the map")
                if not mobile and v["size"] != 100:
                    problems.append(f"{label}: desktop shows only {v['size']} numbers")
                if v["unit"] < 8 and v["size"] > 20:
                    problems.append(f"{label}: numbers only {v['unit']:.1f} px apart")
                print(f"[kangoeroe {w}x{h}] 0-100: {v['size']} in view, {v['unit']:.1f} px a number, map {v['map']}")
            if rid == "t2-1" and q["ask"] == "land" and (w, h) == (390, 844):
                # a double tap (or a held Enter) on Hier! after a wrong answer counts only once:
                # the second try is kept
                page.locator("#kg-here").dblclick()
                page.keyboard.press("Enter")
                page.wait_for_timeout(120)
                st = kg_state(page)
                if st["tries"] != 1 or st["mistakes"] != 1 or not st["hint"] or st["waiting"]:
                    problems.append(f"{label}: a double tap on Hier! counted tries={st['tries']} mistakes={st['mistakes']} waiting={st['waiting']}")
                kg_settle(page)
            spill = page.eval_on_selector_all("#kg-hops .kg-hop", "els => els.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent)")
            if spill:
                problems.append(f"{label}: the labels {spill} spill out of their buttons")
            targets = ["#kangoeroe-back"] + [f"#kg-hops .kg-hop >> nth={k}" for k in range(page.locator("#kg-hops .kg-hop").count())]
            targets += ["#kg-here"] if q["ask"] == "land" else [f"#kg-answer .kg-option >> nth={k}" for k in range(len(q["options"]))]
            for sel in targets + ["#kg-sum", "#kg-linebox"] + (["#kg-map"] if page.is_visible("#kg-map") else []):
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"{label}: {sel} not on screen ({r})")
                elif sel in targets and (r["width"] < 47.5 or r["height"] < 47.5):
                    problems.append(f"{label}: {sel} only {r['width']:.0f}x{r['height']:.0f} px")
                elif sel == "#kg-linebox" and r["height"] < 90:
                    problems.append(f"{label}: the line has only {r['height']:.0f} px")
                elif sel == "#kg-map" and r["height"] < 44:
                    problems.append(f"{label}: the map is {r['height']:.0f} px high")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label}: the page scrolls sideways")
            for sel in ("#wk-shop", "#wk-laid", "#wk-goods"):
                if page.locator(sel).evaluate("e => e.scrollHeight > e.clientHeight + 1"):
                    problems.append(f"{label}: {sel} hides part of what is in it")
            text = page.locator("#kg-sum").evaluate("e => e.scrollWidth > e.clientWidth + 1")
            if text:
                problems.append(f"{label}: the sum does not fit")
            if english and page.inner_text("#kg-sub") != "Kangaroo Hops":
                problems.append(f"{label}: English title {page.inner_text('#kg-sub')!r}")
            page.screenshot(path=str(SHOTS / f"kangoeroe-{rid}-{w}x{h}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        if errors:
            problems.append(f"kangoeroe {w}x{h}: page errors {errors[:2]}")
        ctx.close()


def wk_state(page):
    return page.evaluate("window.__bubbels.winkel.state()")


def wk_poll(page, cond, label, problems, tries=100):
    """Poll the game state in Python (wait_for_function evaluates a string, which the real CSP blocks)."""
    for _ in range(tries):
        st = wk_state(page)
        if st and cond(st):
            return st
        page.wait_for_timeout(60)
    problems.append(f"{label}: waited in vain ({wk_state(page)})")
    return wk_state(page)


def wk_say(page):
    """What the shopkeeper says now (the bubble), with the no-break space after € as a space."""
    return page.inner_text("#wk-say").replace("\u00a0", " ").strip()


def wk_next(page, i, problems, label="winkel"):
    return wk_poll(page, lambda s: s["i"] > i or s["done"], f"{label}: question {i + 1} did not move on", problems)


def wk_tap(page, sel):
    """A real tap on something that must be on screen and enabled."""
    loc = page.locator(sel).first
    if loc.is_disabled():
        raise AssertionError(f"{sel} is disabled")
    loc.tap()


def wk_lay_taps(page, coins):
    """Lay coins from the purse (or till) by real taps on their stacks."""
    for d in coins:
        wk_tap(page, f"#wk-wallet .wk-stack[data-d='{d}']")


def wk_pay_hook(page, i, problems, label):
    """Answer question i through the test hook (the solution, or the cheapest pair), then wait."""
    st = wk_state(page)
    q = st["q"]
    if q["ask"] == "basket":
        for k in q["best"]:
            page.evaluate(f"window.__bubbels.winkel.pick({k})")
    else:
        for d in q["solution"]:
            page.evaluate(f"window.__bubbels.winkel.lay({d})")
    page.evaluate("window.__bubbels.winkel.pay()")
    return wk_next(page, i, problems, label)


def wk_drag(page, src, dst):
    """A real drag with the mouse from the middle of `src` to the middle of `dst`."""
    a = page.locator(src).first.bounding_box()
    b = page.locator(dst).first.bounding_box()
    page.mouse.move(a["x"] + a["width"] / 2, a["y"] + a["height"] / 2)
    page.mouse.down()
    for k in range(1, 9):
        page.mouse.move(a["x"] + a["width"] / 2 + (b["x"] + b["width"] / 2 - a["x"] - a["width"] / 2) * k / 8,
                        a["y"] + a["height"] / 2 + (b["y"] + b["height"] / 2 - a["y"] - a["height"] / 2) * k / 8)
        page.wait_for_timeout(16)
    page.mouse.up()
    page.wait_for_timeout(80)


def wk_finger(page, cdp, src, dst):
    """A real finger drag (touch events through CDP) from the middle of `src` to the middle of `dst`."""
    a = page.locator(src).first.bounding_box()
    b = page.locator(dst).first.bounding_box()
    ax, ay = a["x"] + a["width"] / 2, a["y"] + a["height"] / 2
    bx, by = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": ax, "y": ay, "id": 1}]})
    # out and back when the drop is on the coin's own button: a real drag, not a tap
    path = [(ax + 40 * k / 4, ay - 40 * k / 4) for k in range(1, 5)] + [(ax + 40 - 40 * k / 4, ay - 40 + 40 * k / 4) for k in range(1, 5)] if (ax, ay) == (bx, by) else \
        [(ax + (bx - ax) * k / 8, ay + (by - ay) * k / 8) for k in range(1, 9)]
    for x, y in path:
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y, "id": 1}]})
        page.wait_for_timeout(16)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    page.wait_for_timeout(120)


def winkel_flow(browser, base, problems):
    """Winkeltje at 390x844 with real taps: the tile in Leren opens the menu, a locked tier offers
    only OK on the web; round t1-1 (3-5, whole euros) played to the end by taps on the purse with
    one too-few payment first (the missing coin shown as a ghost, the line says how much, counted
    once, a second tap on Betalen counts nothing), one coin taken back by a tap on the counter, one
    laid and one taken back by a real drag; 2 stars saved; the next round, back (the Android back
    button) + keep playing with the counter kept; the end of the free part offers only OK and lands
    on the menu with the save kept; no voice, nothing from outside."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    name = page.inner_text("#tile-winkel .tile-name").strip()
    if name != "Winkeltje":
        problems.append(f"winkel: the tile says {name!r}")
    if page.evaluate("document.querySelector('#tile-winkel').closest('.tile-group').querySelector('.group-name').textContent") != "Leren":
        problems.append("winkel: the tile is not in the Leren section")
    page.locator("#tile-winkel").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "winkel-home-390x844.png"))
    page.locator("#tile-winkel").tap()
    page.wait_for_timeout(200)
    if where(page) != ["winkel-menu", False]:
        problems.append(f"winkel: the tile opened {where(page)}")
    locked = page.locator("#winkel-menu .level-cell.locked:not(.random-btn)").count()
    if locked != 6:
        problems.append(f"winkel: {locked} rounds locked on the web, expected 6 (6-7 and 8-10)")
    if page.locator("#winkel-menu .level-grid:not(.fold-emptied) .level-cell.locked:not(.random-btn)").count() != page.locator("#winkel-menu .full-fold .level-cell.locked:not(.random-btn)").count():
        problems.append("winkel: a locked round sits between the free ones (not in the fold)")
    page.screenshot(path=str(SHOTS / "winkel-menu-390x844.png"), full_page=True)
    choose(page, "#winkel-menu .level-cell[data-round='t2-1']", tap=True)
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"winkel: a locked round offers {card_buttons(page)}, not the web's OK")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if where(page) != ["winkel-menu", False] or wk_state(page):
        problems.append(f"winkel: after OK on a locked round: {where(page)}")

    # round t1-1 by real taps
    choose(page, "#winkel-menu .level-cell[data-round='t1-1']", tap=True)
    page.wait_for_timeout(200)
    if not page.is_visible("#overlay"):
        problems.append("winkel: no how-to card on the first round")
    else:
        page.screenshot(path=str(SHOTS / "winkel-how-390x844.png"))
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    did = {"short": False, "tapBack": False, "dragLay": False, "dragBack": False, "finger": False}
    for i in range(6):
        st = wk_state(page)
        q = st["q"]
        n = q["target"] // 100
        label = f"winkel t1-1 q{i + 1} {q['kind']} {n} euro"
        if not page.is_disabled("#wk-pay"):
            problems.append(f"{label}: Betalen works with nothing on the counter")
        if page.locator("#wk-pips .wk-pip").count() != n:
            problems.append(f"{label}: {page.locator('#wk-pips .wk-pip').count()} dots for {n} euro")
        if i == 0:
            if n < 2:
                problems.append(f"{label}: the first question asks only 1 euro, no too-few try possible")
            # the shopkeeper greets and says the price, next to its bubble, and nothing is said aloud
            item = page.evaluate(f"window.__bubbels.winkel.t('winkel.a.{q['items'][0]['id']}')")
            want = f"Goedemorgen! {item[0].upper()}{item[1:]}, dat is € {n}."
            if wk_say(page) != want:
                problems.append(f"{label}: the greeting says {wk_say(page)!r}, expected {want!r}")
            if not page.is_visible("#wk-keeper svg") or not page.is_visible(".wk-bubble"):
                problems.append(f"{label}: no shopkeeper or bubble")
            page.screenshot(path=str(SHOTS / "winkel-greet-390x844.png"))
            # too few first: the missing euro as a ghost, the line says how much, counted once
            wk_lay_taps(page, [100] * (n - 1))
            wk_tap(page, "#wk-pay")
            page.wait_for_timeout(120)
            st = wk_state(page)
            ghosts = page.locator("#wk-laid .wk-ghost").count()
            if not st["fb"] or st["fb"]["why"] != "short" or st["mistakes"] != 1 or ghosts != 1 or len(st["laid"]) != n - 1:
                problems.append(f"{label}: after too few fb={st['fb']} mistakes={st['mistakes']} ghosts={ghosts} laid={st['laid']}")
            if wk_say(page) != "Nog € 1, alsjeblieft.":
                problems.append(f"{label}: the shopkeeper after too few says {wk_say(page)!r}")
            page.screenshot(path=str(SHOTS / "winkel-short-390x844.png"))
            page.locator("#wk-pay").dispatch_event("click")  # a second tap on the same counter
            page.wait_for_timeout(80)
            if wk_state(page)["tries"] != 1:
                problems.append(f"{label}: a second tap on Betalen counted again ({wk_state(page)['tries']} tries)")
            did["short"] = True
            wk_lay_taps(page, [100])
            if wk_say(page) != want[len("Goedemorgen! "):]:
                problems.append(f"{label}: after a coin more the shopkeeper says {wk_say(page)!r}, not the price again")
        elif not did["dragLay"]:
            # one laid by a real drag onto the counter, one taken back by dragging it off
            wk_drag(page, "#wk-wallet .wk-stack[data-d='100']", "#wk-counter")
            if len(wk_state(page)["laid"]) != 1:
                problems.append(f"{label}: a drag onto the counter laid {wk_state(page)['laid']}")
            did["dragLay"] = True
            wk_drag(page, "#wk-laid button.wk-piece >> nth=0", "#wk-wallet")
            if wk_state(page)["laid"]:
                problems.append(f"{label}: a drag off the counter left {wk_state(page)['laid']}")
            did["dragBack"] = True
            # the same by a finger (touch events), and a drop back on the coin's own button does nothing
            cdp = ctx.new_cdp_session(page)
            wk_finger(page, cdp, "#wk-wallet .wk-stack[data-d='100']", "#wk-wallet .wk-stack[data-d='100']")
            if wk_state(page)["laid"]:
                problems.append(f"{label}: a finger drag dropped on its own purse coin laid {wk_state(page)['laid']}")
            wk_finger(page, cdp, "#wk-wallet .wk-stack[data-d='100']", "#wk-counter")
            if wk_state(page)["laid"] != [100]:
                problems.append(f"{label}: a finger drag onto the counter laid {wk_state(page)['laid']}")
            wk_finger(page, cdp, "#wk-laid button.wk-piece >> nth=0", "#wk-laid button.wk-piece >> nth=0")
            if wk_state(page)["laid"] != [100]:
                problems.append(f"{label}: a finger drag dropped on its own counter coin left {wk_state(page)['laid']}")
            wk_finger(page, cdp, "#wk-laid button.wk-piece >> nth=0", "#wk-wallet")
            if wk_state(page)["laid"]:
                problems.append(f"{label}: a finger drag off the counter left {wk_state(page)['laid']}")
            if page.locator(".wk-drag").count():
                problems.append(f"{label}: a dragged coin was left on screen")
            did["finger"] = True
            wk_lay_taps(page, [100] * n)
        else:
            # one too many, then a tap on the counter takes it back (before paying: not a mistake)
            wk_lay_taps(page, [100] * (n + 1))
            if page.locator("#wk-pips .wk-pip.over").count() != 1:
                problems.append(f"{label}: one euro too many shows {page.locator('#wk-pips .wk-pip.over').count()} extra dots")
            if not did["tapBack"]:
                wk_tap(page, f"#wk-laid button.wk-piece >> nth={n}")
                did["tapBack"] = True
            else:
                page.locator("#wk-laid button.wk-piece").first.tap()
            if len(wk_state(page)["laid"]) != n:
                problems.append(f"{label}: a tap on the counter did not take a coin back ({wk_state(page)['laid']})")
        if page.locator("#wk-pips .wk-pip.on").count() != n:
            problems.append(f"{label}: {page.locator('#wk-pips .wk-pip.on').count()} dots filled with {n} euro laid")
        if i == 1:
            page.screenshot(path=str(SHOTS / "winkel-t1-pay-390x844.png"))
        wk_tap(page, "#wk-pay")
        page.wait_for_timeout(80)
        if i < 5:
            name = page.evaluate(f"window.__bubbels.winkel.t('winkel.item.{q['items'][0]['id']}')")
            if not wk_say(page).startswith("Dank je wel! ") or name not in wk_say(page):
                problems.append(f"{label}: paying right says {wk_say(page)!r}")
            if page.locator("#wk-goods .wk-good.sold .wk-bag").count() != 1 or "happy" not in (page.get_attribute("#wk-keeper", "class") or ""):
                problems.append(f"{label}: paid, but the thing is not in the bag or the shopkeeper is not happy")
            if i == 1:
                page.wait_for_timeout(900)  # the bag has landed
                page.screenshot(path=str(SHOTS / "winkel-paid-390x844.png"))
        wk_next(page, i, problems, label)
    if not all(did.values()):
        problems.append(f"winkel: round t1-1 did not cover every way: {did}")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    page.screenshot(path=str(SHOTS / "winkel-win-390x844.png"))
    if page.inner_text("#ov-title").strip() != "Goed gedaan!" or page.evaluate("window.__bubbels.winkel.stars()").get("t1-1") != 2:
        problems.append(f"winkel: t1-1 with one mistake ended {page.inner_text('#ov-title')!r}, stars {page.evaluate('window.__bubbels.winkel.stars()')}")
    if card_buttons(page) != ["Volgende ronde", "Nog een keer", "Rondes"]:
        problems.append(f"winkel: the end card offers {card_buttons(page)}")

    # the next round; the Android back button halfway and "keep playing" with the counter kept
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(200)
    st = wk_state(page)
    if st["roundId"] != "t1-2" or st["i"] != 0:
        problems.append(f"winkel: Volgende ronde started {st['roundId']}")
    wk_pay_hook(page, 0, problems, "winkel t1-2")
    wk_lay_taps(page, [100])
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    if where(page) != ["winkel-menu", False] or not page.is_visible("#winkel-continue") or page.inner_text("#winkel-continue").strip() != "Verder spelen":
        problems.append(f"winkel: back from a round went to {where(page)} without Verder spelen")
    page.locator("#winkel-continue").tap()
    page.wait_for_timeout(150)
    st2 = wk_state(page)
    if where(page) != ["winkel", False] or st2["i"] != 1 or st2["roundId"] != "t1-2" or st2["laid"] != [100]:
        problems.append(f"winkel: Verder spelen opened {where(page)} at question {st2['i'] + 1} with {st2['laid']}")
    # two wrong tries, then away in the pause before the shop shows the way: "keep playing" still shows it
    n = st2["q"]["target"] // 100
    for _ in range(n + 1 - len(st2["laid"])):
        page.evaluate("window.__bubbels.winkel.lay(100)")
    page.evaluate("window.__bubbels.winkel.pay()")  # one too many
    if wk_say(page) != "Dat is € 1 te veel. Pak die maar terug." or page.locator("#wk-laid button.wk-piece.over").count() != 1:
        problems.append(f"winkel t1-2: one euro too many says {wk_say(page)!r}")
    page.screenshot(path=str(SHOTS / "winkel-over-390x844.png"))
    if n >= 2:
        page.evaluate("window.__bubbels.winkel.take(0)")
        page.evaluate("window.__bubbels.winkel.take(0)")  # one too few
    else:
        page.evaluate("window.__bubbels.winkel.lay(100)")  # two too many
    page.evaluate("window.__bubbels.winkel.pay()")
    st3 = wk_state(page)
    if st3["tries"] != 2 or not st3["waiting"] or st3["shown"]:
        problems.append(f"winkel: two wrong tries gave tries={st3['tries']} waiting={st3['waiting']} shown={st3['shown']}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(1800)  # longer than the pause: nothing happens while away
    if wk_state(page)["shown"] or wk_state(page)["i"] != 1:
        problems.append(f"winkel: the help went on while away ({wk_state(page)})")
    page.locator("#winkel-continue").tap()
    st4 = wk_poll(page, lambda x: x["shown"] or x["i"] != 1, "winkel: Verder spelen after two tries", problems)
    if not st4["shown"] or st4["i"] != 1 or sorted(st4["laid"]) != sorted(st4["q"]["solution"]):
        problems.append(f"winkel: Verder spelen after two tries skipped the help ({st4})")
    elif wk_say(page) != "Kijk, zo kun je betalen.":
        problems.append(f"winkel: the help says {page.inner_text('#wk-say')!r}")
    wk_next(page, 1, problems, "winkel t1-2 help")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    page.evaluate("window.__bubbels.back()")  # the menu goes home
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"winkel: back from the menu went to {where(page)}")

    # the end of the free part: "Meer rondes" offers only OK on the web, and lands on the menu
    page.locator("#tile-winkel").click()
    page.evaluate("window.__bubbels.winkel.start('t1-3')")
    page.wait_for_timeout(150)
    swapped = overswapped = False
    for i in range(6):
        q = wk_state(page)["q"]
        if swapped and not overswapped and q["kind"] == "twos" and q["target"] in (300, 500):
            # too much that no coin on the counter makes (€ 3 paid 2 + 2): pay it exactly, one € 2
            # marked to take back and a € 1 ghost
            wk_lay_taps(page, [200] * (q["target"] // 200 + 1))
            wk_tap(page, "#wk-pay")
            page.wait_for_timeout(120)
            st = wk_state(page)
            if wk_say(page) != "Dat is € 1 te veel. Kun je het precies betalen?" or page.locator("#wk-laid button.wk-piece.over").count() != 1 or page.locator("#wk-laid .wk-ghost").count() != 1 or st["fb"]["ghosts"] != [100]:
                problems.append(f"winkel t1-3 q{i + 1}: € {q['target'] // 100} paid with € 2 coins only: fb={st['fb']} line={wk_say(page)!r}")
            page.screenshot(path=str(SHOTS / "winkel-overswap-390x844.png"))
            while page.locator("#wk-laid button.wk-piece").count():
                page.locator("#wk-laid button.wk-piece").first.tap()
            overswapped = True
        if not swapped and q["kind"] == "twos" and q["target"] in (300, 500):
            # too little that the purse cannot make (both 1 euros laid, an odd euro still missing):
            # one 1 euro marked to take back, 2 euro ghosts, and the shopkeeper says so
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(120)
            wk_lay_taps(page, [100, 100])
            wk_tap(page, "#wk-pay")
            page.wait_for_timeout(120)
            st = wk_state(page)
            line = wk_say(page)
            want = f"Nog € {q['target'] // 100 - 2}, alsjeblieft. Pak eerst € 1 terug en ruil."
            if not st["fb"] or len(st["fb"]["back"]) != 1 or page.locator("#wk-laid button.wk-piece.over").count() != 1 or page.locator("#wk-laid .wk-ghost").count() != q["target"] // 200 or line != want:
                problems.append(f"winkel t1-3 q{i + 1}: € {q['target'] // 100} with the 1 euro laid: fb={st['fb']} line={line!r}")
            page.screenshot(path=str(SHOTS / "winkel-swap-390x844.png"))
            wk_tap(page, "#wk-laid button.wk-piece.over")
            swapped = True
        wk_pay_hook(page, i, problems, "winkel t1-3")
    if not swapped or not overswapped:
        problems.append(f"winkel t1-3: no two twos questions of 3 and 5 euro (swap {swapped}, too much {overswapped})")
    if "laatste gratis" not in page.inner_text("#ov-text"):
        problems.append(f"winkel: the end of t1-3 says {page.inner_text('#ov-text')!r}")
    if web_offer_ok(page, "winkel t1-3", "winkel-menu", problems):
        if page.evaluate("window.__bubbels.winkel.stars()").get("t1-3") != 2:  # the swap was one mistake
            problems.append(f"winkel: t1-3 not saved ({page.evaluate('window.__bubbels.winkel.stars()')})")
    if page.locator("audio").count() or page.evaluate("typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking"):
        problems.append("winkel: something speaks")
    if errors:
        problems.append(f"winkel: page errors {errors[:3]}")
    if foreign:
        problems.append(f"winkel: requests outside the app {foreign[:3]}")
    ctx.close()


def winkel_full(browser, base, problems):
    """Winkeltje in the full version at 390x844: round t2-1 (6-7) paid exactly by real taps on the
    purse (notes too), 3 stars; in t2-3 the right amount with more pieces than needed says it can
    be done with fewer; an 8-10 change question by real taps on the till, counting up from the price
    (one coin too many first: it is marked, the line says how much, a tap on its pile takes it
    back); a budget question by real taps (a pair that costs too much first, then one that fits)."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(OWNED_APP)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.wait_for_function("window.__bubbels.full()", timeout=8000)
    page.locator("#tile-winkel").tap()
    page.wait_for_timeout(150)
    if page.locator("#winkel-menu .level-cell.locked").count() or page.locator("#winkel-menu .full-fold").count():
        problems.append("winkel full: something is still locked in the full version")
    page.locator("#winkel-menu .level-cell[data-round='t2-1']").tap()
    page.wait_for_timeout(200)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    for i in range(6):
        q = wk_state(page)["q"]
        label = f"winkel t2-1 q{i + 1} {q['target']}"
        wk_lay_taps(page, q["solution"])
        total = page.inner_text("#wk-total")
        want = f"€ {q['target'] // 100}" if q["target"] % 100 == 0 else f"€ {q['target'] // 100},{q['target'] % 100:02d}"
        if want not in total.replace(" ", " "):
            problems.append(f"{label}: the counter says {total!r}, expected {want}")
        if i == 0 or (any(d >= 500 for d in q["solution"]) and not (SHOTS / "winkel-pay-390x844.png").exists()):
            page.screenshot(path=str(SHOTS / "winkel-pay-390x844.png"))
        wk_tap(page, "#wk-pay")
        page.wait_for_timeout(60)
        if not wk_say(page).startswith("Dank je wel!") and i < 5:
            problems.append(f"{label}: paying exactly says {wk_say(page)!r}")
        wk_next(page, i, problems, label)
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    if page.evaluate("window.__bubbels.winkel.stars()").get("t2-1") != 3:
        problems.append(f"winkel: t2-1 paid exactly saved {page.evaluate('window.__bubbels.winkel.stars()')}")
    page.click("#ov-buttons button >> text=Rondes")
    page.wait_for_timeout(120)

    # as few as possible: the right amount with more pieces says so
    page.evaluate("window.__bubbels.winkel.start('t2-3')")
    page.wait_for_timeout(150)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    q = wk_state(page)["q"]
    if "Kun je betalen met zo min mogelijk munten en briefjes?" not in wk_say(page) or q["goal"] != "fewest":
        problems.append(f"winkel t2-3: the shopkeeper asks {wk_say(page)!r} for as few as possible")
    page.screenshot(path=str(SHOTS / "winkel-fewest-ask-390x844.png"))
    sol = list(q["solution"])
    more = None
    if 200 in sol and q["wallet"].get("100", 0) >= 2 + sol.count(100):
        more = [d for d in sol if d != 200] + [200] * (sol.count(200) - 1) + [100, 100]
    elif 1000 in sol:
        more = [d for d in sol if d != 1000] + [500, 500]
    if more:
        wk_lay_taps(page, more)
        wk_tap(page, "#wk-pay")
        page.wait_for_timeout(100)
        st = wk_state(page)
        if not st["fb"] or st["fb"]["why"] != "more" or wk_say(page) != "Het klopt! Kan het ook met minder munten en briefjes?":
            problems.append(f"winkel t2-3: {more} for {q['target']} said {page.inner_text('#wk-say')!r} ({st['fb']})")
        page.screenshot(path=str(SHOTS / "winkel-fewest-390x844.png"))
    else:
        problems.append(f"winkel t2-3: no way to pay {q['target']} with more pieces ({sol})")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)

    # change: count up from the price with coins from the till
    page.evaluate("window.__bubbels.winkel.start('t3-2')")
    page.wait_for_timeout(150)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    for i in range(6):
        q = wk_state(page)["q"]
        if q["kind"] == "change":
            break
        wk_pay_hook(page, i, problems, "winkel t3-2")
    label = f"winkel t3-2 change {q['paid']} - {q['price']}"
    if q["kind"] != "change":
        problems.append(f"{label}: no change question in t3-2")
    else:
        if page.inner_text("#wk-wallet-cap") != "De kassa" or page.inner_text("#wk-pay") != "Teruggeven":
            problems.append(f"{label}: the till says {page.inner_text('#wk-wallet-cap')!r}, the button {page.inner_text('#wk-pay')!r}")
        up = sorted(q["solution"])
        extra = next((d for d in (10, 20, 50, 5) if q["wallet"].get(str(d), 0) > up.count(d)), None)
        wk_lay_taps(page, up + [extra])
        wk_tap(page, "#wk-pay")
        page.wait_for_timeout(100)
        st = wk_state(page)
        over = page.locator(f"#wk-laid .wk-pile.over[data-d='{extra}']").count()
        if not st["fb"] or st["fb"]["why"] != "over" or st["fb"]["over"] != extra or "te veel" not in wk_say(page) or over != 1:
            problems.append(f"{label}: one {extra} cent too many: fb={st['fb']} over-pile={over} {page.inner_text('#wk-say')!r}")
        wk_tap(page, f"#wk-laid .wk-pile[data-d='{extra}']")
        st = wk_state(page)
        if sorted(st["laid"]) != up:
            problems.append(f"{label}: a tap on the {extra} pile left {st['laid']}")
        line = page.inner_text("#wk-upline").replace(" ", " ")
        steps = line.split(" → ")
        if len(steps) != len(up) + 1 or steps[0] != f"€ {q['price'] // 100},{q['price'] % 100:02d}" or steps[-1] != f"€ {q['paid'] // 100},00":
            problems.append(f"{label}: counting up says {line!r}")
        page.screenshot(path=str(SHOTS / "winkel-change-390x844.png"))
        wk_tap(page, "#wk-pay")
        page.wait_for_timeout(80)
        if wk_say(page) != "Dat klopt! Dit krijg je terug.":
            problems.append(f"{label}: the right change says {wk_say(page)!r}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)

    # a budget: two things that fit, by real taps
    page.evaluate("window.__bubbels.winkel.start('t3-3')")
    page.wait_for_timeout(150)
    for i in range(6):
        q = wk_state(page)["q"]
        if q["kind"] == "budget":
            break
        wk_pay_hook(page, i, problems, "winkel t3-3")
    label = "winkel t3-3 budget"
    items = q["items"]
    pairs = [(a, b) for a in range(4) for b in range(a + 1, 4)]
    bad = next(((a, b) for a, b in pairs if items[a]["price"] + items[b]["price"] > q["budget"]), None)
    if q["kind"] != "budget" or not bad:
        problems.append(f"{label}: no budget question with a pair that does not fit ({q})")
    else:
        for k in bad:
            wk_tap(page, f"#wk-goods .wk-good[data-k='{k}']")
        wk_tap(page, "#wk-pay")
        page.wait_for_timeout(100)
        st = wk_state(page)
        if not st["fb"] or st["fb"]["why"] != "over" or "te veel" not in wk_say(page):
            problems.append(f"{label}: a pair over the budget said {page.inner_text('#wk-say')!r} ({st['fb']})")
        page.screenshot(path=str(SHOTS / "winkel-budget-390x844.png"))
        for k in bad:
            wk_tap(page, f"#wk-goods .wk-good[data-k='{k}']")
        for k in q["best"]:
            wk_tap(page, f"#wk-goods .wk-good[data-k='{k}']")
        wk_tap(page, "#wk-pay")
        page.wait_for_timeout(80)
        if wk_say(page) != "Dank je wel! Veel plezier ermee!":
            problems.append(f"{label}: a pair that fits says {wk_say(page)!r}")
    if errors:
        problems.append(f"winkel full: page errors {errors[:3]}")
    ctx.close()


# the questions to check per layout: (round, kind, extra pieces laid to fill the counter)
WK_LAYOUT = (("t1-1", "count", "all"), ("t1-3", "twos", "all"), ("t2-3", "fewest", "all"), ("t3-2", "cents", "one-each"), ("t3-1", "two", "one-each"), ("t3-2", "change", "solution+1"), ("t3-3", "budget", "two"))


def wk_short_ghosts(page, w, h, label, problems):
    """Pay too little with as many piles as can lie there (one of each coin, small first, up to just
    under the price) and check every ghost is on screen and in sight inside the counter."""
    st = wk_state(page)
    page.evaluate(f"window.__bubbels.winkel.show({st['i']})")
    q = st["q"]
    laid, s = [], 0
    for d in sorted(int(d) for d in q["wallet"]):
        if s + d < q["target"]:
            laid.append(d)
            s += d
    for d in laid:
        page.evaluate(f"window.__bubbels.winkel.lay({d})")
    page.evaluate("window.__bubbels.winkel.pay()")
    page.wait_for_timeout(80)
    fb = wk_state(page)["fb"]
    ghosts = page.locator("#wk-laid .wk-ghost")
    if not fb or fb["why"] != "short" or not ghosts.count():
        problems.append(f"{label}: {laid} for {q['target']} showed no ghosts ({fb})")
        return
    box = page.locator("#wk-laid").bounding_box()
    keeper = [page.locator(who).bounding_box() for who in ("#wk-keeper", ".wk-bubble")]
    for k in range(ghosts.count()):
        r = ghosts.nth(k).bounding_box()
        if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5 \
                or r["y"] < box["y"] - 0.5 or r["y"] + r["height"] > box["y"] + box["height"] + 0.5:
            problems.append(f"{label}: ghost {k} not in sight ({r}, counter {box})")
            continue
        for kb in keeper:
            if min(kb["x"] + kb["width"], r["x"] + r["width"]) - max(kb["x"], r["x"]) > 0.5 and min(kb["y"] + kb["height"], r["y"] + r["height"]) - max(kb["y"], r["y"]) > 0.5:
                problems.append(f"{label}: the shopkeeper or bubble covers ghost {k}")


def winkel_motion(browser, base, problems):
    """The shopkeeper bobs slowly when a payment is right, and stands still with reduced motion
    (the bag lands without moving too)."""
    for reduce in (False, True):
        ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, reduced_motion="reduce" if reduce else "no-preference")
        page = ctx.new_page()
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.evaluate("window.__bubbels.winkel.start('t1-1')")
        page.wait_for_timeout(150)
        if page.is_visible("#overlay"):
            page.click("#ov-buttons button")
            page.wait_for_timeout(100)
        for d in wk_state(page)["q"]["solution"]:
            page.evaluate(f"window.__bubbels.winkel.lay({d})")
        page.evaluate("window.__bubbels.winkel.pay()")
        page.wait_for_timeout(100)
        bob = page.locator("#wk-keeper svg").evaluate("e => getComputedStyle(e).animationName")
        bag = page.locator("#wk-goods .wk-bag").evaluate("e => getComputedStyle(e).animationName")
        happy = "happy" in (page.get_attribute("#wk-keeper", "class") or "")
        if not happy or (reduce and (bob != "none" or bag != "none")) or (not reduce and (bob != "wk-bob" or bag != "wk-bag")):
            problems.append(f"winkel motion (reduce={reduce}): happy={happy} bob={bob!r} bag={bag!r}")
        ctx.close()


def winkel_layouts(browser, base, problems):
    """Winkeltje (full version) at 320x568, 390x844 in English, 568x320, 844x390 and desktop for
    every kind of question with the counter as full as it gets (every coin of the youngest's purse,
    a pile of every coin and note at 8-10): every coin, note, pile, thing and button 48 px or more
    and on screen, no sideways scroll."""
    for w, h, english in ((320, 568, False), (320, 568, True), (390, 844, True), (568, 320, False), (844, 390, False), (1280, 800, False)):
        mobile = w < 1000
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        if english and page.inner_text("#tile-winkel .tile-name").strip() != "Little Shop":
            problems.append(f"winkel {w}x{h}: the English tile says {page.inner_text('#tile-winkel .tile-name')!r}")
        for rid, kind, fill in WK_LAYOUT:
            label = f"winkel {w}x{h}{' en' if english else ''} {rid} {kind}"
            page.evaluate(f"window.__bubbels.winkel.start('{rid}')")
            page.wait_for_timeout(150)
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(120)
            # find the question of this kind in the round
            idx = None
            for k in range(6):
                page.evaluate(f"window.__bubbels.winkel.show({k})")
                if wk_state(page)["q"]["kind"] == kind:
                    idx = k
                    break
            if idx is None:
                problems.append(f"{label}: no such question")
                continue
            q = wk_state(page)["q"]
            if fill == "all":
                for d, n in q["wallet"].items():
                    for _ in range(n):
                        page.evaluate(f"window.__bubbels.winkel.lay({d})")
            elif fill == "one-each":
                for d in q["wallet"]:
                    page.evaluate(f"window.__bubbels.winkel.lay({d})")
            elif fill == "solution+1":
                for d in sorted(q["solution"]) + [next(d for d in (10, 20, 50, 5) if q["wallet"].get(str(d), 0) > q["solution"].count(d))]:
                    page.evaluate(f"window.__bubbels.winkel.lay({d})")
            else:
                for k in q["best"]:
                    page.evaluate(f"window.__bubbels.winkel.pick({k})")
            page.wait_for_timeout(80)
            targets = ["#winkel-back", "#wk-pay"]
            targets += [f"#wk-wallet .wk-stack >> nth={k}" for k in range(page.locator("#wk-wallet button.wk-stack").count())]
            targets += [f"#wk-laid button >> nth={k}" for k in range(page.locator("#wk-laid button").count())]
            targets += [f"#wk-goods button >> nth={k}" for k in range(page.locator("#wk-goods button").count())]
            shown = ["#wk-shop", "#wk-counter", "#wk-wallet", "#wk-say", "#wk-dots", "#wk-keeper", ".wk-bubble"]
            for sel in targets + shown:
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"{label}: {sel} not on screen ({r})")
                elif sel in targets and (r["width"] < 47.5 or r["height"] < 47.5):
                    problems.append(f"{label}: {sel} only {r['width']:.0f}x{r['height']:.0f} px")
            # nothing overlaps: every button's centre hits that button
            for sel in targets:
                hit = page.locator(sel).evaluate("e => { const r = e.getBoundingClientRect(); const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!h && (h === e || e.contains(h)); }")
                if not hit:
                    problems.append(f"{label}: {sel} is covered")
            # the shopkeeper and its bubble cover no coin, note, thing or button, nor each other
            boxes = {sel: page.locator(sel).bounding_box() for sel in targets + ["#wk-laid .wk-ghost >> nth=0"] if page.locator(sel).count()}
            for who in ("#wk-keeper", ".wk-bubble"):
                k = page.locator(who).bounding_box()
                for sel, r in boxes.items():
                    if r and k and min(k["x"] + k["width"], r["x"] + r["width"]) - max(k["x"], r["x"]) > 0.5 and min(k["y"] + k["height"], r["y"] + r["height"]) - max(k["y"], r["y"]) > 0.5:
                        problems.append(f"{label}: {who} overlaps {sel}")
            kb, bb = page.locator("#wk-keeper").bounding_box(), page.locator(".wk-bubble").bounding_box()
            if bb["x"] + bb["width"] > kb["x"] + 0.5:
                problems.append(f"{label}: the bubble runs into the shopkeeper")
            if page.locator("#wk-say").evaluate("e => e.scrollWidth > e.clientWidth + 1 || e.closest('.wk-bubble').scrollHeight > e.closest('.wk-bubble').clientHeight + 1"):
                problems.append(f"{label}: the shopkeeper's line does not fit its bubble")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label}: the page scrolls sideways")
            for sel in ("#wk-sum", "#wk-total", ".wk-tag", "#wk-pay"):
                if page.locator(sel).count() and page.locator(sel).first.is_visible() and page.locator(sel).first.evaluate("e => e.scrollWidth > e.clientWidth + 1"):
                    problems.append(f"{label}: {sel} does not fit")
            if english and page.inner_text("#wk-sub") != "Little Shop":
                problems.append(f"{label}: English title {page.inner_text('#wk-sub')!r}")
            if english and kind in ("cents", "change") and "." not in page.inner_text("#wk-goods"):
                problems.append(f"{label}: English prices {page.inner_text('#wk-goods')!r}")
            page.screenshot(path=str(SHOTS / f"winkel-layout-{kind}-{w}x{h}{'-en' if english else ''}.png"))
            if kind != "budget":
                wk_short_ghosts(page, w, h, f"{label} short", problems)
                page.screenshot(path=str(SHOTS / f"winkel-layout-{kind}-short-{w}x{h}{'-en' if english else ''}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(80)
        if errors:
            problems.append(f"winkel {w}x{h}: page errors {errors[:2]}")
        ctx.close()


def winkel_csp(browser, base, problems):
    """Winkeltje under the real CSP (no bypass): a 3-5 question paid by real taps and a real drag
    (the dragged coin is moved through el.style, never an inline style), without a single violation."""
    ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("document.addEventListener('securitypolicyviolation', (e) => (window.__csp = window.__csp || []).push(`${e.violatedDirective} ${e.blockedURI} ${e.sample || ''}`.trim()))")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.locator("#tile-winkel").tap()
    page.wait_for_timeout(150)
    page.locator("#winkel-menu .level-cell[data-round='t1-1']").tap()
    page.wait_for_timeout(200)
    if page.is_visible("#overlay"):
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    for i in range(2):
        q = wk_state(page)["q"]
        n = q["target"] // 100
        wk_drag(page, "#wk-wallet .wk-stack[data-d='100']", "#wk-counter")
        wk_lay_taps(page, [100] * (n - 1))
        if len(wk_state(page)["laid"]) != n:
            problems.append(f"winkel csp q{i + 1}: laid {wk_state(page)['laid']} for {n} euro")
        if i == 0:
            page.screenshot(path=str(SHOTS / "winkel-csp-390x844.png"))
        wk_tap(page, "#wk-pay")
        wk_next(page, i, problems, "winkel csp")
    csp = page.evaluate("window.__csp || []")
    if csp:
        problems.append(f"winkel csp: the CSP blocked {csp[:3]}")
    if errors:
        problems.append(f"winkel csp: page errors {errors[:3]}")
    ctx.close()


def vz_state(page):
    return page.evaluate("window.__bubbels.verstop.state()")


def vz_tap(page, i):
    """A real tap on spot i, in the middle of its button (which must be on screen)."""
    page.locator(f"#vz-spots .vz-spot[data-i='{i}']").tap()


VZ_CLUES_JS = """() => [...document.querySelectorAll('#vz-spots .vz-spot')].map(b => {
  const c = b.querySelector('.vz-clue'), k = c && c.querySelector('.vz-peek');
  const cs = k && getComputedStyle(k), cc = c && getComputedStyle(c);
  const r = b.getBoundingClientRect(), q = k && k.getBoundingClientRect();
  return { i: Number(b.dataset.i), clue: !!c, n: b.querySelectorAll('.vz-clue').length,
    animal: c ? c.dataset.animal : null, feature: c ? (c.dataset.feature || null) : null, show: c ? c.dataset.show : null,
    seen: !!c && cc.visibility === 'visible' && Number(cs.opacity) > 0.9, vis: cc ? cc.visibility : null,
    anim: cs ? cs.animationName : null, opacity: cs ? Number(cs.opacity) : null, transform: cs ? cs.transform : null,
    inside: !!q && q.left >= r.left - 1 && q.right <= r.right + 1 && q.top >= r.top - 1 && q.bottom <= r.bottom + 1,
    box: q ? [q.left - r.left, q.top - r.top, q.right - r.right, q.bottom - r.bottom].map(v => Math.round(v)) : null };
})"""


def vz_clues(page):
    """Each spot's hint as drawn: is there one, whose, how it shows, is it seen now, does it move."""
    return page.evaluate(VZ_CLUES_JS)


def vz_check_clues(page, st, label, problems):
    """The hint on the hidden animals' spots only (in tier 3 the look-alikes too, each with its own
    feature), each drawn inside its own spot's button, none on a friend's spot."""
    tier = st["tier"]
    for c, s in zip(vz_clues(page), st["spots"]):
        who = s["who"]
        want = who["kind"] == "animal"
        if c["clue"] != want or c["n"] > 1:
            problems.append(f"{label}: spot {c['i']} ({who['id']}) has {c['n']} hints")
            continue
        if not want:
            continue
        if c["animal"] != who["id"] or c["feature"] != (who.get("feature") or None):
            problems.append(f"{label}: spot {c['i']} hides the {who['id']} {who.get('feature')} but hints {c['animal']} {c['feature']}")
        if c["show"] != {"t1": "always", "t2": "sometimes", "t3": "rarely"}[tier]:
            problems.append(f"{label}: spot {c['i']} hints {c['show']} in {tier}")
        if not c["inside"]:
            problems.append(f"{label}: the hint of spot {c['i']} leaves its button (left, top, right, bottom past it: {c['box']})")


def vz_spots_fit(page, w, h, label, problems):
    """Every spot on screen, 64 px or more and none overlapping; the animal to find on screen."""
    boxes = page.eval_on_selector_all("#vz-spots .vz-spot", "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })")
    for k, (x, y, bw, bh) in enumerate(boxes):
        if x < -0.5 or y < -0.5 or x + bw > w + 0.5 or y + bh > h + 0.5:
            problems.append(f"{label}: spot {k} not on screen ({x:.0f},{y:.0f} {bw:.0f}x{bh:.0f})")
        if bw < 63.5 or bh < 63.5:
            problems.append(f"{label}: spot {k} only {bw:.0f}x{bh:.0f} px")
    for a in range(len(boxes)):
        for b in range(a + 1, len(boxes)):
            A, B = boxes[a], boxes[b]
            if A[0] < B[0] + B[2] - 0.5 and B[0] < A[0] + A[2] - 0.5 and A[1] < B[1] + B[3] - 0.5 and B[1] < A[1] + A[3] - 0.5:
                problems.append(f"{label}: spots {a} and {b} overlap")
    for sel in ("#vz-ask-pics", "#vz-ask-text", "#verstop-back"):
        r = page.locator(sel).bounding_box()
        if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
            problems.append(f"{label}: {sel} not on screen ({r})")
    if page.evaluate("document.documentElement.scrollWidth") > w:
        problems.append(f"{label}: the page scrolls sideways")
    return min((b[2] for b in boxes), default=0)


def verstop_flow(browser, base, problems):
    """Verstoppertje at 390x844 with real taps: the tile in Puzzels opens the menu, a locked place
    and a locked tier offer only OK on the web; round garden-t1-1 played to the end with two wrong
    spots first (each creature peeks out and waves, then the spot settles back ajar, counted once),
    then the hedgehog (found, it stays in sight); the stars saved by extra looks; the next round with
    back (the Android back button) and "keep playing"; the end of the free part offers only OK and
    lands on the menu with the save kept; no voice, nothing from outside."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    name = page.inner_text("#tile-verstop .tile-name").replace("\u00ad", "").replace("\n", " ").strip()
    if name != "Verstoppertje":
        problems.append(f"verstop: the tile says {name!r}")
    if page.evaluate("document.querySelector('#tile-verstop').closest('.tile-group').querySelector('.group-name').textContent") != "Puzzels":
        problems.append("verstop: the tile is not in the Puzzels section")
    page.locator("#tile-verstop").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "verstop-home-390x844.png"))
    page.locator("#tile-verstop").tap()
    page.wait_for_timeout(200)
    if where(page) != ["verstop-menu", False]:
        problems.append(f"verstop: the tile opened {where(page)}")
    locked = page.locator("#verstop-menu .level-cell.locked:not(.random-btn)").count()
    if locked != 12:
        problems.append(f"verstop: {locked} rounds locked on the web in the garden, expected 12 (tiers 2 and 3)")
    if page.locator("#verstop-menu .vz-scene-btn .lock").count() != 3:
        problems.append("verstop: the forest, beach and farm are not locked on the web")
    page.screenshot(path=str(SHOTS / "verstop-menu-390x844.png"), full_page=True)
    for sel in ("#verstop-menu .vz-scene-btn[data-scene='beach']", "#verstop-menu .level-cell[data-round='garden-t2-1']", "#verstop-menu .random-btn"):
        choose(page, sel, tap=True)
        page.wait_for_timeout(150)
        if card_buttons(page) != ["Oké"]:
            problems.append(f"verstop: {sel} offers {card_buttons(page)}, not the web's OK")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
        if where(page) != ["verstop-menu", False] or vz_state(page):
            problems.append(f"verstop: after OK on {sel}: {where(page)}")

    # round garden-t1-1 by real taps: two wrong spots first
    choose(page, "#verstop-menu .level-cell[data-round='garden-t1-1']", tap=True)
    page.wait_for_timeout(250)
    if not page.is_visible("#overlay"):
        problems.append("verstop: no how-to card on the first round")
    else:
        page.screenshot(path=str(SHOTS / "verstop-how-390x844.png"))
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    st = vz_state(page)
    if page.inner_text("#vz-ask-text").strip() != "Zoek de egel!" or page.locator("#vz-ask-pics .vz-pic").count() != 1:
        problems.append(f"verstop: garden-t1-1 asks {page.inner_text('#vz-ask-text')!r}")
    n = len(st["spots"])
    if not 4 <= n <= 5:
        problems.append(f"verstop: garden-t1-1 has {n} spots")
    page.screenshot(path=str(SHOTS / "verstop-round-390x844.png"))
    target = next(i for i, s in enumerate(st["spots"]) if s["target"])
    # the hint: a bit of the hedgehog peeks out over its spot from the start, still; no other spot hints
    vz_check_clues(page, st, "verstop garden-t1-1", problems)
    cl = vz_clues(page)
    if [c["i"] for c in cl if c["seen"]] != [target] or cl[target]["anim"] != "none":
        problems.append(f"verstop: garden-t1-1 hints {[(c['i'], c['seen'], c['anim']) for c in cl]}, want only spot {target}, still")
    page.locator(f"#vz-spots .vz-spot[data-i='{target}']").screenshot(path=str(SHOTS / "verstop-hint-t1.png"))
    first_kind = st["spots"][target]["kind"]
    wrong = [i for i, s in enumerate(st["spots"]) if not s["target"]][:2]
    names = {"snail": "de slak", "ladybug": "het lieveheers\u00adbeestje", "mouse": "de muis", "frog": "de kikker", "bird": "het vogeltje", "bee": "de bij", "butterfly": "de vlinder", "mole": "de mol"}
    for k, i in enumerate(wrong):
        vz_tap(page, i)
        page.wait_for_timeout(650)
        cls = page.get_attribute(f"#vz-spots .vz-spot[data-i='{i}']", "class")
        who = st["spots"][i]["who"]["id"]
        if "open" not in cls or "wave" not in cls:
            problems.append(f"verstop: spot {i} did not open and wave ({cls})")
        op = page.evaluate(f"getComputedStyle(document.querySelector(\"#vz-spots .vz-spot[data-i='{i}'] .vz-who\")).opacity")
        if float(op) < 0.9:
            problems.append(f"verstop: the {who} behind spot {i} is not seen (opacity {op})")
        status = page.inner_text("#vz-status").replace("\u00ad", "")
        if status != f"Hoi van {names[who]}!".replace("\u00ad", ""):
            problems.append(f"verstop: spot {i} says {status!r}")
        if k == 0:
            page.screenshot(path=str(SHOTS / "verstop-wave-390x844.png"))
        st2 = vz_state(page)
        if st2["play"]["extra"] != k + 1 or st2["done"]:
            problems.append(f"verstop: after {k + 1} wrong spots extra={st2['play']['extra']} done={st2['done']}")
    page.wait_for_timeout(1500)
    for i in wrong:
        cls = page.get_attribute(f"#vz-spots .vz-spot[data-i='{i}']", "class")
        if "ajar" not in cls or "open" in cls:
            problems.append(f"verstop: spot {i} did not settle back ajar ({cls})")
    page.screenshot(path=str(SHOTS / "verstop-ajar-390x844.png"))
    vz_tap(page, wrong[0])  # a second look at the same spot: it waves again, nothing counted
    page.wait_for_timeout(100)
    if vz_state(page)["play"]["extra"] != 2:
        problems.append("verstop: a second look at a spot was counted")
    vz_tap(page, target)
    page.wait_for_timeout(500)
    cls = page.get_attribute(f"#vz-spots .vz-spot[data-i='{target}']", "class")
    if "found" not in cls or page.inner_text("#vz-status") != "Gevonden!":
        problems.append(f"verstop: the hedgehog was not found ({cls}, {page.inner_text('#vz-status')!r})")
    if any(c["seen"] for c in vz_clues(page)):
        problems.append("verstop: the hint still shows once the hedgehog is found")
    page.screenshot(path=str(SHOTS / "verstop-found-390x844.png"))
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    want = 3 if 2 <= (n - 1) // 2 else 2
    got = page.evaluate("window.__bubbels.verstop.stars()").get("garden-t1-1")
    title = page.inner_text("#ov-title").strip()
    if got != want or title != {3: "Super gezocht!", 2: "Goed gezocht!"}[want]:
        problems.append(f"verstop: garden-t1-1 with two extra looks of {n} spots: {got} stars saved, {title!r} (want {want})")
    op = page.evaluate(f"getComputedStyle(document.querySelector(\"#vz-spots .vz-spot[data-i='{target}'] .vz-who\")).opacity")
    if float(op) < 0.9:
        problems.append("verstop: the hedgehog did not stay in sight")
    page.screenshot(path=str(SHOTS / "verstop-win-390x844.png"))
    if card_buttons(page) != ["Volgende ronde", "Nog een keer", "Rondes"]:
        problems.append(f"verstop: the end card offers {card_buttons(page)}")

    # the next round; the Android back button halfway and "keep playing"
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(200)
    st = vz_state(page)
    if st["roundId"] != "garden-t1-2" or st["play"]["looked"] or st["done"]:
        problems.append(f"verstop: Volgende ronde started {st['roundId']}")
    # the animal moved on: not behind the same kind of spot as in the round before
    if next(s["kind"] for s in st["spots"] if s["target"]) == first_kind:
        problems.append(f"verstop: garden-t1-2 hides the animal behind the {first_kind} again")
    other = next(i for i, s in enumerate(st["spots"]) if not s["target"])
    vz_tap(page, other)
    page.wait_for_timeout(100)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    if where(page) != ["verstop-menu", False] or not page.is_visible("#verstop-continue") or page.inner_text("#verstop-continue").strip() != "Verder spelen":
        problems.append(f"verstop: back from a round went to {where(page)} without Verder spelen")
    page.locator("#verstop-continue").tap()
    page.wait_for_timeout(200)
    st2 = vz_state(page)
    cls = page.get_attribute(f"#vz-spots .vz-spot[data-i='{other}']", "class")
    if where(page) != ["verstop", False] or st2["roundId"] != "garden-t1-2" or st2["play"]["looked"] != [other] or "ajar" not in cls:
        problems.append(f"verstop: Verder spelen opened {where(page)} {st2['roundId']} looked {st2['play']['looked']} ({cls})")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    page.evaluate("window.__bubbels.back()")  # the menu goes home
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"verstop: back from the menu went to {where(page)}")

    # the end of the free part: "Meer rondes" offers only OK on the web, and lands on the menu
    page.locator("#tile-verstop").click()
    page.evaluate("window.__bubbels.verstop.start('garden-t1-6')")
    page.wait_for_timeout(150)
    st = vz_state(page)
    page.evaluate(f"window.__bubbels.verstop.tap({next(i for i, s in enumerate(st['spots']) if s['target'])})")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    if "laatste gratis" not in page.inner_text("#ov-text"):
        problems.append(f"verstop: the end of garden-t1-6 says {page.inner_text('#ov-text')!r}")
    if web_offer_ok(page, "verstop garden-t1-6", "verstop-menu", problems):
        if page.evaluate("window.__bubbels.verstop.stars()").get("garden-t1-6") != 3:
            problems.append(f"verstop: garden-t1-6 not saved ({page.evaluate('window.__bubbels.verstop.stars()')})")
    if page.locator("audio").count() or page.evaluate("typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking"):
        problems.append("verstop: something speaks")
    if errors:
        problems.append(f"verstop: page errors {errors[:3]}")
    if foreign:
        problems.append(f"verstop: requests outside the app {foreign[:3]}")
    ctx.close()


def verstop_layouts(browser, base, problems):
    """Verstoppertje on a small phone, an ordinary phone (in English), sideways and on desktop, with
    every tier in the full version (two animals, look-alikes and the memory question): every spot
    on screen, 64 px or more and none overlapping, the animal to find on screen, no sideways scroll;
    a tier 3 memory round played by real taps to the question and answered."""
    for w, h in ((320, 568), (390, 844), (568, 320), (844, 390), (1280, 800)):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = browser.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        smallest = 999
        for rid in ("garden-t1-1", "forest-t2-1", "beach-t3-2", "farm-t3-1"):
            label = f"verstop {w}x{h} {rid}"
            page.evaluate(f"window.__bubbels.verstop.start('{rid}')")
            page.wait_for_timeout(200)
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            st = vz_state(page)
            smallest = min(smallest, vz_spots_fit(page, w, h, label, problems))
            vz_check_clues(page, st, label, problems)
            if english and rid == "garden-t1-1" and page.inner_text("#vz-ask-text").strip() != "Find the hedgehog!":
                problems.append(f"{label}: English asks {page.inner_text('#vz-ask-text')!r}")
            if rid == "forest-t2-1" and page.locator("#vz-ask-pics .vz-pic").count() != 2:
                problems.append(f"{label}: two animals to find but {page.locator('#vz-ask-pics .vz-pic').count()} pictures")
            page.screenshot(path=str(SHOTS / f"verstop-{rid}-{w}x{h}.png"))
            if rid == "beach-t3-2":
                # a look-alike and a creature first, then the animal: every spot closes and asks where the creature was
                alike = next(i for i, s in enumerate(st["spots"]) if s["who"]["kind"] == "animal" and not s["target"])
                crit = next(i for i, s in enumerate(st["spots"]) if s["who"]["kind"] == "creature")
                target = next(i for i, s in enumerate(st["spots"]) if s["target"])
                for i in (alike, crit):
                    vz_tap(page, i) if mobile else page.locator(f"#vz-spots .vz-spot[data-i='{i}']").click()
                    page.wait_for_timeout(250)
                    if i == alike and ("but without a" if english else "maar zonder") not in page.inner_text("#vz-status"):
                        problems.append(f"{label}: a look-alike says {page.inner_text('#vz-status')!r}")
                page.locator(f"#vz-spots .vz-spot[data-i='{target}']").click()
                page.wait_for_function("window.__bubbels.verstop.state().play.phase === 'memory' && !window.__bubbels.verstop.state().waiting", timeout=5000)
                page.wait_for_timeout(500)
                shut = page.locator("#vz-spots .vz-spot.shut").count()
                if shut != len(st["spots"]) - 1:
                    problems.append(f"{label}: {shut} spots closed for the memory question")
                hid = [(c["i"], c["vis"]) for c in vz_clues(page) if c["clue"] and c["vis"] != "hidden"]
                if hid:
                    problems.append(f"{label}: hints not hidden in the memory question: {hid}")
                page.screenshot(path=str(SHOTS / f"verstop-memory-{w}x{h}.png"))
                ask = vz_state(page)["play"]["ask"]
                if ask != crit:
                    problems.append(f"{label}: the memory question asks spot {ask}, not {crit}")
                page.locator(f"#vz-spots .vz-spot[data-i='{ask}']").click()
                page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
                page.click("#ov-buttons button >> nth=-1")
                page.wait_for_timeout(150)
            else:
                page.evaluate("window.__bubbels.back()")
                page.wait_for_timeout(100)
        print(f"[verstop {w}x{h}] smallest spot {smallest:.0f} px")
        if errors:
            problems.append(f"verstop {w}x{h}: page errors {errors[:2]}")
        ctx.close()


# How a hint shows, read from verstop.css itself: the still transform (t1, and every hint with reduced
# motion) or the animation sought to its peak (t2, t3), on a stand-alone clue outside any spot.
VZ_PEEK_STATES_JS = """() => {
  const box = document.createElement('div');
  box.innerHTML = ['always', 'sometimes', 'rarely'].map(s => `<svg class="vz-svg" viewBox="0 0 100 100" width="10" height="10"><g class="vz-clue" data-show="${s}" data-beat="0"><g class="vz-peek"><rect width="1" height="1"/></g></g></svg>`).join('');
  document.body.appendChild(box);
  const out = {};
  for (const k of box.querySelectorAll('.vz-peek')) {
    const a = k.getAnimations()[0];
    if (a) {
      a.pause();
      a.effect.updateTiming({ delay: 0 });
      const peak = a.effect.getKeyframes().find(f => String(f.opacity) === '1');
      a.currentTime = peak.computedOffset * a.effect.getTiming().duration + 50;
    }
    const cs = getComputedStyle(k);
    out[k.parentNode.dataset.show] = { ty: new DOMMatrix(cs.transform).f, opacity: Number(cs.opacity), animated: !!a };
  }
  box.remove();
  return out;
}"""

# Every animal over every kind of spot, with every feature it may wear, drawn as the hint shows at
# `ty`: the pixels the hint adds to the spot (inside the spot's 100 x 100 box, and outside it, which
# must be none), and the pixels in its feature's colour. A spot is drawn 200 px wide.
VZ_HINT_PIXELS_JS = """async ({ states }) => {
  const A = await import('./games/verstop/art.js');
  const R = await import('./games/verstop/rules.js');
  const cv = document.createElement('canvas'); cv.width = 280; cv.height = 280;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  async function raw(svg, ty, away = false) {
    svg = svg.replace('viewBox="0 0 100 100"', 'viewBox="-20 -20 140 140" width="280" height="280" xmlns="http://www.w3.org/2000/svg"')
      .replace('<g class="vz-who">', '<g class="vz-who" opacity="0">')
      .replace('<g class="vz-peek">', `<g class="vz-peek" transform="translate(0 ${ty})"${away ? ' opacity="0"' : ''}>`);
    const img = new Image(); img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    await img.decode();
    cx.clearRect(0, 0, 280, 280); cx.drawImage(img, 0, 0);
    return cx.getImageData(0, 0, 280, 280).data;
  }
  const rgb = (h) => [1, 3, 5].map(k => parseInt(h.slice(k, k + 2), 16));
  const bare = {};
  const out = [];
  for (const st of states) {
    for (const kind of R.SPOT_KINDS) {
      const who = { kind: 'creature', id: 'frog' };
      bare[kind] = bare[kind] || await raw(A.spotSvg(kind, who, 1, null), 0);
      const b = bare[kind];
      for (const animal of R.ANIMAL_IDS) {
        for (const feature of st.features ? [null, ...R.featuresFor(animal)] : [null]) {
          const a = await raw(A.spotSvg(kind, who, 1, { animal, feature, show: st.show, beat: 0 }), st.ty);
          const col = feature && rgb(A.FEATURE_COLORS[feature]);
          let inside = 0, outside = 0, feat = 0;
          for (let i = 0; i < a.length; i += 4) {
            const d = Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) + Math.abs(a[i + 3] - b[i + 3]);
            if (d <= 60) continue;
            const x = (i / 4) % 280, y = Math.floor(i / 4 / 280);
            if (x >= 40 && x < 240 && y >= 40 && y < 240) inside++; else outside++;
            if (col && a[i + 3] > 200 && Math.abs(a[i] - col[0]) + Math.abs(a[i + 1] - col[1]) + Math.abs(a[i + 2] - col[2]) < 40) feat++;
          }
          out.push({ state: st.name, kind, animal, feature, inside, outside, feat });
        }
      }
    }
  }
  // between two peeks (slid away, opacity 0) a spot with a hint must look exactly like one without
  const leaks = [];
  for (const kind of R.SPOT_KINDS) {
    const who = { kind: 'creature', id: 'frog' };
    for (const animal of R.ANIMAL_IDS) {
      for (const feature of [null, ...R.featuresFor(animal)]) {
        const a = await raw(A.spotSvg(kind, who, 1, { animal, feature, show: 'sometimes', beat: 0 }), 24, true);
        let n = 0;
        for (let i = 0; i < a.length; i++) if (a[i] !== bare[kind][i]) n++;
        leaks.push({ kind, animal, feature, differ: n });
      }
    }
  }
  return { rows: out, leaks };
}"""

# The least a hint must add to a spot drawn 200 px wide (VZ_HINT_PIXELS_JS), per tier: t1 a clear bit
# of the animal, t2 its head at the peek, t3 less but never nothing; a feature's glimpse in t3.
VZ_HINT_MIN = {"t1": 400, "t2": 600, "t3": 200}
VZ_FEATURE_MIN = 150


def vz_hint_pixels(browser, base, reduce):
    """The pixel matrix of every hint as verstop.css shows it, and the spots with a hint slid away (see VZ_HINT_PIXELS_JS)."""
    ctx = browser.new_context(bypass_csp=True, viewport={"width": 400, "height": 400}, reduced_motion="reduce" if reduce else "no-preference")
    page = ctx.new_page()
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    css = page.evaluate(VZ_PEEK_STATES_JS)
    states = [{"name": f"{tier}{'-reduced' if reduce else ''}", "tier": tier, "show": show, "ty": css[show]["ty"], "features": tier == "t3", "css": css[show]}
              for tier, show in (("t1", "always"), ("t2", "sometimes"), ("t3", "rarely"))]
    res = page.evaluate(VZ_HINT_PIXELS_JS, {"states": states})
    ctx.close()
    return states, res["rows"], res["leaks"]


def verstop_hint_pixels(browser, base, problems):
    """Every hint is on screen, by pixels: every animal over every kind of spot with every feature it
    may wear, still (t1), at the peak of its peek (t2, t3) and with reduced motion, adds at least
    VZ_HINT_MIN pixels to its spot and none outside it, and in t3 at least VZ_FEATURE_MIN pixels in
    its feature's colour; and between two peeks (slid away, opacity 0) a spot with a hint draws exactly
    the same pixels as one without, for every kind of spot. The numbers go to
    shots/verstop-hint-pixels.json."""
    report = []
    for reduce in (False, True):
        states, rows, leaks = vz_hint_pixels(browser, base, reduce)
        if not reduce:
            for r in leaks:
                if r["differ"]:
                    problems.append(f"verstop hint pixels: the {r['kind']} with a {r['animal']} {r['feature'] or ''} hint slid away differs from one without in {r['differ']} values (it gives the spot away)")
        for st in states:
            if st["css"]["opacity"] < 0.99:
                problems.append(f"verstop hint pixels {st['name']}: the hint is not opaque at its peak ({st['css']})")
            if reduce and st["css"]["animated"]:
                problems.append(f"verstop hint pixels {st['name']}: the hint still moves with reduced motion")
        tier_of = {st["name"]: st["tier"] for st in states}
        for r in rows:
            tag = f"verstop hint pixels {r['state']} {r['animal']} {r['feature'] or ''} behind the {r['kind']}"
            if r["inside"] < VZ_HINT_MIN[tier_of[r["state"]]]:
                problems.append(f"{tag}: only {r['inside']} px of the hint in sight (want {VZ_HINT_MIN[tier_of[r['state']]]})")
            if r["outside"]:
                problems.append(f"{tag}: {r['outside']} px drawn outside the spot")
            if r["feature"] and r["feat"] < VZ_FEATURE_MIN:
                problems.append(f"{tag}: only {r['feat']} px of the {r['feature']} in sight (want {VZ_FEATURE_MIN})")
        report.append({"states": states, "rows": rows})
        worst = min(rows, key=lambda r: r["inside"] / VZ_HINT_MIN[tier_of[r["state"]]])
        feats = [r for r in rows if r["feature"]]
        wf = min(feats, key=lambda r: r["feat"]) if feats else None
        print(f"[verstop hint pixels{' reduced' if reduce else ''}] {len(rows)} hints, faintest {worst['inside']} px ({worst['state']} {worst['animal']} {worst['kind']})"
              + (f", faintest feature {wf['feat']} px ({wf['state']} {wf['animal']} {wf['feature']} {wf['kind']})" if wf else ""))
    (SHOTS / "verstop-hint-pixels.json").write_text(json.dumps(report))


def verstop_hints(browser, base, problems):
    """Verstoppertje's hints, by tier, at 390x844 and 844x390: t1 a bit of the animal from the start,
    still; t2 each animal now and then (it moves, and is gone in between: watched over 10 s, each
    clue spot is seen and unseen, a friend's spot never), t3 rarely, the look-alikes too, each with
    its own feature; with prefers-reduced-motion every hint is still and in sight. Gone (computed
    visibility hidden, not just between peeks) on a found spot while the other animal's goes on, and
    on an opened look-alike. Screenshots of every tier in shots/verstop-hint-*."""
    for w, h in ((390, 844), (844, 390)):
        for reduce in (False, True):
            tag = f"verstop hints {w}x{h}{' reduced motion' if reduce else ''}"
            ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion="reduce" if reduce else "no-preference")
            ctx.add_init_script(OWNED_APP)
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base + "/index.html?test")
            page.wait_for_selector("html[data-ready='1']")
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
            for rid in ("garden-t1-1", "forest-t2-1", "beach-t3-1"):
                label = f"{tag} {rid}"
                page.evaluate(f"window.__bubbels.verstop.start('{rid}')")
                page.wait_for_timeout(150)
                if page.is_visible("#overlay"):
                    page.click("#ov-buttons button")
                st = vz_state(page)
                vz_check_clues(page, st, label, problems)
                hinted = [i for i, s in enumerate(st["spots"]) if s["who"]["kind"] == "animal"]
                seen, unseen, shot = set(), set(), False
                for k in range(1 if rid == "garden-t1-1" or reduce else 28):
                    if k:
                        page.wait_for_timeout(500)
                    cl = vz_clues(page)
                    for c in cl:
                        if c["seen"] and c["i"] not in hinted:
                            problems.append(f"{label}: a hint seen on spot {c['i']}, a friend's")
                    now = {c["i"] for c in cl if c["seen"]}
                    seen |= now
                    unseen |= {i for i in hinted if i not in now}
                    if reduce or rid == "garden-t1-1":
                        for c in cl:
                            if c["clue"] and (c["anim"] != "none" or not c["seen"]):
                                problems.append(f"{label}: the hint of spot {c['i']} is not still and in sight ({c['anim']}, seen {c['seen']})")
                    if now and not shot:
                        page.screenshot(path=str(SHOTS / f"verstop-hint-{rid}-{w}x{h}{'-reduced' if reduce else ''}.png"))
                        shot = True
                    if not reduce and rid != "garden-t1-1":
                        for c in cl:
                            if c["clue"] and c["anim"] not in ("vz-peek-some", "vz-peek-rare"):
                                problems.append(f"{label}: the hint of spot {c['i']} does not come and go ({c['anim']})")
                if seen != set(hinted):
                    problems.append(f"{label}: hints seen on {sorted(seen)}, want {hinted}")
                if not reduce and rid != "garden-t1-1" and unseen != set(hinted):
                    problems.append(f"{label}: hints never gone on {sorted(set(hinted) - unseen)}")
                if not shot:
                    page.screenshot(path=str(SHOTS / f"verstop-hint-{rid}-{w}x{h}{'-reduced' if reduce else ''}.png"))
                if rid == "forest-t2-1":
                    # one animal found: its hint is gone (hidden, not just between two peeks), the other's goes on
                    first, other = hinted
                    vz_tap(page, first)
                    page.wait_for_timeout(300)
                    cl = vz_clues(page)
                    if cl[first]["vis"] != "hidden":
                        problems.append(f"{label}: the hint of the found spot {first} is {cl[first]['vis']}, not hidden")
                    if cl[other]["vis"] != "visible" or cl[other]["anim"] != ("none" if reduce else "vz-peek-some"):
                        problems.append(f"{label}: the other animal's hint after the first find: {cl[other]['vis']} {cl[other]['anim']}")
                if rid == "beach-t3-1":
                    # a look-alike opened: its hint is hidden while it waves and once it is ajar
                    alike = next(i for i, s in enumerate(st["spots"]) if s["who"]["kind"] == "animal" and not s["target"])
                    vz_tap(page, alike)
                    for when, ms in (("waving", 300), ("ajar", 1700)):
                        page.wait_for_timeout(ms)
                        v = vz_clues(page)[alike]["vis"]
                        if v != "hidden":
                            problems.append(f"{label}: the hint of the opened look-alike (spot {alike}, {when}) is {v}")
                page.evaluate("window.__bubbels.back()")
                page.wait_for_timeout(100)
            if errors:
                problems.append(f"{tag}: page errors {errors[:2]}")
            ctx.close()


def km_state(page):
    return page.evaluate("window.__bubbels.kaart.state()")


def km_target(page, rid):
    return page.evaluate(f"window.__bubbels.kaart.target('{rid}')")


def km_chip(page, rid):
    box = page.locator(f"#km-tray .km-chip[data-id='{rid}']").bounding_box()
    return {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] * 0.35}


def km_drag(page, a, b, steps=10):
    """A real mouse drag from a to b (page px)."""
    page.mouse.move(a["x"], a["y"])
    page.mouse.down()
    for k in range(1, steps + 1):
        page.mouse.move(a["x"] + (b["x"] - a["x"]) * k / steps, a["y"] + (b["y"] - a["y"]) * k / steps)
    page.mouse.up()
    page.wait_for_timeout(60)


def km_touch_drag(cdp, a, b, steps=10):
    """A real finger drag (touch events) from a to b."""
    pi_touch(cdp, "touchStart", [{"x": a["x"], "y": a["y"]}])
    for k in range(1, steps + 1):
        pi_touch(cdp, "touchMove", [{"x": a["x"] + (b["x"] - a["x"]) * k / steps, "y": a["y"] + (b["y"] - a["y"]) * k / steps}])
    pi_touch(cdp, "touchEnd", [])


def km_context(browser, w, h, locale="nl-NL", owned=False):
    mobile = w < 1000
    ctx = browser.new_context(bypass_csp=True, locale=locale, viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
    if owned:
        ctx.add_init_script(OWNED_APP)
    return ctx


def km_open(page, base):
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")


def kaart_flow(browser, base, problems):
    """Kaartpuzzel at 390x844 in Dutch with real input: the tile in Leren opens the menu on the
    child's own country (Nederland on an nl-NL device), the other rounds of that map offer only OK
    on the web; round nl-t1-1 played to the end: one wrong drop on another province's place (a
    bounce, counted once, not placed), the pieces by mouse drags, one by a finger (drawn above the
    finger), one by tap-tap; 2 stars saved; the next round, back and "keep playing"; the end of the
    free part offers only OK; "Waar ligt...?" on the free continents with two wrong taps (the right
    one glows, no more mistakes after that); "Ander land" picks the United States (kept after a
    reload); an en-US device starts on the United States, en-GB on the United Kingdom, nl-BE and
    de-DE on no country at all. Nothing from outside, nothing spoken."""
    ctx = km_context(browser, 390, 844)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    km_open(page, base)
    name = page.inner_text("#tile-kaart .tile-name").strip()
    if name != "Kaartpuzzel":
        problems.append(f"kaart: the tile says {name!r}")
    if page.evaluate("document.querySelector('#tile-kaart').closest('.tile-group').querySelector('.group-name').textContent") != "Leren":
        problems.append("kaart: the tile is not in the Leren section")
    page.locator("#tile-kaart").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "kaart-home-390x844.png"))
    page.locator("#tile-kaart").tap()
    page.wait_for_selector("#kaart-tiers .level-cell")
    if where(page) != ["kaart-menu", False]:
        problems.append(f"kaart: the tile opened {where(page)}")
    packs = page.eval_on_selector_all("#kaart-menu .km-pack", "els => els.map(e => [e.textContent, e.getAttribute('aria-pressed')])")
    if packs != [["Werelddelen", "false"], ["Europa", "false"], ["Nederland", "true"], ["Ander land…", None]]:
        problems.append(f"kaart: the maps on an nl-NL device are {packs}")
    locked = page.locator("#kaart-menu .full-fold .level-cell.locked").count()
    if locked != 5:
        problems.append(f"kaart: {locked} rounds of Nederland locked on the web, expected 5 (tiers 2 and 3)")
    page.screenshot(path=str(SHOTS / "kaart-menu-390x844.png"), full_page=True)
    choose(page, "#kaart-menu .level-cell[data-round='nl-t2-1']", tap=True)
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"kaart: a locked round offers {card_buttons(page)}, not the web's OK")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if where(page) != ["kaart-menu", False] or km_state(page):
        problems.append(f"kaart: after OK on a locked round: {where(page)}")

    # round nl-t1-1 by real drags
    choose(page, "#kaart-tiers .level-cell[data-round='nl-t1-1']", tap=True)
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.screenshot(path=str(SHOTS / "kaart-how-390x844.png"))
    page.click("#ov-buttons button")
    page.wait_for_timeout(200)
    st = km_state(page)
    if st["kind"] != "puzzle" or not st["lines"] or len(st["items"]) != 6:
        problems.append(f"kaart: nl-t1-1 is {st['kind']} with {len(st['items'])} pieces")
    v = page.evaluate("window.__bubbels.kaart.view()")
    if v["max"] != 1:
        problems.append(f"kaart: the Dutch map offers the magnifier at 390 px ({v})")
    first = st["items"][0]
    other = st["items"][1]
    km_drag(page, km_chip(page, first), km_target(page, other))
    st = km_state(page)
    if st["placed"] or st["mistakes"] != 1 or st["tries"].get(first) != 1:
        problems.append(f"kaart: a drop of {first} on {other}'s place: placed {st['placed']}, mistakes {st['mistakes']}, tries {st['tries']}")
    if "nog eens" not in page.inner_text("#km-status"):
        problems.append(f"kaart: a wrong drop says {page.inner_text('#km-status')!r}")
    km_drag(page, km_chip(page, first), km_target(page, other))  # the same piece wrong again: still one mistake, now it glows
    st = km_state(page)
    if st["mistakes"] != 1 or st["glow"] != first:
        problems.append(f"kaart: a second wrong drop: mistakes {st['mistakes']}, glow {st['glow']}")
    page.screenshot(path=str(SHOTS / "kaart-glow-390x844.png"))
    did = {"mouse": 0, "finger": False, "taps": False}
    while True:
        st = km_state(page)
        left = [x for x in st["items"] if x not in st["placed"]]
        if not left:
            break
        rid = page.locator("#km-tray .km-chip").first.get_attribute("data-id")
        t = km_target(page, rid)
        if not did["finger"] and did["mouse"] >= 1:
            # a finger: the piece is drawn above it, so the finger goes below the place
            km_touch_drag(cdp, km_chip(page, rid), {"x": t["x"], "y": t["y"] + 44})
            page.wait_for_timeout(80)
            did["finger"] = True
        elif not did["taps"] and did["mouse"] >= 1:
            page.locator(f"#km-tray .km-chip[data-id='{rid}']").tap()
            page.wait_for_timeout(60)
            if "tik nu" not in page.inner_text("#km-status"):
                problems.append(f"kaart: a tap on the piece {rid} says {page.inner_text('#km-status')!r}")
            page.touchscreen.tap(t["x"], t["y"])
            page.wait_for_timeout(80)
            did["taps"] = True
        else:
            km_drag(page, km_chip(page, rid), t)
            did["mouse"] += 1
        if rid not in km_state(page)["placed"]:
            problems.append(f"kaart: {rid} not placed by {did}")
            page.evaluate(f"window.__bubbels.kaart.place('{rid}')")
        if len(km_state(page)["placed"]) == 2:
            page.screenshot(path=str(SHOTS / "kaart-puzzle-390x844.png"))
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    page.screenshot(path=str(SHOTS / "kaart-win-390x844.png"))
    got = page.evaluate("window.__bubbels.kaart.stars()").get("nl-t1-1")
    if page.inner_text("#ov-title").strip() != "Goed gedaan!" or got != 2:
        problems.append(f"kaart: nl-t1-1 with one mistake ended {page.inner_text('#ov-title')!r}, stars {got}")
    if card_buttons(page) != ["Volgende ronde", "Nog een keer", "Rondes"]:
        problems.append(f"kaart: the end card offers {card_buttons(page)}")

    # the next round; back halfway and "keep playing"
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(250)
    st = km_state(page)
    if st["roundId"] != "nl-t1-2":
        problems.append(f"kaart: Volgende ronde started {st['roundId']}")
    page.evaluate(f"window.__bubbels.kaart.place('{st['items'][0]}')")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    if where(page) != ["kaart-menu", False] or page.inner_text("#kaart-continue").strip() != "Verder spelen":
        problems.append(f"kaart: back from a round went to {where(page)} without Verder spelen")
    page.locator("#kaart-continue").tap()
    page.wait_for_timeout(150)
    st = km_state(page)
    if where(page) != ["kaart", False] or st["roundId"] != "nl-t1-2" or len(st["placed"]) != 1 or page.locator("#km-tray .km-chip").count() < 1:
        problems.append(f"kaart: Verder spelen opened {where(page)} with {st['placed']}")
    # the end of the free part: the last free round of Nederland offers only OK, lands on the menu
    for rid in st["items"][1:]:
        page.evaluate(f"window.__bubbels.kaart.place('{rid}')")
    page.wait_for_timeout(900)
    if "laatste gratis" not in page.inner_text("#ov-text"):
        problems.append(f"kaart: the end of nl-t1-2 says {page.inner_text('#ov-text')!r}")
    if web_offer_ok(page, "kaart nl-t1-2", "kaart-menu", problems) and page.evaluate("window.__bubbels.kaart.stars()").get("nl-t1-2") != 3:
        problems.append(f"kaart: nl-t1-2 not saved ({page.evaluate('window.__bubbels.kaart.stars()')})")

    # "Waar ligt...?" on the free continents: two wrong taps, the right one glows, then the right tap
    page.evaluate("window.__bubbels.kaart.start('continents-t2-1')")
    page.wait_for_selector("#overlay:not([hidden])", timeout=4000)
    page.click("#ov-buttons button")
    page.wait_for_timeout(200)
    st = km_state(page)
    want = st["items"][0]
    wrong = next(x for x in st["items"] if x != want)
    for k in range(2):
        t = km_target(page, wrong)
        page.touchscreen.tap(t["x"], t["y"])
        page.wait_for_timeout(120)
    st = km_state(page)
    if st["mistakes"] != 1 or st["glow"] != want or st["found"]:
        problems.append(f"kaart: two wrong taps: mistakes {st['mistakes']}, glow {st['glow']}, found {st['found']}")
    if not page.locator(f"#km-regions .km-reg.glow[data-id='{want}']").count():
        problems.append(f"kaart: {want} does not glow after two wrong taps")
    page.screenshot(path=str(SHOTS / "kaart-where-glow-390x844.png"))
    t = km_target(page, want)
    page.touchscreen.tap(t["x"], t["y"])
    page.wait_for_timeout(100)
    st = km_state(page)
    if st["found"] != [want] or "Goed zo" not in page.inner_text("#km-status"):
        problems.append(f"kaart: the right tap found {st['found']}, says {page.inner_text('#km-status')!r}")
    page.wait_for_function("window.__bubbels.kaart.state().i === 1", timeout=4000)
    # the next ones by real taps on their centres
    while not km_state(page)["done"]:
        st = km_state(page)
        if st["waiting"]:
            page.wait_for_timeout(150)
            continue
        t = km_target(page, st["items"][st["i"]])
        page.touchscreen.tap(t["x"], t["y"])
        page.wait_for_timeout(150)
        if km_state(page)["mistakes"] != 1:
            problems.append(f"kaart: a tap on the centre of {st['items'][st['i']]} was wrong")
            break
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    if page.evaluate("window.__bubbels.kaart.stars()").get("continents-t2-1") != 2:
        problems.append(f"kaart: continents-t2-1 stars {page.evaluate('window.__bubbels.kaart.stars()')}")
    if card_buttons(page)[0] != "Volgende ronde":
        problems.append(f"kaart: the continents are free, yet the end card offers {card_buttons(page)}")
    page.click("#ov-buttons button >> nth=2")
    page.wait_for_timeout(200)

    # "Ander land…": the United States, kept after a reload
    page.locator("#kaart-country").tap()
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Nederland", "Verenigde Staten", "Verenigd Koninkrijk", "Geen land"]:
        problems.append(f"kaart: Ander land offers {card_buttons(page)}")
    page.click("#ov-buttons button >> nth=1")
    page.wait_for_selector("#kaart-tiers .level-cell")
    packs = page.eval_on_selector_all("#kaart-menu .km-pack", "els => els.map(e => [e.textContent, e.getAttribute('aria-pressed')])")
    if packs[:3] != [["Werelddelen", "false"], ["Europa", "false"], ["Verenigde Staten", "true"]]:
        problems.append(f"kaart: after picking the United States the maps are {packs}")
    km_open(page, base)
    if page.evaluate("window.__bubbels.kaart.country()") != "us":
        problems.append("kaart: the picked country is not kept after a reload")
    if page.locator("audio").count() or page.evaluate("typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking"):
        problems.append("kaart: something speaks")
    if errors:
        problems.append(f"kaart: page errors {errors[:3]}")
    if foreign:
        problems.append(f"kaart: requests outside the app {foreign[:3]}")
    ctx.close()

    # the device language picks the first country (and nobody else is pushed one)
    for locale, want_country, want_packs in (("en-US", "us", ["Continents", "Europe", "United States", "Other country…"]),
                                            ("en-GB", "uk", ["Continents", "Europe", "United Kingdom", "Other country…"]),
                                            ("nl-BE", None, ["Werelddelen", "Europa", "Ander land…"]),
                                            ("de-DE", None, ["Werelddelen", "Europa", "Ander land…"])):
        ctx = km_context(browser, 390, 844, locale=locale)
        page = ctx.new_page()
        km_open(page, base)
        page.evaluate("window.__bubbels.games ? 0 : 0")
        page.locator("#tile-kaart").scroll_into_view_if_needed()
        page.locator("#tile-kaart").tap()
        page.wait_for_selector("#kaart-tiers .level-cell")
        got = page.eval_on_selector_all("#kaart-menu .km-pack", "els => els.map(e => e.textContent)")
        if page.evaluate("window.__bubbels.kaart.country()") != want_country or got != want_packs:
            problems.append(f"kaart {locale}: country {page.evaluate('window.__bubbels.kaart.country()')}, maps {got}")
        pressed = page.eval_on_selector("#kaart-menu .km-pack[aria-pressed='true']", "e => e.dataset.pack")
        if pressed != (want_country or "continents"):
            problems.append(f"kaart {locale}: the menu opens on {pressed}")
        ctx.close()


def kaart_layouts(browser, base, problems):
    """Kaartpuzzel on a small phone, an ordinary phone (in English), sideways both ways and on
    desktop, in the full version: a puzzle (nl-t1-1, us-t3-1 without lines), "Where is...?" (us-t2-1)
    and the capitals (europe-t3-2): the map, the question, the pieces and the buttons on screen, the
    pieces 64 px or more, the buttons 44 px or more, no sideways scrolling; the magnifier only where
    regions are tiny; on 320x568 a real tap on the asked state's centre finds it."""
    for w, h in ((320, 568), (390, 844), (568, 320), (844, 390), (1280, 800)):
        english = (w, h) == (390, 844)
        ctx = km_context(browser, w, h, locale="en-GB" if english else "nl-NL", owned=True)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        km_open(page, base)
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
        for rid in ("nl-t1-1", "us-t2-1", "europe-t3-2", "us-t3-1"):
            label = f"kaart {w}x{h} {rid}"
            page.evaluate(f"window.__bubbels.kaart.start('{rid}')")
            page.wait_for_timeout(300)
            if page.is_visible("#overlay"):
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            st = km_state(page)
            v = page.evaluate("window.__bubbels.kaart.view()")
            targets = ["#kaart-back"] + (["#kaart-zoom"] if page.is_visible("#kaart-zoom") else [])
            chips = [f"#km-tray .km-chip >> nth={k}" for k in range(page.locator("#km-tray .km-chip").count())]
            if st["kind"] == "puzzle" and not chips:
                problems.append(f"{label}: no pieces in the tray")
            for sel in targets + chips + ["#km-ask", "#km-mapbox"]:
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"{label}: {sel} not on screen ({r})")
                elif sel in targets and (r["width"] < 43.5 or r["height"] < 43.5):
                    problems.append(f"{label}: {sel} only {r['width']:.0f}x{r['height']:.0f} px")
                elif sel in chips and (r["width"] < 63.5 or r["height"] < 63.5):
                    problems.append(f"{label}: the piece {sel} only {r['width']:.0f}x{r['height']:.0f} px")
                elif sel == "#km-mapbox" and (r["height"] < 150 or r["width"] < 250):
                    problems.append(f"{label}: the map is only {r['width']:.0f}x{r['height']:.0f} px")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label}: the page scrolls sideways")
            if page.locator("#km-ask").evaluate("e => e.scrollWidth > e.clientWidth + 1"):
                problems.append(f"{label}: the question does not fit")
            if rid.startswith("nl") and v["max"] != 1:
                problems.append(f"{label}: the Dutch map offers the magnifier")
            if rid.startswith("us") and w <= 390 and v["max"] <= 1:
                problems.append(f"{label}: no magnifier for the small states")
            if w >= 1000 and v["max"] != 1 and rid.startswith("nl"):
                problems.append(f"{label}: a magnifier on desktop")
            if english and page.inner_text("#km-sub") not in ("The Netherlands", "United States", "Europe"):
                problems.append(f"{label}: English title {page.inner_text('#km-sub')!r}")
            if rid == "us-t2-1" and w == 320:
                want = st["items"][0]
                t = km_target(page, want)
                page.touchscreen.tap(t["x"], t["y"])
                page.wait_for_timeout(120)
                if km_state(page)["found"] != [want]:
                    problems.append(f"{label}: a tap on the centre of {want} did not find it ({km_state(page)})")
                page.wait_for_timeout(1300)
                # the magnifier: on, the map 3x, a finger drag pans it, off again
                page.locator("#kaart-zoom").tap()
                page.wait_for_timeout(100)
                if page.evaluate("window.__bubbels.kaart.view()")["z"] <= 1:
                    problems.append(f"{label}: the magnifier does not zoom")
                page.screenshot(path=str(SHOTS / f"kaart-{rid}-zoom-{w}x{h}.png"))
                page.locator("#kaart-zoom").tap()
            page.screenshot(path=str(SHOTS / f"kaart-{rid}-{w}x{h}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        if w == 320:
            # the smallest states with the borders: the magnifier is on from the start, around them
            page.evaluate("window.__bubbels.kaart.start('us-t1-7')")
            page.wait_for_timeout(300)
            v = page.evaluate("window.__bubbels.kaart.view()")
            if v["z"] <= 1:
                problems.append(f"kaart 320x568 us-t1-7: the smallest states do not start with the magnifier ({v})")
            for rid in km_state(page)["items"][:2]:
                t = km_target(page, rid)
                if not (0 <= t["x"] <= w and 0 <= t["y"] <= h):
                    problems.append(f"kaart 320x568 us-t1-7: the place of {rid} is out of the zoomed view ({t})")
            page.screenshot(path=str(SHOTS / "kaart-us-t1-7-zoom-320x568.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        if errors:
            problems.append(f"kaart {w}x{h}: page errors {errors[:2]}")
        ctx.close()


PLAY_URL = "https://play.google.com/store/apps/details?id=work.westerweel.bazibo"
# ---------- Papegaai (Parrot) ----------

# Chromium's own stand-ins for a microphone: a fake device that plays a beep, and no permission prompt
MIC_ARGS = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]
# counts the microphone requests and the sources the parrot plays, and keeps the microphone tracks
PG_COUNT = """
(() => {
  window.__gum = 0; window.__src = 0; window.__tracks = [];
  for (const AC of [window.AudioContext, window.webkitAudioContext]) {
    if (!AC || AC.prototype.__pgCounted) continue;
    const make = AC.prototype.createBufferSource;
    AC.prototype.createBufferSource = function () { window.__src++; return make.call(this); };
    AC.prototype.__pgCounted = true;
  }
  const md = navigator.mediaDevices;
  if (md && md.getUserMedia) {
    const gum = md.getUserMedia.bind(md);
    md.getUserMedia = async (c) => { window.__gum++; const s = await gum(c); window.__tracks.push(...s.getTracks()); return s; };
  }
})();
"""
PG_DENY = """
(() => {
  window.__gum = 0;
  if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = () => { window.__gum++; return Promise.reject(new DOMException('Permission denied', 'NotAllowedError')); };
  // a refused microphone, as the Permissions API reports it once a request was refused
  if (navigator.permissions) navigator.permissions.query = async () => ({ state: localStorage.getItem('pg-refused') ? 'denied' : 'prompt' });
  const gum = navigator.mediaDevices && navigator.mediaDevices.getUserMedia;
  if (gum) navigator.mediaDevices.getUserMedia = (c) => { localStorage.setItem('pg-refused', '1'); return gum(c); };
})();
"""
PG_NO_MIC = "window.__gum = 0; Object.defineProperty(Navigator.prototype, 'mediaDevices', { get: () => undefined, configurable: true });"
PG_GATE_PASSED = seeded({"version": 1, "games": {}, "settings": {"muted": False, "lang": None, "micGate": True}, "purchase": {"owned": False}})


def pg_state(page):
    return page.evaluate("window.__bubbels.papegaai.state()")


def pg_wait(page, cond, timeout=6000):
    page.wait_for_function(f"(() => {{ const s = window.__bubbels.papegaai.state(); return {cond}; }})()", timeout=timeout)


def pg_mic_on(page):
    """How many microphone tracks are still live."""
    return page.evaluate("window.__tracks.filter((t) => t.readyState === 'live').length")


def pg_hold(page, cdp, ms):
    """Hold the record button with a finger for `ms`, then lift it."""
    box = page.locator("#papegaai-rec").bounding_box()
    pt = {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] / 2}
    pi_touch(cdp, "touchStart", [pt])
    page.wait_for_timeout(ms)
    pi_touch(cdp, "touchEnd", [])


def pg_mic_browser(browser):
    return browser.browser_type.launch(executable_path=CHROME, args=MIC_ARGS)


def papegaai_flow(browser, base, problems):
    """Papegaai at 390x844 with real touch and Chromium's fake microphone: the tile in Creatief; a
    voice before any recording asks for one; the first press shows why, then the parental gate
    (cancelling either asks no microphone); after the gate the system is asked once and the
    microphone closed again; a held recording is said back and every free voice plays (sources
    counted, the choir three); a locked voice offers only OK on the web; a tap records until the
    10 s cap; leaving, the background, the back arrow and the Android back button all drop the
    recording and close the microphone."""
    mb = pg_mic_browser(browser)
    ctx = mb.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(PG_COUNT)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if page.inner_text("#tile-papegaai .tile-name").strip() != "Papegaai":
        problems.append(f"papegaai: tile says {page.inner_text('#tile-papegaai .tile-name')!r}")
    if page.evaluate("document.querySelector('#tile-papegaai').closest('.tile-group').querySelector('.group-name').textContent") != "Creatief":
        problems.append("papegaai: the tile is not in the Creatief section")
    page.locator("#tile-papegaai").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "papegaai-flow-home-390x844.png"))
    page.click("#tile-papegaai")
    page.wait_for_timeout(250)
    st = pg_state(page)
    if where(page) != ["papegaai", False] or st["phase"] != "idle" or st["hasTake"]:
        problems.append(f"papegaai: the tile opened {where(page)} in {st}")
    if st["locked"] != ["achteruit", "echo", "koor", "ballon"]:
        problems.append(f"papegaai: locked voices on the web are {st['locked']}")
    page.screenshot(path=str(SHOTS / "papegaai-flow-start-390x844.png"))

    # a free voice before any recording: the parrot asks for one, nothing plays
    page.locator(".pg-voice[data-voice='muis']").tap()
    page.wait_for_timeout(100)
    if pg_state(page)["say"] != "first" or page.evaluate("window.__src") or where(page)[1]:
        problems.append(f"papegaai: a voice without a recording: {pg_state(page)['say']}, {page.evaluate('window.__src')} sources")

    # the first press: why, then the gate; cancelling either asks no microphone
    page.locator("#papegaai-rec").tap()
    page.wait_for_timeout(200)
    if card_buttons(page) != ["Voor ouders", "Annuleren"] or "toestel" not in page.inner_text("#ov-text"):
        problems.append(f"papegaai: the first press showed {card_buttons(page)}: {page.inner_text('#ov-text')!r}")
    page.screenshot(path=str(SHOTS / "papegaai-flow-why-390x844.png"))
    page.click("#ov-buttons button >> nth=1")
    page.wait_for_timeout(150)
    if where(page) != ["papegaai", False] or page.evaluate("window.__gum"):
        problems.append(f"papegaai: cancelling the why card left {where(page)}, {page.evaluate('window.__gum')} microphone requests")
    page.locator("#papegaai-rec").tap()
    page.wait_for_timeout(150)
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_selector(".gate-input")
    page.screenshot(path=str(SHOTS / "papegaai-flow-gate-390x844.png"))
    page.click("#ov-buttons .btn.secondary")  # cancel the gate
    page.wait_for_timeout(200)
    if where(page) != ["papegaai", False] or page.evaluate("window.__gum") or pg_state(page)["gate"]:
        problems.append(f"papegaai: a cancelled gate left {where(page)}, {page.evaluate('window.__gum')} microphone requests, gate {pg_state(page)['gate']}")
    page.locator("#papegaai-rec").tap()
    page.wait_for_timeout(150)
    page.click("#ov-buttons button >> nth=0")
    solve_gate(page, "nl")
    # Chromium's fake prompt says yes without remembering it; a real browser would now answer
    # 'granted' to the Permissions API, so the gate is not asked again after the background
    ctx.grant_permissions(["microphone"])
    try:
        pg_wait(page, "s.gate && s.mics === 1 && s.phase === 'idle' && s.say === 'ready'")
    except Exception:
        problems.append(f"papegaai: after the gate {pg_state(page)}")
    page.wait_for_timeout(150)
    if page.evaluate("window.__gum") != 1 or pg_mic_on(page) or where(page)[1]:
        problems.append(f"papegaai: after the gate {page.evaluate('window.__gum')} requests, {pg_mic_on(page)} microphones on, card {where(page)[1]}")

    # hold and talk: the parrot listens (the beak moves), then says it back
    box = page.locator("#papegaai-rec").bounding_box()
    pt = {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] / 2}
    pi_touch(cdp, "touchStart", [pt])
    try:
        pg_wait(page, "s.phase === 'recording'", 4000)
    except Exception:
        problems.append(f"papegaai: holding the button does not record: {pg_state(page)}")
    page.wait_for_timeout(1300)
    st = pg_state(page)
    page.screenshot(path=str(SHOTS / "papegaai-flow-listening-390x844.png"))
    if st["say"] != "listening" or st["tapMode"] or pg_mic_on(page) != 1:
        problems.append(f"papegaai: while holding {st}, {pg_mic_on(page)} microphones on")
    pi_touch(cdp, "touchEnd", [])
    try:
        pg_wait(page, "s.phase === 'playing' && s.voice === 'gewoon'", 3000)
    except Exception:
        problems.append(f"papegaai: the parrot did not say it back: {pg_state(page)}")
    page.wait_for_timeout(250)
    st = pg_state(page)
    page.screenshot(path=str(SHOTS / "papegaai-flow-playing-390x844.png"))
    if not st["hasTake"] or not 0.5 < st["seconds"] <= 10 or st["sources"] != 1 or pg_mic_on(page):
        problems.append(f"papegaai: after the recording {st}, {pg_mic_on(page)} microphones on")
    if page.evaluate("window.__src") != 1:
        problems.append(f"papegaai: saying it back made {page.evaluate('window.__src')} sources")
    try:
        pg_wait(page, "s.phase === 'ready'", 8000)
    except Exception:
        problems.append(f"papegaai: the parrot never finished: {pg_state(page)}")

    # every free voice plays the recording
    for voice, n in (("gewoon", 1), ("muis", 1), ("beer", 1)):
        src = page.evaluate("window.__src")
        page.locator(f".pg-voice[data-voice='{voice}']").tap()
        page.wait_for_timeout(120)
        st = pg_state(page)
        if st["voice"] != voice or st["phase"] != "playing" or page.evaluate("window.__src") - src != n or st["sources"] != n:
            problems.append(f"papegaai: {voice} played {st['voice']} in {st['phase']} with {page.evaluate('window.__src') - src} sources")
        if voice == "beer":
            page.screenshot(path=str(SHOTS / "papegaai-flow-bear-390x844.png"))
    # a locked voice: only OK on the web, the recording kept
    page.locator(".pg-voice[data-voice='koor']").tap()
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"] or "gratis" not in page.inner_text("#ov-text"):
        problems.append(f"papegaai: a locked voice offered {card_buttons(page)}: {page.inner_text('#ov-text')!r}")
    page.screenshot(path=str(SHOTS / "papegaai-flow-locked-390x844.png"))
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(150)
    if where(page) != ["papegaai", False] or not pg_state(page)["hasTake"]:
        problems.append(f"papegaai: after the offer {where(page)}, recording kept: {pg_state(page)['hasTake']}")

    # leaving drops the recording (the back arrow)
    page.click("#papegaai-back")
    page.wait_for_timeout(200)
    st = pg_state(page)
    if where(page) != ["home", False] or st["hasTake"] or st["playing"] or st["recording"]:
        problems.append(f"papegaai: the back arrow left {where(page)} with {st}")
    page.click("#tile-papegaai")
    page.wait_for_timeout(200)
    st = pg_state(page)
    if st["phase"] != "idle" or st["hasTake"] or page.locator(".pg-voice.waiting").count() != 3:
        problems.append(f"papegaai: back in the game after leaving: {st}, {page.locator('.pg-voice.waiting').count()} voices waiting")

    # a tap: the parrot listens until the next tap, or stops by itself at 10 s
    page.locator("#papegaai-rec").tap()
    try:
        pg_wait(page, "s.phase === 'recording' && s.tapMode", 4000)
    except Exception:
        problems.append(f"papegaai: a tap does not keep listening: {pg_state(page)}")
    started = time.time()
    if pg_state(page)["say"] != "listeningTap" or page.inner_text("#papegaai-rec-label") != "Tik om te stoppen":
        problems.append(f"papegaai: listening after a tap says {pg_state(page)['say']}, {page.inner_text('#papegaai-rec-label')!r}")
    page.screenshot(path=str(SHOTS / "papegaai-flow-tap-390x844.png"))
    # while it listens, a voice does nothing: no offer over a live microphone, nothing plays
    src = page.evaluate("window.__src")
    page.locator(".pg-voice[data-voice='echo']").tap()
    page.locator(".pg-voice[data-voice='muis']").tap()
    page.wait_for_timeout(150)
    st = pg_state(page)
    if where(page) != ["papegaai", False] or st["phase"] != "recording" or page.evaluate("window.__src") != src:
        problems.append(f"papegaai: a voice tapped while recording opened {where(page)}, {st['phase']}, {page.evaluate('window.__src') - src} sources")
    try:
        pg_wait(page, "s.phase !== 'recording'", 14000)
    except Exception:
        problems.append("papegaai: a recording went on past 10 s")
    took = time.time() - started
    st = pg_state(page)
    if not 9 <= took <= 12 or not st["hasTake"] or st["seconds"] > 10 or pg_mic_on(page):
        problems.append(f"papegaai: the 10 s cap: stopped after {took:.1f}s with {st}, {pg_mic_on(page)} microphones on")

    # the background drops the recording
    page.evaluate("() => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); document.dispatchEvent(new Event('visibilitychange')); }")
    page.wait_for_timeout(150)
    st = pg_state(page)
    page.evaluate("() => { delete document.hidden; }")
    if st["hasTake"] or st["playing"] or st["phase"] != "idle":
        problems.append(f"papegaai: the background kept {st}")

    # the Android back button in the middle of a recording (after a tap): home, the microphone off,
    # nothing kept
    page.locator("#papegaai-rec").tap()
    try:
        pg_wait(page, "s.phase === 'recording'", 4000)
    except Exception:
        problems.append(f"papegaai: no second recording: {pg_state(page)}")
    page.wait_for_timeout(500)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(300)
    st = pg_state(page)
    if where(page) != ["home", False] or st["hasTake"] or st["recording"] or pg_mic_on(page):
        problems.append(f"papegaai: the Android back button left {where(page)} with {st}, {pg_mic_on(page)} microphones on")
    if errors:
        problems.append(f"papegaai: page errors {errors[:3]}")
    if foreign:
        problems.append(f"papegaai: requests outside the app: {foreign[:3]}")
    ctx.close()
    mb.close()


def papegaai_no_mic(browser, base, problems):
    """A refused microphone (after the gate, and again after a reload without asking the gate
    again) and a device without one (no gate at all) both give the calm card; nothing breaks."""
    mb = pg_mic_browser(browser)
    for kind, script in (("denied", PG_DENY), ("none", PG_NO_MIC)):
        ctx = mb.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(script)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.click("#tile-papegaai")
        page.wait_for_timeout(200)
        page.locator("#papegaai-rec").tap()
        page.wait_for_timeout(200)
        if kind == "denied":
            page.click("#ov-buttons button >> nth=0")
            solve_gate(page, "nl")
            page.wait_for_timeout(400)
        title = page.inner_text("#ov-title") if where(page)[1] else None
        if title != "De papegaai kan nu niet luisteren" or card_buttons(page) != ["Oké"]:
            problems.append(f"papegaai {kind}: the card says {title!r} with {card_buttons(page)}")
        text = page.inner_text("#ov-text")
        if "grote" not in text or "instellingen" not in text:
            problems.append(f"papegaai {kind}: the card does not say a grown-up can allow it: {text!r}")
        page.screenshot(path=str(SHOTS / f"papegaai-nomic-{kind}-390x844.png"))
        page.click("#ov-buttons button >> nth=0")
        page.wait_for_timeout(150)
        st = pg_state(page)
        if where(page) != ["papegaai", False] or st["phase"] != "idle" or st["hasTake"]:
            problems.append(f"papegaai {kind}: after OK {where(page)} {st}")
        if kind == "denied":
            if page.evaluate("window.__gum") != 1 or not st["gate"]:
                problems.append(f"papegaai denied: {page.evaluate('window.__gum')} requests, gate {st['gate']}")
            # the gate is passed once per device: after a reload a press asks the system again, not the gate
            page.reload()
            page.wait_for_selector("html[data-ready='1']")
            page.click("#tile-papegaai")
            page.wait_for_timeout(200)
            page.locator("#papegaai-rec").tap()
            page.wait_for_timeout(300)
            if page.inner_text("#ov-title") != "De papegaai kan nu niet luisteren" or page.evaluate("window.__gum") != 1:
                problems.append(f"papegaai denied: after a reload {page.inner_text('#ov-title')!r}, {page.evaluate('window.__gum')} requests")
            page.click("#ov-buttons button >> nth=0")
        elif page.evaluate("window.__gum"):
            problems.append("papegaai none: a microphone was asked without one")
        # the rest of the app goes on: home and another game
        page.click("#papegaai-back")
        page.wait_for_timeout(150)
        page.click("#tile-drums")
        page.wait_for_timeout(200)
        if where(page) != ["drums", False]:
            problems.append(f"papegaai {kind}: the drums did not open after: {where(page)}")
        if errors:
            problems.append(f"papegaai {kind}: page errors {errors[:3]}")
        ctx.close()
    mb.close()


def papegaai_permission(browser, base, problems):
    """The gate was passed before, but the system would ask again ('prompt': Android's "only this
    time", a permission taken back): the press shows the why card and the gate first, no
    microphone asked; with 'granted' the press records straight away."""
    mb = pg_mic_browser(browser)
    for state in ("prompt", "granted"):
        ctx = mb.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(PG_GATE_PASSED)
        ctx.add_init_script(PG_COUNT)
        ctx.add_init_script("navigator.permissions.query = async (d) => (d && d.name === 'microphone' ? { state: '%s' } : { state: 'denied' });" % state)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.click("#tile-papegaai")
        page.wait_for_timeout(200)
        page.locator("#papegaai-rec").tap()
        page.wait_for_timeout(400)
        st = pg_state(page)
        if state == "prompt":
            if card_buttons(page) != ["Voor ouders", "Annuleren"] or page.evaluate("window.__gum"):
                problems.append(f"papegaai permission prompt: {card_buttons(page)}, {page.evaluate('window.__gum')} microphone requests")
            page.click("#ov-buttons button >> nth=0")
            solve_gate(page, "nl")
            try:
                pg_wait(page, "s.mics === 1 && s.phase === 'idle' && s.say === 'ready'")
            except Exception:
                problems.append(f"papegaai permission prompt: after the gate {pg_state(page)}")
        elif where(page)[1] or st["phase"] != "recording" or page.evaluate("window.__gum") != 1:
            problems.append(f"papegaai permission granted: {where(page)}, {st['phase']}, {page.evaluate('window.__gum')} requests")
        if errors:
            problems.append(f"papegaai permission {state}: page errors {errors[:2]}")
        ctx.close()
    mb.close()


def papegaai_layouts(browser, base, problems):
    """Papegaai on a small phone, an ordinary phone in English, sideways and on desktop, after a
    recording: the parrot, what it says, the record button and every voice on screen, buttons
    64 px or more, nothing overlapping, no sideways scrolling; in the full version no voice locked."""
    mb = pg_mic_browser(browser)
    for w, h, owned in ((320, 568, False), (390, 844, False), (568, 320, False), (844, 390, True), (1280, 800, False)):
        mobile = w < 1000
        english = (w, h) == (390, 844)
        ctx = mb.new_context(bypass_csp=True, locale="en-GB" if english else "nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script(PG_GATE_PASSED)
        ctx.add_init_script(PG_COUNT)
        ctx.grant_permissions(["microphone"])  # allowed before on this device: no gate again
        if owned:
            ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if owned:
            page.wait_for_function("window.__bubbels.full()", timeout=8000)
        label = f"{w}x{h}{' full' if owned else ''}"
        page.click("#tile-papegaai")
        page.wait_for_timeout(250)
        page.screenshot(path=str(SHOTS / f"papegaai-start-{w}x{h}.png"))
        box = page.locator("#papegaai-rec").bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        try:
            pg_wait(page, "s.phase === 'recording'", 4000)
        except Exception:
            problems.append(f"papegaai {label}: no recording: {pg_state(page)}")
        page.wait_for_timeout(1600)  # Chromium's fake microphone beeps once a second
        page.mouse.up()
        try:
            pg_wait(page, "s.phase === 'playing'", 3000)
        except Exception:
            problems.append(f"papegaai {label}: not said back: {pg_state(page)}")
        page.wait_for_timeout(200)
        st = pg_state(page)
        if st["locked"] != ([] if owned else ["achteruit", "echo", "koor", "ballon"]):
            problems.append(f"papegaai {label}: locked {st['locked']}")
        if owned:
            # the full version: the choir is three parrots, the balloon climbs
            for voice, n in (("achteruit", 1), ("echo", 1), ("koor", 3), ("ballon", 1)):
                src = page.evaluate("window.__src")
                page.click(f".pg-voice[data-voice='{voice}']")
                page.wait_for_timeout(100)
                st = pg_state(page)
                if st["voice"] != voice or page.evaluate("window.__src") - src != n:
                    problems.append(f"papegaai {label}: {voice} played {st['voice']} with {page.evaluate('window.__src') - src} sources")
        rects = page.evaluate("""() => {
            const r = (el) => { const b = el.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; };
            return {
                back: r(document.querySelector('#papegaai-back')),
                say: r(document.querySelector('#papegaai-say')),
                stage: r(document.querySelector('#papegaai-stage svg')),
                rec: r(document.querySelector('#papegaai-rec')),
                voices: [...document.querySelectorAll('.pg-voice')].map((e) => [e.dataset.voice, ...r(e)]),
            };
        }""")
        def on_screen(name, x, y, bw, bh):
            if x < -0.5 or y < -0.5 or x + bw > w + 0.5 or y + bh > h + 0.5:
                problems.append(f"papegaai {label}: {name} off screen ({x:.0f},{y:.0f} {bw:.0f}x{bh:.0f})")
        for name in ("back", "say", "stage", "rec"):
            on_screen(name, *rects[name])
        for v in rects["voices"]:
            on_screen(v[0], *v[1:])
        small = [v[0] for v in rects["voices"] if v[3] < 64 or v[4] < 64]
        for name in ("back", "rec"):
            if rects[name][2] < 64 or rects[name][3] < 64:
                small.append(name)
        if small:
            problems.append(f"papegaai {label}: under 64 px: {small} {rects}")
        if rects["stage"][3] < 90:
            problems.append(f"papegaai {label}: the parrot is only {rects['stage'][3]:.0f} px high")
        boxes = [("say", *rects["say"]), ("rec", *rects["rec"])] + [tuple(v) for v in rects["voices"]]
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if not (a[1] + a[3] <= b[1] + 0.5 or b[1] + b[3] <= a[1] + 0.5 or a[2] + a[4] <= b[2] + 0.5 or b[2] + b[4] <= a[2] + 0.5):
                    problems.append(f"papegaai {label}: {a[0]} and {b[0]} overlap")
        if page.evaluate("document.documentElement.scrollWidth") > w:
            problems.append(f"papegaai {label}: the page scrolls sideways")
        if english:
            names = page.eval_on_selector_all(".pg-voice-name", "els => els.map((e) => e.textContent)")
            if page.inner_text("#tile-papegaai .tile-name") != "Parrot" or page.inner_text("#screen-papegaai h2") != "Parrot" or names[:3] != ["Normal", "Mouse", "Bear"]:
                problems.append(f"papegaai {label}: English {page.inner_text('#screen-papegaai h2')!r}, voices {names}")
        print(f"[papegaai {label}] parrot {rects['stage'][3]:.0f} px high, voices {min(v[3] for v in rects['voices']):.0f}x{min(v[4] for v in rects['voices']):.0f} px or more")
        page.screenshot(path=str(SHOTS / f"papegaai-{w}x{h}.png"))
        if errors:
            problems.append(f"papegaai {label}: page errors {errors[:2]}")
        ctx.close()
    mb.close()


APP_ONLY = "window.Capacitor = { isNativePlatform: () => true, getPlatform: () => 'android', Plugins: {} };"


def store_links(browser, base, problems):
    """The Google Play link and "App Store: coming soon" on the home screen and the parents' pages of
    the website, in Dutch and English and at 320 px; the home link asks the parental gate first.
    In a stand-in app none of them shows."""
    pages = [("index.html?test", "#store-play"), ("nl/plannen/index.html", ".store-btn"), ("en/roadmap/index.html", ".store-btn")]
    want = {"nl": ("Download in Google Play", "App Store: binnenkort"), "en": ("Get it on Google Play", "App Store: coming soon")}
    # tablets upright and sideways too: from 560 to 1100 px the widest section (7 tiles) once pushed
    # the home screen past the right edge (issue #81)
    sizes = (("phone", 390, 844, "nl"), ("320", 320, 568, "nl"), ("320-en", 320, 568, "en"), ("desktop", 1280, 800, "en"),
             ("568x320", 568, 320, "nl"), ("600x960", 600, 960, "nl"), ("768x1024", 768, 1024, "en"), ("820x1180", 820, 1180, "nl"),
             ("900x1200", 900, 1200, "nl"), ("960x600", 960, 600, "nl"), ("1024x768", 1024, 768, "en"), ("1180x820", 1180, 820, "nl"))
    for label, w, h, lang in sizes:
        ctx = browser.new_context(locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": w, "height": h}, has_touch=w < 1000)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        for path, sel in pages:
            page.goto(base + "/" + path)
            if path.startswith("index"):
                page.wait_for_selector("html[data-ready='1']")
                texts = want[lang]
            else:
                texts = want["nl" if path.startswith("nl/") else "en"]
            name = f"store {label} {path.split('?')[0]}"
            link = page.locator(sel)
            if not link.is_visible():
                problems.append(f"{name}: the Google Play link is not visible")
                continue
            if link.get_attribute("href") != PLAY_URL or link.get_attribute("target") != "_blank" or link.get_attribute("rel") != "noopener":
                problems.append(f"{name}: link {link.get_attribute('href')!r} target {link.get_attribute('target')!r} rel {link.get_attribute('rel')!r}")
            block = page.locator("[data-store-links]")
            text = " ".join(block.inner_text().split())
            for t in texts:
                if t not in text:
                    problems.append(f"{name}: {t!r} missing in {text!r}")
            box = link.bounding_box()
            if box["height"] < 44 or box["x"] < 0 or box["x"] + box["width"] > w:
                problems.append(f"{name}: the link is {box}")
            wide = page.evaluate("document.scrollingElement.scrollWidth - innerWidth")
            if wide > 0:
                problems.append(f"{name}: the page is {wide}px too wide")
            if path.startswith("index"):
                # the home screen scrolls in its own box: no sideways scroll there, every tile in sight
                home = page.evaluate("""() => { const s = document.querySelector('#screen-home');
                  const out = [...document.querySelectorAll('#tile-groups .tile')].filter((t) => { const r = t.getBoundingClientRect();
                    return r.left < -0.5 || r.right > innerWidth + 0.5; }).map((t) => t.id);
                  return { wide: s.scrollWidth - s.clientWidth, out }; }""")
                if home["wide"] > 0 or home["out"]:
                    problems.append(f"{name}: the home screen is {home['wide']}px too wide, tiles past the edge: {home['out']}")
            if path.startswith("index"):
                # a stand-in for window.open, so the test never leaves for the real store
                page.evaluate("() => { window.__opened = []; window.open = (u, t) => (window.__opened.push([u, t]), {}); }")
                link.click()
                page.wait_for_timeout(200)
                if not page.is_visible("#overlay"):
                    problems.append(f"{name}: the link opened without the parental gate")
                page.click("#ov-buttons .btn.secondary")  # cancel: nothing opens
                page.wait_for_timeout(200)
                if page.evaluate("window.__opened.length") or page.url.startswith("https://play"):
                    problems.append(f"{name}: a cancelled gate still opened the store")
                link.click()
                solve_gate(page, lang)  # answers with Enter
                page.wait_for_timeout(200)
                opened = page.evaluate("window.__opened")
                if opened != [[PLAY_URL, "_blank"]] or page.is_visible("#overlay"):
                    problems.append(f"{name}: after the gate {opened!r}, overlay {page.is_visible('#overlay')}")
            page.screenshot(path=str(SHOTS / f"store-{label}-{path.split('/')[0].split('.')[0]}.png"), full_page=not path.startswith("index"))
        if errors:
            problems.append(f"store {label}: page errors {errors[:2]}")
        ctx.close()
    # a stand-in app: the same files, no store link anywhere
    ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844}, has_touch=True)
    ctx.add_init_script(APP_ONLY)
    page = ctx.new_page()
    for path, sel in pages:
        page.goto(base + "/" + path)
        if path.startswith("index"):
            page.wait_for_selector("html[data-ready='1']")
        else:
            page.wait_for_load_state("load")
        if page.locator("[data-store-links]").is_visible() or page.locator(sel).is_visible():
            problems.append(f"store app {path}: a store link shows inside the app")
    ctx.close()


MENU_CHECK = r"""
() => {
  const sc = document.querySelector('.screen.active');
  const css = getComputedStyle(sc);
  const acc = css.getPropertyValue('--bz-group-acc').trim();
  // the colour the group accent resolves to, as the browser writes a border colour
  const probe = document.createElement('i');
  probe.style.color = acc;
  sc.appendChild(probe);
  const want = getComputedStyle(probe).color;
  probe.remove();
  const folds = [...sc.querySelectorAll('details.full-fold')];
  const was = folds.map((f) => f.open);
  folds.forEach((f) => (f.open = true));
  const small = [];
  for (const el of sc.querySelectorAll('.levels-scroll button, .levels-scroll summary, .bar button')) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || el.closest('[hidden]')) continue;
    if (Math.min(r.width, r.height) < 47.5) small.push(`${(el.getAttribute('aria-label') || el.textContent).trim().slice(0, 24)} ${Math.round(r.width)}x${Math.round(r.height)}`);
  }
  folds.forEach((f, i) => (f.open = was[i]));
  const chosen = [...sc.querySelectorAll('.option-card[aria-pressed="true"], .seg-card[aria-pressed="true"], .level-cell.next, .level-cell[aria-pressed="true"]')]
    .filter((el) => el.offsetParent).map((el) => [String(el.className).split(' ')[0], getComputedStyle(el).borderTopColor]);
  return { group: sc.dataset.group || null, want, small, chosen: chosen.filter(([, c]) => c !== want) };
}
"""
HOME_ORDER = ["learning", "puzzles", "board", "creative", "action"]


def home_calm(browser, base, problems):
    """Bazibo 2.0 phase 1: the paper background. The floating bubbles of 1.0 are gone (Mark, 23 Nov
    2026): no #home-bg canvas, and nothing asks for animation frames while the home screen is shown,
    neither after loading nor after a game and back. Screenshots `shots/home-calm-*.png`."""
    count = "window.__frames = 0; const raf = window.requestAnimationFrame.bind(window); window.requestAnimationFrame = (f) => { window.__frames++; return raf(f); };"
    for w, h in ((390, 844), (844, 390)):
        label = f"home calm {w}x{h}"
        ctx = browser.new_context(locale="nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2, has_touch=True, is_mobile=True)
        ctx.add_init_script(count)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_timeout(300)
        if page.locator("#home-bg").count():
            problems.append(f"{label}: the #home-bg canvas is still there")
        for when in ("after loading", "after a game and back"):
            if when != "after loading":
                page.click("#tile-bubbels")
                page.wait_for_timeout(300)
                page.click("#screen-levels [data-go=home]")
                page.wait_for_selector("#screen-home.active")
                page.wait_for_timeout(300)
            before = page.evaluate("window.__frames")
            page.wait_for_timeout(1000)
            frames = page.evaluate("window.__frames") - before
            if frames:
                problems.append(f"{label}: {frames} animation frames asked for in a second on the home screen {when}")
        page.screenshot(path=str(SHOTS / f"home-calm-{w}x{h}.png"))
        if errors:
            problems.append(f"{label}: page errors {errors[:2]}")
        ctx.close()


def home_targets(browser, base, problems):
    """Every game's first screen and the settings at 320x568 (Dutch and English) and 390x844: the
    back button keeps its 60 px next to a long title (Verstoppertje squeezed it to 33 px at 320),
    the header never wider than the screen, and Bubbels' "Willekeurig" 48 px tall (it was 24).
    Bazibo 2.0 phase 2: the home sections by audience (Leren first), every game screen in its
    group's colour, the chosen option and the next level bordered in that colour, and every button
    of a menu (the fold opened too) 48 px or more."""
    for w, h, lang in ((320, 568, "nl"), (320, 568, "en"), (390, 844, "nl")):
        # the real CSP (no bypass): every menu must build without a style attribute or anything else it blocks
        ctx = browser.new_context(locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": w, "height": h}, has_touch=True, is_mobile=True)
        ctx.add_init_script("document.addEventListener('securitypolicyviolation', (e) => (window.__csp = window.__csp || []).push(`${e.violatedDirective} ${e.blockedURI} ${e.sample || ''}`.trim()))")
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        order = page.evaluate("[...document.querySelectorAll('#tile-groups .tile-group')].map((g) => g.dataset.group)")
        if order != HOME_ORDER:
            problems.append(f"home {w}x{h} {lang}: the sections are {order}, expected {HOME_ORDER}")
        groups = dict(page.evaluate("[...document.querySelectorAll('#tile-groups .tile')].map((t) => [t.id, t.closest('.tile-group').dataset.group])"))
        tiles = page.evaluate("[...document.querySelectorAll('#tile-groups .tile:not(.soon)')].map((t) => t.id)")
        for tid in tiles + ["btn-settings"]:
            page.goto(base + "/index.html?test")
            page.wait_for_selector("html[data-ready='1']")
            page.click("#" + tid)
            page.wait_for_timeout(250)
            label = f"home {w}x{h} {lang} {tid}"
            got = page.evaluate("""() => { const sc = document.querySelector('.screen.active'); const bar = sc.querySelector('.bar');
              const back = sc.querySelector('.bar > .btn.icon:first-child'); const r = back && back.getBoundingClientRect();
              const rj = sc.querySelector('#btn-random-jump'); const j = rj && rj.offsetParent ? rj.getBoundingClientRect() : null;
              return { screen: sc.id, back: r && [Math.round(r.width), Math.round(r.height)], over: bar ? bar.scrollWidth - bar.clientWidth : 0,
                jump: j && [Math.round(j.width), Math.round(j.height)] }; }""")
            if got["back"] and (got["back"][0] < 56 or got["back"][1] < 56):
                problems.append(f"{label}: the back button on {got['screen']} is {got['back']}")
            if got["over"] > 1:
                problems.append(f"{label}: the header on {got['screen']} is {got['over']}px too wide")
            if tid == "tile-bubbels" and (not got["jump"] or got["jump"][1] < 48):
                problems.append(f"{label}: the random button is {got['jump']}")
            csp = page.evaluate("window.__csp || []")
            if csp:
                problems.append(f"{label}: the CSP blocked {csp[:3]}")
            if tid != "btn-settings":
                menu = page.evaluate(MENU_CHECK)
                if menu["group"] != groups[tid]:
                    problems.append(f"{label}: {got['screen']} is in group {menu['group']!r}, its tile in {groups[tid]!r}")
                if menu["small"]:
                    problems.append(f"{label}: menu buttons under 48 px on {got['screen']}: {menu['small'][:4]}")
                if menu["chosen"]:
                    problems.append(f"{label}: chosen options not in the group colour {menu['want']}: {menu['chosen'][:3]}")
        if errors:
            problems.append(f"home {w}x{h} {lang}: page errors {errors[:2]}")
        ctx.close()


def tj_state(page):
    return page.evaluate("window.__bubbels.treintje.state()")


def tj_xy(page, i):
    return page.evaluate(f"window.__bubbels.treintje.at({i})")


def tj_drag(page, cells, steps=5):
    """A real mouse drag through the middles of these squares, in order."""
    x, y = tj_xy(page, cells[0])
    page.mouse.move(x, y)
    page.mouse.down()
    for c in cells[1:]:
        x1, y1 = tj_xy(page, c)
        for k in range(1, steps + 1):
            page.mouse.move(x + (x1 - x) * k / steps, y + (y1 - y) * k / steps)
        x, y = x1, y1
    page.mouse.up()
    page.wait_for_timeout(60)


def tj_touch_drag(page, cdp, cells, steps=5):
    """A real finger drag (touch events) through the middles of these squares."""
    x, y = tj_xy(page, cells[0])
    pi_touch(cdp, "touchStart", [{"x": x, "y": y}])
    for c in cells[1:]:
        x1, y1 = tj_xy(page, c)
        for k in range(1, steps + 1):
            pi_touch(cdp, "touchMove", [{"x": x + (x1 - x) * k / steps, "y": y + (y1 - y) * k / steps}])
        x, y = x1, y1
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(60)


# a place along the way through and a square next to it where a step is not allowed: track already
# there (not the square before), a station out of its turn, or the last station too early
TJ_BLOCKED_JS = """async () => {
  const R = await import('./games/treintje/rules.js');
  const s = window.__bubbels.treintje.state();
  const p = { w: s.w, h: s.h, nums: s.nums, walls: s.walls };
  for (let k = 1; k < s.solution.length - 3; k++) {
    const path = s.solution.slice(0, k + 1);
    for (const j of R.neighbours(p, path[k])) {
      if (j === s.solution[k + 1] || j === path[k - 1]) continue;
      const why = R.whyNot(p, path, j);
      if (why === 'used' || why === 'order' || why === 'early') return { k, j, why, next: R.nextStation(p, path) };
    }
  }
  return null;
}"""


def treintje_flow(browser, base, problems):
    """Treintje at 390x844 by real drags: the tile in Puzzels opens the menu with the three ages,
    6-7 and 8-10 in the fold offering only OK on the web; a 3-5 puzzle laid by real drags with one
    blocked step first (nothing happens, a line says why) and one take-back by dragging back, the
    last part by a finger; the little train rides from station 1 to the last; the end card, saved
    per age, "Nog een" gives the next puzzle; back + keep playing with the track kept, the Android
    back button; no voice, nothing from outside."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    name = page.inner_text("#tile-treintje .tile-name").strip()
    if name != "Treintje":
        problems.append(f"treintje: the tile says {name!r}")
    if page.evaluate("document.querySelector('#tile-treintje').closest('.tile-group').querySelector('.group-name').textContent") != "Puzzels":
        problems.append("treintje: the tile is not in the Puzzels section")
    page.locator("#tile-treintje").scroll_into_view_if_needed()
    page.locator("#tile-treintje").screenshot(path=str(SHOTS / "treintje-tile.png"))
    page.locator("#tile-treintje").tap()
    page.wait_for_timeout(200)
    if where(page) != ["treintje-menu", False]:
        problems.append(f"treintje: the tile opened {where(page)}")
    ages = page.eval_on_selector_all("#treintje-menu .tj-age", "els => els.map(e => [e.dataset.age, e.classList.contains('locked'), !!e.closest('details.full-fold')])")
    if ages != [["a3", False, False], ["a6", True, True], ["a8", True, True]]:
        problems.append(f"treintje: the age cards are {ages}")
    page.screenshot(path=str(SHOTS / "treintje-menu-390x844.png"), full_page=True)
    for age in ("a6", "a8"):
        choose(page, f"#treintje-menu .tj-age[data-age='{age}']", tap=True)
        page.wait_for_timeout(150)
        if card_buttons(page) != ["Oké"]:
            problems.append(f"treintje: the locked age {age} offers {card_buttons(page)}, not the web's OK")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
        if where(page) != ["treintje-menu", False] or tj_state(page):
            problems.append(f"treintje: after OK on {age}: {where(page)}")

    # a 3-5 puzzle: the how-to card first
    page.locator("#treintje-menu .tj-age[data-age='a3']").tap()
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=8000)
    if page.inner_text("#ov-title").strip() != "Leg het spoor":
        problems.append(f"treintje: the first puzzle opens with {page.inner_text('#ov-title')!r}")
    page.screenshot(path=str(SHOTS / "treintje-how-390x844.png"))
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    st = tj_state(page)
    if not st or st["age"] != "a3" or (st["w"], st["h"]) != (4, 4) or st["path"] != [st["nums"].index(1)]:
        problems.append(f"treintje: the 3-5 puzzle starts as {st}")
        ctx.close()
        return
    if not 4 <= max(st["nums"]) <= 6:
        problems.append(f"treintje: a 3-5 puzzle with {max(st['nums'])} stations")
    if st["cell"] < 44:
        problems.append(f"treintje: squares of {st['cell']} px at 390x844")
    # a puzzle with a step that is not allowed on the way (the "andere puzzel" button otherwise)
    blocked = page.evaluate(TJ_BLOCKED_JS)
    for _ in range(25):
        if blocked:
            break
        seed = tj_state(page)["seed"]
        page.locator("#treintje-new").tap()
        page.wait_for_function(f"window.__bubbels.treintje.state().seed !== {seed} && document.querySelector('#overlay').hidden", timeout=8000)
        blocked = page.evaluate(TJ_BLOCKED_JS)
    if not blocked:
        problems.append("treintje: no 3-5 puzzle with a blocked step in 25 tries")
        ctx.close()
        return
    st = tj_state(page)
    # trains need walls (Mark, 1 Dec 2026): every 3-5 puzzle has fences now; a real drag into one
    # lays nothing, the line says why and the fence shakes
    if len(st["walls"]) != 2:
        problems.append(f"treintje: a 3-5 puzzle with {len(st['walls'])} fences, want 2")
    sol = st["solution"]
    fence = next(((kk, b if a == sol[kk] else a) for kk in range(len(sol) - 1) for a, b in st["walls"] if sol[kk] in (a, b) and (b if a == sol[kk] else a) not in sol[: kk + 1]), None)
    if fence:
        kk, other = fence
        tj_drag(page, sol[: kk + 1])
        tj_drag(page, [sol[kk], other])
        status = page.inner_text("#tj-status")
        bumped = page.evaluate("window.__bubbels.treintje.bumped()")
        if tj_state(page)["path"] != sol[: kk + 1] or status != "Daar staat een hekje." or not bumped:
            problems.append(f"treintje: a drag into the fence by {sol[kk]} laid {tj_state(page)['path']}, says {status!r}, shook {bumped}")
        page.screenshot(path=str(SHOTS / "treintje-fence-390x844.png"))
        tj_drag(page, [sol[kk]] + sol[kk - 1:: -1] if kk else [sol[0]])  # all the way back to station 1
        if tj_state(page)["path"] != sol[:1]:
            problems.append(f"treintje: dragging back to station 1 left {tj_state(page)['path']}")
    else:
        problems.append(f"treintje: no fence beside the way through in {st['walls']}")
    sol, k, j = st["solution"], blocked["k"], blocked["j"]
    tj_drag(page, sol[: k + 1])
    if tj_state(page)["path"] != sol[: k + 1]:
        problems.append(f"treintje: dragging the first {k + 1} squares laid {tj_state(page)['path']}")
    tj_drag(page, [sol[k], j])  # not allowed: nothing happens
    status = page.inner_text("#tj-status")
    want = {"used": "Daar ligt al spoor.", "order": f"Eerst station {blocked['next']}!", "early": "Het laatste station komt als laatste."}[blocked["why"]]
    if tj_state(page)["path"] != sol[: k + 1] or status != want:
        problems.append(f"treintje: the blocked step ({blocked['why']}) laid {tj_state(page)['path']}, says {status!r}")
    page.screenshot(path=str(SHOTS / "treintje-blocked-390x844.png"))
    tj_drag(page, sol[k: k + 3])
    tj_drag(page, [sol[k + 2], sol[k + 1]])  # dragging back takes one square back
    if tj_state(page)["path"] != sol[: k + 2]:
        problems.append(f"treintje: the take-back left {tj_state(page)['path']}, want {sol[: k + 2]}")
    page.screenshot(path=str(SHOTS / "treintje-half-390x844.png"))
    # the rest by a finger, then the little train rides
    tj_touch_drag(page, cdp, sol[k + 1:])
    st = tj_state(page)
    if not st["done"] or st["path"] != sol:
        problems.append(f"treintje: the whole track by a finger: done={st['done']} path={st['path']}")
    else:
        a = page.evaluate("window.__bubbels.treintje.trainAt()")
        page.wait_for_timeout(700)
        b = page.evaluate("window.__bubbels.treintje.trainAt()")
        if not tj_state(page)["riding"] or not a or not b or abs(a[0] - b[0]) + abs(a[1] - b[1]) < 4:
            problems.append(f"treintje: the train does not ride ({a} -> {b}, riding {tj_state(page)['riding']})")
        page.screenshot(path=str(SHOTS / "treintje-ride-390x844.png"))
        page.wait_for_function("window.__bubbels.treintje.state().arrived", timeout=8000)
        end = page.evaluate(f"window.__bubbels.treintje.at({sol[-1]})")
        b = page.evaluate("window.__bubbels.treintje.trainAt()")
        if abs(b[0] - end[0]) > st["cell"] or abs(b[1] - end[1]) > st["cell"]:
            problems.append(f"treintje: the train stopped at {b}, the last station is at {end}")
        page.screenshot(path=str(SHOTS / "treintje-done-390x844.png"))
        page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
        if page.inner_text("#ov-title").strip() != "Tuut tuut!" or card_buttons(page) != ["Nog een", "Menu"]:
            problems.append(f"treintje: the end card {page.inner_text('#ov-title')!r} {card_buttons(page)}")
        if page.evaluate("window.__bubbels.treintje.solved()") != {"a3": 1}:
            problems.append(f"treintje: saved {page.evaluate('window.__bubbels.treintje.solved()')}")
        if page.evaluate("window.__bubbels.save().games.treintje.lastAge") != "a3":
            problems.append("treintje: the last age is not saved")
        page.screenshot(path=str(SHOTS / "treintje-win-390x844.png"))
        seed = st["seed"]
        page.click("#ov-buttons button >> nth=0")
        page.wait_for_function(f"window.__bubbels.treintje.state().seed !== {seed} && document.querySelector('#overlay').hidden", timeout=8000)
        st = tj_state(page)
        if st["done"] or len(st["path"]) != 1 or st["age"] != "a3":
            problems.append(f"treintje: Nog een started {st}")
    # a tap on the track takes it back to there (a real tap), then on; back + keep playing with the
    # track kept; the Android back button
    sol = tj_state(page)["solution"]
    tj_drag(page, sol[:5])
    x, y = tj_xy(page, sol[1])
    page.touchscreen.tap(x, y)
    page.wait_for_timeout(80)
    if tj_state(page)["path"] != sol[:2]:
        problems.append(f"treintje: a tap on the track's second square left {tj_state(page)['path']}, want {sol[:2]}")
    tj_drag(page, sol[1:3])
    page.locator("#treintje-back").tap()
    page.wait_for_timeout(150)
    if where(page) != ["treintje-menu", False] or not page.is_visible("#treintje-continue") or page.inner_text("#treintje-continue").strip() != "Verder spelen":
        problems.append(f"treintje: back from a puzzle went to {where(page)} without Verder spelen")
    if "1 gelegd" not in page.inner_text("#treintje-menu .tj-age[data-age='a3']"):
        problems.append("treintje: the 3-5 card does not say 1 gelegd")
    page.locator("#treintje-continue").tap()
    page.wait_for_timeout(150)
    if where(page) != ["treintje", False] or tj_state(page)["path"] != sol[:3]:
        problems.append(f"treintje: Verder spelen opened {where(page)} with {tj_state(page)['path']}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["treintje-menu", False]:
        problems.append(f"treintje: the Android back button on a puzzle went to {where(page)}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"treintje: back from the menu went to {where(page)}")
    # one fast move from station 1 over station 2 onto station 4: station 2 is laid and the line
    # names station 3 (the hint is made from the path after the move); a new puzzle clears it
    page.locator("#tile-treintje").tap()
    page.wait_for_timeout(150)
    page.evaluate(f"window.__bubbels.treintje.load({json.dumps(TJ_FAST)})")
    page.wait_for_timeout(100)
    (x0, y0), (x2, y2) = tj_xy(page, 0), tj_xy(page, 2)
    page.mouse.move(x0, y0)
    page.mouse.down()
    page.mouse.move(x2, y2, steps=1)
    page.mouse.up()
    page.wait_for_timeout(60)
    if tj_state(page)["path"] != [0, 1] or page.inner_text("#tj-status") != "Eerst station 3!":
        problems.append(f"treintje: a fast move onto station 4 laid {tj_state(page)['path']} and says {page.inner_text('#tj-status')!r}, want [0, 1] and 'Eerst station 3!'")
    page.evaluate(f"window.__bubbels.treintje.load({json.dumps(TJ_FAST)})")
    page.wait_for_timeout(60)
    if page.inner_text("#tj-status") != "Leg spoor naar station 2" or page.evaluate("document.querySelector('#tj-status').classList.contains('why') || window.__bubbels.treintje.hinting()"):
        problems.append(f"treintje: a new puzzle keeps the old hint: {page.inner_text('#tj-status')!r}")
    if page.locator("audio").count() or page.evaluate("typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking"):
        problems.append("treintje: something speaks")
    if errors:
        problems.append(f"treintje: page errors {errors[:3]}")
    if foreign:
        problems.append(f"treintje: requests outside the app {foreign[:3]}")
    ctx.close()


# 4 x 3 with stations 1 2 4 in the top row (the way: 0 1 5 4 8 9 10 6 2 3 7 11)
TJ_FAST = {"w": 4, "h": 3, "nums": [1, 2, 4, 0, 0, 0, 0, 0, 0, 3, 0, 5], "solution": [0, 1, 5, 4, 8, 9, 10, 6, 2, 3, 7, 11]}


def treintje_csp(browser, base, problems):
    """Treintje under the real CSP (no bypass): a 3-5 puzzle laid by real drags and the train's
    ride drawn without a single violation; a screenshot of the finished board."""
    ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("document.addEventListener('securitypolicyviolation', (e) => (window.__csp = window.__csp || []).push(`${e.violatedDirective} ${e.blockedURI} ${e.sample || ''}`.trim()))")
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.locator("#tile-treintje").tap()
    page.wait_for_timeout(150)
    page.locator("#treintje-menu .tj-age[data-age='a3']").tap()
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=8000)
    page.click("#ov-buttons button")  # the how-to card
    page.wait_for_timeout(150)
    sol = tj_state(page)["solution"]
    tj_drag(page, sol[:6])
    page.screenshot(path=str(SHOTS / "treintje-csp-half-390x844.png"))
    tj_drag(page, sol[5:])
    # polled from here: wait_for_function evaluates a string in the page, which the real CSP blocks
    for _ in range(80):
        if tj_state(page)["arrived"]:
            break
        page.wait_for_timeout(100)
    else:
        problems.append(f"treintje csp: the train did not arrive ({tj_state(page)})")
    page.locator("#tj-board").screenshot(path=str(SHOTS / "treintje-csp-board-390x844.png"))
    csp = page.evaluate("window.__csp || []")
    if csp:
        problems.append(f"treintje csp: the CSP blocked {csp[:3]}")
    if errors:
        problems.append(f"treintje csp: page errors {errors[:3]}")
    ctx.close()


# a seed per age that gives its biggest board, so every layout is checked at its tightest
TJ_BIG_SEED_JS = """async (age) => {
  const G = await import('./games/treintje/generate.js');
  const big = Math.max(...G.AGES[age].sizes.map((s) => s[0] * s[1]));
  for (let seed = 1; seed < 200; seed++) { const p = G.makePuzzle(age, seed); if (p.w * p.h === big) return seed; }
  return 1;
}"""


def treintje_layouts(browser, base, problems):
    """Every age (the full version) at 320x568, 390x844 in English, 568x320, 844x390 and desktop on
    its biggest board: every square 44 px or more and on screen, the HUD on screen, no sideways
    scroll, a first step by a real drag; the English names (Train Tracks)."""
    for w, h, lang in ((320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "nl"), (1280, 800, "nl")):
        mobile = w < 1000
        label = f"treintje {w}x{h} {lang}"
        ctx = browser.new_context(bypass_csp=True, locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script(OWNED_APP)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        if lang == "en":
            name = page.inner_text("#tile-treintje .tile-name").strip()
            if name != "Train Tracks":
                problems.append(f"{label}: the tile says {name!r}")
        page.click("#tile-treintje")
        page.wait_for_timeout(200)
        if lang == "en":
            title = page.inner_text("#screen-treintje-menu .bar h2").strip()
            cards = page.eval_on_selector_all("#treintje-menu .tj-age .option-title", "els => els.map(e => e.textContent)")
            if title != "Train Tracks" or cards != ["Ages 3-5", "Ages 6-7", "Ages 8-10"]:
                problems.append(f"{label}: the menu says {title!r} {cards}")
        if page.locator("#treintje-menu .locked").count():
            problems.append(f"{label}: something is locked in the full version")
        page.screenshot(path=str(SHOTS / f"treintje-menu-{w}x{h}-{lang}.png"))
        for age in ("a3", "a6", "a8"):
            seed = page.evaluate(TJ_BIG_SEED_JS, age)
            page.evaluate(f"window.__bubbels.treintje.start('{age}', {seed})")
            page.wait_for_timeout(150)
            if where(page)[1]:
                page.click("#ov-buttons button")  # the how-to card
                page.wait_for_timeout(150)
            st = tj_state(page)
            r = page.locator("#tj-board").bounding_box()
            cw, ch = r["width"] / st["w"], r["height"] / st["h"]
            if min(cw, ch) < 43.5:
                problems.append(f"{label} {age} {st['w']}x{st['h']}: squares of {cw:.1f}x{ch:.1f} px")
            if r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                problems.append(f"{label} {age}: the board is off screen ({r})")
            for sel in ("#treintje-back", "#treintje-new", "#tj-status"):
                b = page.locator(sel).bounding_box()
                if not b or b["x"] < -0.5 or b["y"] < -0.5 or b["x"] + b["width"] > w + 0.5 or b["y"] + b["height"] > h + 0.5:
                    problems.append(f"{label} {age}: {sel} not on screen ({b})")
                if sel != "#tj-status" and b and min(b["width"], b["height"]) < 44:
                    problems.append(f"{label} {age}: {sel} is {b['width']:.0f}x{b['height']:.0f}")
            boxes = [(r["x"] + cw * (i % st["w"]), r["y"] + ch * (i // st["w"])) for i in range(st["w"] * st["h"])]
            for i, (x, y) in enumerate(boxes):
                if x < -0.5 or y < -0.5 or x + cw > w + 0.5 or y + ch > h + 0.5:
                    problems.append(f"{label} {age}: square {i} off screen")
                    break
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label} {age}: the page scrolls sideways")
            sol = st["solution"]
            tj_drag(page, sol[:3])
            if tj_state(page)["path"] != sol[:3]:
                problems.append(f"{label} {age}: a real drag laid {tj_state(page)['path']}, want {sol[:3]}")
            page.screenshot(path=str(SHOTS / f"treintje-{age}-{w}x{h}-{lang}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        if errors:
            problems.append(f"{label}: page errors {errors[:3]}")
        ctx.close()



def tj_finger_path(page, sol, cell, cut=0.3):
    """Points for a child's finger along the railway: through the middle of each square, but at a
    turn drawn towards the inside corner (a finger rounds a bend, it does not stop in the middle)."""
    st = tj_state(page)
    w = st["w"]
    pts = []
    for k, c in enumerate(sol):
        x, y = tj_xy(page, c)
        if 0 < k < len(sol) - 1:
            a, b = sol[k - 1], sol[k + 1]
            ax, ay = a % w - c % w, a // w - c // w
            bx, by = b % w - c % w, b // w - c // w
            if (ax, ay) != (-bx, -by):
                x, y = x + (ax + bx) * cut * cell, y + (ay + by) * cut * cell
        pts.append((x, y))
    return pts


def treintje_walls(browser, base, problems):
    """Can a child finish a puzzle with fences? (Mark, 1 Dec 2026: "veel zijn nu onmogelijk op te
    lossen".) At 390x844 in the full version, every age on its biggest board: the fences drawn are
    the puzzle's, each on the side between its two squares; the checker (check.js) in the page finds
    the same one way through; then the whole railway is laid by one real finger that rounds the
    bends, past every fence, and the little train arrives."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(OWNED_APP)
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-treintje")
    page.wait_for_timeout(200)
    for age in ("a3", "a6", "a8"):
        label = f"treintje walls {age}"
        seed = page.evaluate(TJ_BIG_SEED_JS, age)
        page.evaluate(f"window.__bubbels.treintje.start('{age}', {seed})")
        page.wait_for_timeout(150)
        if where(page)[1]:
            page.click("#ov-buttons button")  # the how-to card
            page.wait_for_timeout(150)
        st = tj_state(page)
        drawn = page.eval_on_selector_all("#tj-base .tj-fence", "els => els.map(e => e.dataset.wall)")
        want = sorted(f"{min(a, b)}-{max(a, b)}" for a, b in st["walls"])
        if not st["walls"] or sorted(drawn) != want:
            problems.append(f"{label}: fences drawn {drawn}, the puzzle has {want}")
        # each fence on screen stands on the line between its two squares
        for a, b in st["walls"]:
            box = page.locator(f"#tj-base .tj-fence[data-wall='{min(a, b)}-{max(a, b)}']").bounding_box()
            (ax, ay), (bx, by) = tj_xy(page, a), tj_xy(page, b)
            mx, my = (ax + bx) / 2, (ay + by) / 2
            cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            if abs(cx - mx) > 2 or abs(cy - my) > 2:
                problems.append(f"{label}: fence {a}-{b} drawn at ({cx:.0f}, {cy:.0f}), its side is at ({mx:.0f}, {my:.0f})")
        found = page.evaluate("""async () => {
          const C = await import('./games/treintje/check.js');
          const s = window.__bubbels.treintje.state();
          return C.solve({ w: s.w, h: s.h, nums: s.nums, walls: s.walls }).path;
        }""")
        if found != st["solution"]:
            problems.append(f"{label}: the checker found {found}, the puzzle's way is {st['solution']}")
        pts = tj_finger_path(page, st["solution"], st["cell"])
        pi_touch(cdp, "touchStart", [{"x": pts[0][0], "y": pts[0][1]}])
        (px, py), half = pts[0], len(pts) // 2
        for k, (x1, y1) in enumerate(pts[1:], 1):
            for i in range(1, 5):
                pi_touch(cdp, "touchMove", [{"x": px + (x1 - px) * i / 4, "y": py + (y1 - py) * i / 4}])
            px, py = x1, y1
            if k == half:
                page.screenshot(path=str(SHOTS / f"treintje-walls-{age}-half-390x844.png"))
        pi_touch(cdp, "touchEnd", [])
        page.wait_for_timeout(100)
        st2 = tj_state(page)
        if not st2["done"] or st2["path"] != st["solution"]:
            problems.append(f"{label} {st['w']}x{st['h']} seed {seed}: one finger laid {len(st2['path'])} of {len(st['solution'])} squares, done={st2['done']}")
        else:
            for _ in range(80):
                if tj_state(page)["arrived"]:
                    break
                page.wait_for_timeout(100)
            else:
                problems.append(f"{label}: the train did not arrive")
            page.screenshot(path=str(SHOTS / f"treintje-walls-{age}-390x844.png"))
        page.wait_for_timeout(800)
        page.evaluate("window.__bubbels.back()")
        page.wait_for_timeout(150)
    # always finishable (Mark, 3 Dec 2026): 8-10 seed 1, a wrong second step up beside the fence 21-22
    # by a real finger; when it lets go the orange ring marks square 29 and the line says to go back;
    # a tap on 29 takes the track back and the ring is gone
    page.evaluate("window.__bubbels.treintje.start('a8', 1)")
    page.wait_for_timeout(150)
    if where(page)[1]:
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    tj_touch_drag(page, cdp, [36, 29, 22])
    page.wait_for_timeout(100)
    st = tj_state(page)
    ring = page.locator("#tj-headmark .tj-back").count()
    line = page.inner_text("#tj-status").strip()
    if st["path"] != [36, 29, 22] or st["back"] != 2 or ring != 1 or "oranje rondje" not in line:
        problems.append(f"treintje lost track: path {st['path']}, back {st['back']}, ring {ring}, line {line!r}")
    page.screenshot(path=str(SHOTS / "treintje-lost-a8-390x844.png"))
    x, y = tj_xy(page, 29)
    pi_touch(cdp, "touchStart", [{"x": x, "y": y}])
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(100)
    st = tj_state(page)
    if st["path"] != [36, 29] or st["back"] != 0 or page.locator("#tj-headmark .tj-back").count():
        problems.append(f"treintje lost track: after a tap on the ring the path is {st['path']}, back {st['back']}")
    if errors:
        problems.append(f"treintje walls: page errors {errors[:3]}")
    ctx.close()


def ke_state(page):
    return page.evaluate("window.__bubbels.keuken.state()")


def ke_wait(page, cond_js, timeout=8000):
    """Poll the page (page.evaluate works under the real CSP, wait_for_function does not)."""
    end = time.time() + timeout / 1000
    while time.time() < end:
        if page.evaluate(cond_js):
            return True
        page.wait_for_timeout(80)
    return False


def ke_next(page, i):
    if not ke_wait(page, f"(() => {{ const s = window.__bubbels.keuken.state(); return s.i > {i} || s.done; }})()"):
        raise AssertionError(f"keuken: question {i + 1} did not move on ({ke_state(page)})")


def ke_tap(page, oid):
    """A real tap on an option, which must be on screen and enabled."""
    loc = page.locator(f"#ke-options .ke-opt[data-id='{oid}']")
    if loc.is_disabled():
        raise AssertionError(f"keuken: option {oid} is disabled")
    if page.evaluate("navigator.maxTouchPoints > 0"):
        loc.tap()
    else:
        loc.click()  # desktop: the mouse


def ke_todo(st):
    q = st["q"]
    if q["kind"] == "fill":
        return [i for i in q["need"] if i not in st["placed"]]
    if q["kind"] == "steps":
        return [s for s in q["steps"] if s not in st["placed"]]
    return [q["answer"]] if not st["placed"] else []


def ke_t(page, key):
    """A string of the page's language, as the game reads it."""
    return page.evaluate("async (k) => (await import('./js/i18n.js')).t(k)", key).replace("\u00ad", "")


def ke_say(page):
    """What the cook says now (its bubble)."""
    return page.inner_text("#ke-say").replace("\u00ad", "").strip()


def ke_wrong_of(q):
    """An option that does not fit (for steps: a later step)."""
    if q["kind"] == "fill":
        return next(o for o in q["options"] if o not in q["need"])
    if q["kind"] == "steps":
        return q["steps"][-1]
    return next(o for o in q["options"] if o != q["answer"])


def ke_play_right(page, real=True):
    st = ke_state(page)
    for oid in ke_todo(st):
        if real:
            ke_tap(page, oid)
        else:
            page.evaluate(f"window.__bubbels.keuken.tap('{oid}')")


def ke_context(browser, base, w=390, h=844, lang="nl", owned=False, csp=False):
    mobile = w < 1000
    args = dict(locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
    if not csp:
        args["bypass_csp"] = True
    ctx = browser.new_context(**args)
    if owned:
        ctx.add_init_script(OWNED_APP)
    if csp:
        ctx.add_init_script("document.addEventListener('securitypolicyviolation', (e) => (window.__csp = window.__csp || []).push(`${e.violatedDirective} ${e.blockedURI} ${e.sample || ''}`.trim()))")
    page = ctx.new_page()
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if owned:
        page.wait_for_function("window.__bubbels.full()", timeout=8000)
    return ctx, page, errors, foreign


def ke_skip_how(page):
    page.wait_for_timeout(150)
    if where(page)[1]:
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)


def keuken_flow(browser, base, problems):
    """Keukentje at 390x844 with real taps: the tile in Leren opens the menu, a locked tier offers only
    OK on the web; round t1-1 (after the how-to card) played to the end: one wrong ingredient first (it
    bounces back with "Dat hoort bij ...", counted once, greyed), the dish fills up bowl by bowl and is
    ready; 2 stars saved; the next round with two wrong taps (the help glows on what is left), the
    Android back button and "keep playing" with the bowls kept; the end of the free part offers only OK
    and lands on the menu with the save kept; no voice, nothing from outside. The cook (a bear in a
    chef's hat) says it all in its bubble: the greeting with the task, a wrong ingredient ("Hmm, kaas?
    Dat hoort bij de tosti!"), each right one with a bob ("Fijn! Nu hebben we ..."), the dish ready
    ("Klaar! Eet smakelijk!") with a stir. Then the full version: a 6-7 "which dish?" round and an 8-10
    round (steps in order, where from, the odd one out) by real taps, each kind greeted with its own
    question and with one tap that does not fit first."""
    ctx, page, errors, foreign = ke_context(browser, base)
    name = page.inner_text("#tile-keuken .tile-name").replace("­", "").strip()
    if name != "Keukentje":
        problems.append(f"keuken: the tile says {name!r}")
    if page.evaluate("document.querySelector('#tile-keuken').closest('.tile-group').querySelector('.group-name').textContent") != "Leren":
        problems.append("keuken: the tile is not in the Leren section")
    page.locator("#tile-keuken").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "keuken-home-390x844.png"))
    page.locator("#tile-keuken").tap()
    page.wait_for_timeout(200)
    if where(page) != ["keuken-menu", False]:
        problems.append(f"keuken: the tile opened {where(page)}")
    locked = page.locator("#keuken-menu .level-cell.locked:not(.random-btn)").count()
    if locked != 6:
        problems.append(f"keuken: {locked} rounds locked on the web, expected 6 (6-7 and 8-10)")
    if page.locator("#keuken-menu details.full-fold").count() != 1:
        problems.append("keuken: the locked rounds are not in the Volledige versie fold")
    page.screenshot(path=str(SHOTS / "keuken-menu-390x844.png"), full_page=True)
    choose(page, "#keuken-menu .level-cell[data-round='t2-1']", tap=True)
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"keuken: a locked round offers {card_buttons(page)}, not the web's OK")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if where(page) != ["keuken-menu", False] or ke_state(page):
        problems.append(f"keuken: after OK on a locked round: {where(page)}")

    # round t1-1 by real taps
    choose(page, "#keuken-menu .level-cell[data-round='t1-1']", tap=True)
    page.wait_for_timeout(200)
    if not page.is_visible("#overlay"):
        problems.append("keuken: no how-to card on the first round")
    else:
        page.screenshot(path=str(SHOTS / "keuken-how-390x844.png"))
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    # the cook greets with the task, in its bubble beside it
    q0 = ke_state(page)["q"]
    hello = ke_say(page)
    want = f"Hoi! We maken {ke_t(page, 'keuken.make.' + q0['dish'])}. Wat hebben we nodig?"
    if hello != want:
        problems.append(f"keuken t1-1: the cook greets {hello!r}, not {want!r}")
    if not page.is_visible("#ke-cook svg") or not page.is_visible(".ke-bubble"):
        problems.append("keuken t1-1: no cook or bubble")
    page.screenshot(path=str(SHOTS / "keuken-greet-390x844.png"))
    for i in range(6):
        st = ke_state(page)
        q = st["q"]
        label = f"keuken t1-1 q{i + 1} {q['dish']}"
        if i and (ke_say(page).startswith("Hoi") or "Wat hebben we nodig?" not in ke_say(page)):
            problems.append(f"{label}: the cook starts with {ke_say(page)!r}")
        if q["kind"] != "fill" or len(q["options"]) != 6 or not 2 <= len(q["need"]) <= 3:
            problems.append(f"{label}: a 3-5 question {q['kind']} with {len(q['options'])} pictures and {len(q['need'])} bowls")
        bowls = page.locator("#ke-bowls .ke-bowl").count()
        if bowls != len(q["need"]) or page.locator("#ke-bowls .ke-bowl.full").count():
            problems.append(f"{label}: {bowls} bowls at the start")
        if i == 0:
            wrong = ke_wrong_of(q)
            ke_tap(page, wrong)
            page.wait_for_timeout(120)
            st = ke_state(page)
            status = ke_say(page)
            some = ke_t(page, "keuken.some." + wrong)
            if st["mistakes"] != 1 or st["placed"] or wrong not in st["tried"] or not status.startswith(f"Hmm, {some}? Dat hoort bij "):
                problems.append(f"{label}: after a wrong ingredient mistakes={st['mistakes']} placed={st['placed']} the cook says {status!r}")
            if "happy" in (page.get_attribute("#ke-cook", "class") or ""):
                problems.append(f"{label}: the cook bobs after a wrong ingredient")
            if not page.locator(f"#ke-options .ke-opt[data-id='{wrong}']").is_disabled():
                problems.append(f"{label}: the wrong ingredient can be tapped again")
            if "bounce" not in (page.get_attribute(f"#ke-options .ke-opt[data-id='{wrong}']", "class") or ""):
                problems.append(f"{label}: the wrong ingredient does not bounce back")
            page.screenshot(path=str(SHOTS / "keuken-wrong-390x844.png"))
        todo = ke_todo(ke_state(page))
        for k, oid in enumerate(todo):
            ke_tap(page, oid)
            page.wait_for_timeout(60)
            full = page.locator("#ke-bowls .ke-bowl.full").count()
            if full != k + 1:
                problems.append(f"{label}: {full} bowls full after {k + 1} right taps")
            if k == 0 and i == 0:
                art = ke_t(page, "keuken.art." + oid)
                bob = page.locator("#ke-cook svg").evaluate("e => getComputedStyle(e).animationName")
                if ke_say(page) != f"Fijn! Nu hebben we {art}." or bob != "ke-bob":
                    problems.append(f"{label}: a right ingredient: the cook says {ke_say(page)!r} and bobs {bob!r}")
                page.wait_for_timeout(400)
                page.screenshot(path=str(SHOTS / "keuken-right-390x844.png"))
        page.wait_for_timeout(120)
        cook = page.get_attribute("#ke-cook", "class") or ""
        if "ready" not in (page.get_attribute("#ke-show", "class") or "") or ke_say(page) != "Klaar! Eet smakelijk!" or "ready" not in cook:
            problems.append(f"{label}: the dish is not ready: {page.get_attribute('#ke-show', 'class')} {ke_say(page)!r} cook {cook!r}")
        if i == 0:
            stir = page.locator("#ke-cook .ke-cook-spoon").evaluate("e => getComputedStyle(e).animationName")
            hat = page.locator("#ke-cook .ke-cook-hat").evaluate("e => getComputedStyle(e).animationName")
            if stir != "ke-stir" or hat != "ke-wobble":
                problems.append(f"{label}: the dish is ready but the cook does not stir ({stir!r}) or wobble its hat ({hat!r})")
            page.wait_for_timeout(500)
            page.screenshot(path=str(SHOTS / "keuken-ready-390x844.png"))
        ke_next(page, i)
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    page.screenshot(path=str(SHOTS / "keuken-win-390x844.png"))
    got = page.evaluate("window.__bubbels.keuken.stars()")
    if page.inner_text("#ov-title").strip() != "Goed gedaan!" or got.get("t1-1") != 2:
        problems.append(f"keuken: t1-1 with one mistake ended {page.inner_text('#ov-title')!r}, stars {got}")
    if card_buttons(page) != ["Volgende ronde", "Nog een keer", "Rondes"]:
        problems.append(f"keuken: the end card offers {card_buttons(page)}")

    # the next round: two wrong taps make the help glow; one right; back (Android) and keep playing
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(200)
    st = ke_state(page)
    if st["roundId"] != "t1-2" or st["i"] != 0:
        problems.append(f"keuken: Volgende ronde started {st['roundId']}")
    q = st["q"]
    wrongs = [o for o in q["options"] if o not in q["need"]][:2]
    for w in wrongs:
        ke_tap(page, w)
        page.wait_for_timeout(80)
    st = ke_state(page)
    glow = sorted(page.eval_on_selector_all("#ke-options .ke-opt.help", "els => els.map(e => e.dataset.id)"))
    if not st["help"] or glow != sorted(q["need"]) or st["mistakes"] != 1:
        problems.append(f"keuken t1-2: after two wrong taps help={st['help']} glowing {glow} (want {sorted(q['need'])}), mistakes {st['mistakes']}")
    page.screenshot(path=str(SHOTS / "keuken-help-390x844.png"))
    ke_tap(page, q["need"][0])
    page.wait_for_timeout(80)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    if where(page) != ["keuken-menu", False] or not page.is_visible("#keuken-continue") or page.inner_text("#keuken-continue").strip() != "Verder spelen":
        problems.append(f"keuken: back from a round went to {where(page)} without Verder spelen")
    page.locator("#keuken-continue").tap()
    page.wait_for_timeout(150)
    st2 = ke_state(page)
    if where(page) != ["keuken", False] or st2["i"] != 0 or st2["placed"] != [q["need"][0]] or page.locator("#ke-bowls .ke-bowl.full").count() != 1:
        problems.append(f"keuken: Verder spelen opened {where(page)} with {st2['placed']}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    page.evaluate("window.__bubbels.back()")  # the menu goes home
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"keuken: back from the menu went to {where(page)}")

    # the end of the free part: "Meer rondes" offers only OK on the web, and lands on the menu
    page.locator("#tile-keuken").click()
    page.evaluate("window.__bubbels.keuken.start('t1-3')")
    page.wait_for_timeout(150)
    for i in range(6):
        ke_play_right(page, real=False)
        ke_next(page, i)
    if "laatste gratis" not in page.inner_text("#ov-text"):
        problems.append(f"keuken: the end of t1-3 says {page.inner_text('#ov-text')!r}")
    if web_offer_ok(page, "keuken t1-3", "keuken-menu", problems):
        if page.evaluate("window.__bubbels.keuken.stars()").get("t1-3") != 3:
            problems.append(f"keuken: t1-3 not saved ({page.evaluate('window.__bubbels.keuken.stars()')})")
    if page.locator("audio").count() or page.evaluate("typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking"):
        problems.append("keuken: something speaks")
    if errors:
        problems.append(f"keuken: page errors {errors[:3]}")
    if foreign:
        problems.append(f"keuken: requests outside the app {foreign[:3]}")
    ctx.close()

    # the full version: a 6-7 round with "which dish?" and an 8-10 round, by real taps
    ctx, page, errors, foreign = ke_context(browser, base, owned=True)
    page.locator("#tile-keuken").tap()
    page.wait_for_timeout(200)
    if page.locator("#keuken-menu .locked").count():
        problems.append("keuken: something is locked in the full version")
    seen = set()
    for rid in ("t2-1", "t3-1"):
        page.locator(f"#keuken-menu .level-cell[data-round='{rid}']").tap()
        ke_skip_how(page)
        for i in range(6):
            st = ke_state(page)
            q = st["q"]
            kind = q["kind"]
            label = f"keuken {rid} q{i + 1} {kind}"
            ask = {"fill": "Zoek alles wat erin hoort.", "which": "Wat kunnen we hiermee maken?", "from": "Weet jij waar ", "steps": "Wat doen we eerst?", "odd": "Welke hoort er niet bij?"}[kind]
            if ask not in ke_say(page) or (i == 0) != ke_say(page).startswith("Hoi! "):
                problems.append(f"{label}: the cook asks {ke_say(page)!r}")
            if kind not in seen and kind != "fill":
                wrong = ke_wrong_of(q)
                ke_tap(page, wrong)
                page.wait_for_timeout(120)
                st = ke_state(page)
                status = ke_say(page)
                want = {"which": "Hmm, geen ", "steps": "Dat komt later", "from": "", "odd": "ook"}[kind]
                if st["mistakes"] < 1 or st["placed"] or want not in status or not status.strip():
                    problems.append(f"{label}: after a tap that does not fit: mistakes={st['mistakes']} placed={st['placed']} status={status!r}")
                page.screenshot(path=str(SHOTS / f"keuken-{kind}-wrong-390x844.png"))
            elif kind == "fill" and kind not in seen:
                if len(q["options"]) != 8 or len(q["need"]) < 4:
                    problems.append(f"{label}: {len(q['options'])} pictures, {len(q['need'])} bowls")
            for k, oid in enumerate(ke_todo(ke_state(page))):
                ke_tap(page, oid)
                page.wait_for_timeout(60)
                if kind == "steps" and page.locator("#ke-bowls .ke-slot.full").count() != k + 1:
                    problems.append(f"{label}: {page.locator('#ke-bowls .ke-slot.full').count()} steps placed after {k + 1} taps")
            page.wait_for_timeout(150)
            if kind not in seen:
                page.screenshot(path=str(SHOTS / f"keuken-{kind}-done-390x844.png"))
            if not ke_state(page)["waiting"]:
                problems.append(f"{label}: the right answers did not end the question ({ke_state(page)})")
            seen.add(kind)
            ke_next(page, i)
        page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
        page.click("#ov-buttons button >> text=Rondes")
        page.wait_for_timeout(150)
    if seen != {"fill", "which", "from", "steps", "odd"}:
        problems.append(f"keuken: the full rounds showed only {sorted(seen)}")
    got = page.evaluate("window.__bubbels.keuken.stars()")
    if not got.get("t2-1") or not got.get("t3-1"):
        problems.append(f"keuken: t2-1 and t3-1 not saved ({got})")
    # a random round, counted per tier
    page.evaluate("window.__bubbels.keuken.random('t3', 7)")
    ke_skip_how(page)
    for i in range(6):
        ke_play_right(page, real=False)
        ke_next(page, i)
    done = page.evaluate("window.__bubbels.keuken.saved()")
    if (done.get("random") or {}).get("t3") != 1 or done.get("lastTier") != "t3" or not (done.get("howSeen") or {}).get("t3"):
        problems.append(f"keuken: the save after a random round is {done}")
    if errors:
        problems.append(f"keuken full: page errors {errors[:3]}")
    if foreign:
        problems.append(f"keuken full: requests outside the app {foreign[:3]}")
    ctx.close()


# a seed per tier and kind whose first question is that kind (a random round starts with it)
KE_SEED_JS = """async ([tier, kind]) => {
  const R = await import('./games/keuken/rules.js');
  for (let seed = 1; seed < 500; seed++) { const q = R.makeRound({ tier, seed })[0]; if (q.kind === kind && (kind !== 'fill' || tier !== 't2' || q.need.length === 5) && (kind !== 'steps' || q.steps.length === 4)) return seed; }
  return 1;
}"""


# the lines the cook may say that are longest, and those with the longest word (which a narrow bubble
# must break): every line of 60 rounds per tier, every option tapped first (wrong ones with the help)
KE_LONG_JS = r"""async () => {
  const R = await import('./games/keuken/rules.js');
  const I = await import('./js/i18n.js');
  const all = new Map();
  const add = (l) => all.set(JSON.stringify(l), l);
  for (const tier of R.TIER_IDS) for (let s = 1; s <= 60; s++) R.makeRound({ tier, seed: s }).forEach((q, i) => {
    add(R.cookLine(q, { say: 'hello', i, tier }));
    for (const id of q.options) {
      const res = R.tapOption(q, R.startState(), id);
      if (res.ok !== null) add(R.cookLine(q, { say: 'try', res, id, help: !res.ok }));
    }
  });
  const text = (l) => R.lineText(l, I.t).replace(/\u00ad/g, '');
  const word = (l) => Math.max(...text(l).split(/\s+/).map((w) => w.length));
  const lines = [...all.values()];
  const longest = [...lines].sort((a, b) => text(b).length - text(a).length).slice(0, 2);
  const widest = [...lines].sort((a, b) => word(b) - word(a) || text(b).length - text(a).length).slice(0, 2);
  return [...longest, ...widest].map((line) => ({ line, text: text(line) }));
}"""


def keuken_layouts(browser, base, problems):
    """Every kind of question (the full version) at 320x568, 390x844 in English, 568x320, 844x390 and
    desktop: every target (the back button, every picture) 48 px or more, on screen and not
    overlapping, the bowls or slots and the dish on screen, no sideways scroll, no label spilling out;
    the English names (Little Kitchen). The cook and its bubble inside the kitchen, the cook 48 px or
    more, neither covering the back button, a picture, a bowl or slot, the dish or its name, nor each
    other, and the line inside its bubble: the greeting, two taps that do not fit (with the help), the
    fact after a right "where from?", and the lines pinned from every line of 60 rounds per tier (the
    two longest, with the yeast fact, and the two with the longest word, the stamppot lines) with the
    dish still 48 px or more."""
    cases = (("t1", "fill"), ("t2", "fill"), ("t2", "which"), ("t3", "from"), ("t3", "steps"), ("t3", "odd"))
    for w, h, lang in ((320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "nl"), (1280, 800, "nl")):
        label0 = f"keuken {w}x{h} {lang}"
        ctx, page, errors, _ = ke_context(browser, base, w, h, lang, owned=True)
        if lang == "en":
            name = page.inner_text("#tile-keuken .tile-name").strip()
            if name != "Little Kitchen":
                problems.append(f"{label0}: the tile says {name!r}")
        page.click("#tile-keuken")
        page.wait_for_timeout(200)
        if lang == "en" and page.inner_text("#screen-keuken-menu .bar h2").strip() != "Little Kitchen":
            problems.append(f"{label0}: the menu says {page.inner_text('#screen-keuken-menu .bar h2')!r}")
        page.screenshot(path=str(SHOTS / f"keuken-menu-{w}x{h}-{lang}.png"))
        pinned = page.evaluate(KE_LONG_JS)
        texts = [p["text"] for p in pinned]
        if lang == "nl" and (not any("schimmeltje" in x for x in texts) or not any("boerenkoolstamppot" in x for x in texts)):
            problems.append(f"{label0}: the pinned lines miss the yeast fact or the stamppot: {texts}")
        for tier, kind in cases:
            label = f"{label0} {tier} {kind}"
            seed = page.evaluate(KE_SEED_JS, [tier, kind])
            page.evaluate(f"window.__bubbels.keuken.random('{tier}', {seed})")
            ke_skip_how(page)
            st = ke_state(page)
            if st["q"]["kind"] != kind:
                problems.append(f"{label}: the round starts with {st['q']['kind']}")
            # one right tap first, so a bowl or slot is full in the picture
            if kind in ("fill", "steps"):
                ke_tap(page, ke_todo(st)[0])
                page.wait_for_timeout(450)
            targets = ["#keuken-back"] + [f"#ke-options .ke-opt >> nth={k}" for k in range(page.locator("#ke-options .ke-opt").count())]
            boxes = []
            for sel in targets:
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"{label}: {sel} not on screen ({r})")
                elif r["width"] < 47.5 or r["height"] < 47.5:
                    problems.append(f"{label}: {sel} only {r['width']:.0f}x{r['height']:.0f} px")
                if r and sel != "#keuken-back":
                    boxes.append((sel, r))
            for a in range(len(boxes)):
                for b in range(a + 1, len(boxes)):
                    ra, rb = boxes[a][1], boxes[b][1]
                    if ra["x"] < rb["x"] + rb["width"] - 0.5 and rb["x"] < ra["x"] + ra["width"] - 0.5 and ra["y"] < rb["y"] + rb["height"] - 0.5 and rb["y"] < ra["y"] + ra["height"] - 0.5:
                        problems.append(f"{label}: {boxes[a][0]} and {boxes[b][0]} overlap")
            show = ["#ke-say", "#ke-cook", ".ke-bubble"]
            if kind != "odd":
                show += ["#ke-show .ke-dish"] + (["#ke-show .ke-name"] if kind != "which" else [])
            if kind == "which" and page.is_visible("#ke-show .ke-name"):
                problems.append(f"{label}: a name under the cover")
            if kind in ("fill", "which", "steps"):
                show += [f"#ke-bowls > div >> nth={k}" for k in range(page.locator("#ke-bowls > div").count())]
            top = page.locator("#ke-top").bounding_box()
            for sel in show:
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"{label}: {sel} not on screen ({r})")
                elif (r["x"] < top["x"] - 0.5 or r["x"] + r["width"] > top["x"] + top["width"] + 0.5 or r["y"] + r["height"] > top["y"] + top["height"] + 0.5):
                    problems.append(f"{label}: {sel} is cut off by the kitchen ({r} in {top})")
                elif sel == "#ke-show .ke-dish" and r["height"] < 48:
                    problems.append(f"{label}: the dish is only {r['height']:.0f} px")
            ke_cook_clear(page, label, problems)
            spill = page.eval_on_selector_all("#ke-options .ke-opt", "els => els.filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1).map(e => e.dataset.id)")
            if spill:
                problems.append(f"{label}: the labels of {spill} spill out of their buttons")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label}: the page scrolls sideways")
            if lang == "en" and page.inner_text("#ke-sub") != "Little Kitchen":
                problems.append(f"{label}: English title {page.inner_text('#ke-sub')!r}")
            page.screenshot(path=str(SHOTS / f"keuken-{tier}-{kind}-{w}x{h}-{lang}.png"))
            # a tap that does not fit, twice (the line with the help), then the right answer
            st = ke_state(page)
            for _ in range(2 if kind != "steps" else 1):
                st = ke_state(page)
                wrong = next((o for o in st["q"]["options"] if o not in st["tried"] and o not in ke_todo(st) and o not in st["placed"]), None)
                if kind == "steps":
                    wrong = ke_todo(st)[-1]
                if wrong:
                    ke_tap(page, wrong)
                    page.wait_for_timeout(120)
            ke_cook_clear(page, f"{label} after a miss", problems)
            if kind == "from":
                ke_play_right(page)
                page.wait_for_timeout(120)
                ke_cook_clear(page, f"{label} the fact", problems)
            page.screenshot(path=str(SHOTS / f"keuken-{tier}-{kind}-said-{w}x{h}-{lang}.png"))
            # the longest lines and the longest words, said in this kitchen
            for k, p in enumerate(pinned):
                page.evaluate("(l) => window.__bubbels.keuken.say(l)", p["line"])
                page.wait_for_timeout(60)
                if ke_say(page) != p["text"]:
                    problems.append(f"{label}: pinned line {p['text']!r} shows as {ke_say(page)!r}")
                ke_cook_clear(page, f"{label} pinned {p['text'][:40]!r}", problems)
                dish = page.locator("#ke-show .ke-dish")
                if kind != "odd" and dish.count() and dish.first.is_visible():
                    r, top = dish.first.bounding_box(), page.locator("#ke-top").bounding_box()
                    if r["height"] < 47.5 or r["y"] + r["height"] > top["y"] + top["height"] + 0.5:
                        problems.append(f"{label}: with {p['text'][:40]!r} the dish is {r['height']:.0f} px or out of the kitchen")
                if tier == "t2" and kind == "fill":
                    page.screenshot(path=str(SHOTS / f"keuken-long-{k}-{w}x{h}-{lang}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        if errors:
            problems.append(f"{label0}: page errors {errors[:3]}")
        ctx.close()


def ke_cook_clear(page, label, problems):
    """The cook and its bubble cover nothing a child taps or looks at, nor each other; the line fits."""
    w, h = page.viewport_size["width"], page.viewport_size["height"]
    cook, bubble = page.locator("#ke-cook").bounding_box(), page.locator(".ke-bubble").bounding_box()
    for who, k in (("the cook", cook), ("the bubble", bubble)):
        if not k or k["x"] < -0.5 or k["y"] < -0.5 or k["x"] + k["width"] > w + 0.5 or k["y"] + k["height"] > h + 0.5:
            problems.append(f"{label}: {who} not on screen ({k})")
            return
    if cook["width"] < 47.5 or cook["height"] < 47.5:
        problems.append(f"{label}: the cook is only {cook['width']:.0f}x{cook['height']:.0f} px")
    things = ["#keuken-back", "#ke-show .ke-dish", "#ke-show .ke-name"]
    things += [f"#ke-options .ke-opt >> nth={k}" for k in range(page.locator("#ke-options .ke-opt").count())]
    things += [f"#ke-bowls > div >> nth={k}" for k in range(page.locator("#ke-bowls > div").count())]
    for sel in things:
        loc = page.locator(sel)
        if not loc.count() or not loc.first.is_visible():
            continue
        r = loc.first.bounding_box()
        for who, k in (("the cook", cook), ("the bubble", bubble)):
            if min(k["x"] + k["width"], r["x"] + r["width"]) - max(k["x"], r["x"]) > 0.5 and min(k["y"] + k["height"], r["y"] + r["height"]) - max(k["y"], r["y"]) > 0.5:
                problems.append(f"{label}: {who} covers {sel}")
    if bubble["x"] + bubble["width"] > cook["x"] + 0.5:
        problems.append(f"{label}: the bubble runs into the cook")
    if page.locator("#ke-say").evaluate("e => e.scrollWidth > e.clientWidth + 1 || e.closest('.ke-bubble').scrollHeight > e.closest('.ke-bubble').clientHeight + 1"):
        problems.append(f"{label}: the cook's line does not fit its bubble: {ke_say(page)!r}")
    if not ke_say(page):
        problems.append(f"{label}: the cook says nothing")


def keuken_motion(browser, base, problems):
    """The cook bobs slowly on a right ingredient and stirs with its hat wobbling when the dish is
    ready; with reduced motion it stands still (the hat and the spoon too)."""
    for reduce in (False, True):
        ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, reduced_motion="reduce" if reduce else "no-preference")
        page = ctx.new_page()
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.evaluate("window.__bubbels.keuken.start('t1-1')")
        ke_skip_how(page)
        anim = lambda sel: page.locator(sel).evaluate("e => getComputedStyle(e).animationName")
        still = anim("#ke-cook svg")
        todo = ke_todo(ke_state(page))
        page.evaluate(f"window.__bubbels.keuken.tap('{todo[0]}')")
        page.wait_for_timeout(80)
        bob, happy = anim("#ke-cook svg"), "happy" in (page.get_attribute("#ke-cook", "class") or "")
        for oid in todo[1:]:
            page.evaluate(f"window.__bubbels.keuken.tap('{oid}')")
        page.wait_for_timeout(80)
        stir, hat = anim("#ke-cook .ke-cook-spoon"), anim("#ke-cook .ke-cook-hat")
        want = ("none",) * 4 if reduce else ("ke-bob", "ke-stir", "ke-wobble")
        got = (bob, stir, hat) if not reduce else (bob, stir, hat, still)
        if still != "none" or not happy or got != want:
            problems.append(f"keuken motion (reduce={reduce}): still={still!r} happy={happy} bob={bob!r} stir={stir!r} hat={hat!r}")
        ctx.close()


def keuken_csp(browser, base, problems):
    """Keukentje under the real CSP (no bypass): round t1-1 played to the end by real taps (one
    wrong ingredient first) without a single violation; a screenshot of a dish being made."""
    ctx, page, errors, foreign = ke_context(browser, base, csp=True)
    page.locator("#tile-keuken").tap()
    page.wait_for_timeout(150)
    page.locator("#keuken-menu .level-cell[data-round='t1-1']").tap()
    ke_skip_how(page)
    for i in range(6):
        st = ke_state(page)
        if i == 0:
            ke_tap(page, ke_wrong_of(st["q"]))
            page.wait_for_timeout(100)
        todo = ke_todo(ke_state(page))
        for k, oid in enumerate(todo):
            ke_tap(page, oid)
            page.wait_for_timeout(60)
            if i == 0 and k == 0:
                page.wait_for_timeout(400)
                page.screenshot(path=str(SHOTS / "keuken-csp-390x844.png"))
        ke_next(page, i)
    if not ke_wait(page, "!document.querySelector('#overlay').hidden"):
        problems.append("keuken csp: no end card")
    if page.evaluate("window.__bubbels.keuken.stars()").get("t1-1") != 2:
        problems.append(f"keuken csp: t1-1 saved {page.evaluate('window.__bubbels.keuken.stars()')}")
    csp = page.evaluate("window.__csp || []")
    if csp:
        problems.append(f"keuken csp: the CSP blocked {csp[:3]}")
    if errors:
        problems.append(f"keuken csp: page errors {errors[:3]}")
    if foreign:
        problems.append(f"keuken csp: requests outside the app {foreign[:3]}")
    ctx.close()


def kk_state(page):
    return page.evaluate("window.__bubbels.kermis.state()")


def kk_btn(page, p, a):
    return page.locator(f"#kk-pads .kk-pad[data-p='{p}'] .kk-ans[data-a='{a}']")


def kk_tap(page, p, a):
    """A real tap on corner p's answer a, which must be on screen and enabled."""
    loc = kk_btn(page, p, a)
    if loc.is_disabled():
        raise AssertionError(f"kermis: answer {a} of corner {p} is disabled ({kk_state(page)})")
    if page.evaluate("navigator.maxTouchPoints > 0"):
        loc.tap()
    else:
        loc.click()


def kk_next(page, i, timeout=8000):
    if not ke_wait(page, f"(() => {{ const s = window.__bubbels.kermis.state(); return s.i > {i} || s.done; }})()", timeout):
        raise AssertionError(f"kermis: question {i + 1} did not move on ({kk_state(page)})")


def kk_say(page):
    return page.inner_text("#kk-say").strip()


def kk_cards(page, n=3):
    """Close the how-to card and the race card (OK, Start!) by real clicks."""
    for _ in range(n):
        page.wait_for_timeout(150)
        if where(page)[1]:
            page.click("#ov-buttons button")
    page.wait_for_timeout(150)


def kk_wrong(q):
    """An answer that does not fit (in tier 3: the word's colour, the Stroop trap, when it differs)."""
    if q["kind"] == "stroop" and q["word"] != q["ink"]:
        return q["word"]
    return next(o for o in q["options"] if o != q["answer"])


def kk_xy(page, p, a):
    r = kk_btn(page, p, a).bounding_box()
    return {"x": r["x"] + r["width"] / 2, "y": r["y"] + r["height"] / 2}


def kk_fingers(cdp, points):
    """Fingers down at once (one touchStart with every point), then all up: real multi-touch."""
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [dict(p, id=k + 1) for k, p in enumerate(points)]})
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


def kermis_flow(browser, base, problems):
    """Kleurenkermis at 390x844 with real taps: the tile in Leren opens the menu; tiers 6-7 and 8-10,
    the race and random rounds offer only OK on the web (in the fold); round t1-1 (after the how-to card)
    played to the end: one wrong answer first (greyed, counted once, "Kijk nog eens", the other one
    glows), the thing turning to its own colour after the answer, 2 stars saved; back (the Android back
    button) + keep playing; the end of the free part offers only OK and lands on the menu with the save
    kept; together with two children (picked by a real tap) the turn goes from corner to corner and a
    tap in the other corner does nothing; no voice, nothing from outside."""
    ctx, page, errors, foreign = ke_context(browser, base)
    name = page.inner_text("#tile-kermis .tile-name").strip()
    if name != "Kleurenkermis":
        problems.append(f"kermis: the tile says {name!r}")
    if page.evaluate("document.querySelector('#tile-kermis').closest('.tile-group').dataset.group") != "learning":
        problems.append("kermis: the tile is not in the Leren section")
    page.locator("#tile-kermis").scroll_into_view_if_needed()
    page.locator("#tile-kermis").tap()
    page.wait_for_timeout(200)
    if where(page) != ["kermis-menu", False]:
        problems.append(f"kermis: the tile opened {where(page)}")
    locked = page.locator("#kermis-menu .level-cell.locked:not(.random-btn)").count()
    if locked != 6:
        problems.append(f"kermis: {locked} rounds locked on the web, expected 6 (6-7 and 8-10)")
    if page.locator("#kermis-menu details.full-fold").count() != 1 or not page.locator("#kermis-menu details.full-fold .kk-mode-race.locked").count():
        problems.append("kermis: the race and the locked rounds are not in the Volledige versie fold")
    page.screenshot(path=str(SHOTS / "kermis-menu-390x844.png"), full_page=True)
    for sel in ("#kermis-menu .level-cell[data-round='t2-1']", "#kermis-menu .kk-mode-race", "#kermis-menu .random-btn"):
        choose(page, sel, tap=True)
        page.wait_for_timeout(150)
        if card_buttons(page) != ["Oké"]:
            problems.append(f"kermis: {sel} offers {card_buttons(page)}, not the web's OK")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
        if where(page) != ["kermis-menu", False] or kk_state(page):
            problems.append(f"kermis: after OK on {sel}: {where(page)}")
    if page.evaluate("window.__bubbels.kermis.saved().lastMode") != "calm":
        problems.append("kermis: the race was picked on the web")

    # round t1-1 alone, by real taps, one wrong answer first
    choose(page, "#kermis-menu .level-cell[data-round='t1-1']", tap=True)
    page.wait_for_timeout(200)
    if not page.is_visible("#overlay"):
        problems.append("kermis: no how-to card on the first round")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if kk_say(page) != "Hoi! Klopt deze kleur?":
        problems.append(f"kermis t1-1: the chameleon greets {kk_say(page)!r}")
    if not page.is_visible("#kk-host svg") or page.locator("#kk-pads .kk-pad").count() != 1:
        problems.append("kermis t1-1: no chameleon, or not one row of buttons for a child alone")
    for i in range(8):
        st = kk_state(page)
        q = st["q"]
        label = f"kermis t1-1 q{i + 1} {q['thing']} in {q['ink']}"
        ink = page.locator("#kk-show .kk-pic").evaluate("e => getComputedStyle(e).getPropertyValue('--kk-ink').trim()")
        want_ink = page.evaluate(f"(async () => (await import('./games/kermis/colours.js')).INKS['{q['ink']}'])()")
        if ink != want_ink:
            problems.append(f"{label}: drawn in {ink}, not {want_ink}")
        if i == 0:
            page.screenshot(path=str(SHOTS / "kermis-t1-390x844.png"))
            wrong = kk_wrong(q)
            kk_tap(page, 0, wrong)
            page.wait_for_timeout(120)
            st = kk_state(page)
            if st["mistakes"] != 1 or wrong not in st["tried"] or not kk_say(page).startswith("Kijk nog eens"):
                problems.append(f"{label}: after a wrong answer mistakes={st['mistakes']} tried={st['tried']} the chameleon says {kk_say(page)!r}")
            if not kk_btn(page, 0, wrong).is_disabled() or "help" not in (kk_btn(page, 0, q["answer"]).get_attribute("class") or ""):
                problems.append(f"{label}: the wrong answer is not greyed or the other one does not glow")
            if page.locator(".kk-ans.right, .kk-pad.won").count() or page.locator("#kk-show .kk-pic").evaluate("e => getComputedStyle(e).getPropertyValue('--kk-ink').trim()") != want_ink:
                problems.append(f"{label}: something changed colour after a wrong answer")
            page.screenshot(path=str(SHOTS / "kermis-t1-wrong-390x844.png"))
        kk_tap(page, 0, q["answer"])
        page.wait_for_timeout(120)
        own = page.evaluate(f"(async () => (await import('./games/kermis/colours.js')).INKS['{q['own']}'])()")
        now = page.locator("#kk-show .kk-pic").evaluate("e => getComputedStyle(e).getPropertyValue('--kk-ink').trim()")
        if now != own or not kk_state(page)["waiting"]:
            problems.append(f"{label}: after the right answer the thing is {now}, not its own {own}")
        if i == 0:
            if "happy" not in (page.get_attribute("#kk-host", "class") or ""):
                problems.append(f"{label}: the chameleon does not bob on a right answer")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(SHOTS / "kermis-t1-right-390x844.png"))
        kk_next(page, i)
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    got = page.evaluate("window.__bubbels.kermis.stars()")
    if page.inner_text("#ov-title").strip() != "Goed gedaan!" or got.get("t1-1") != 2:
        problems.append(f"kermis: t1-1 with one mistake ended {page.inner_text('#ov-title')!r}, stars {got}")
    if card_buttons(page) != ["Volgende ronde", "Nog een keer", "Rondes"]:
        problems.append(f"kermis: the end card offers {card_buttons(page)}")

    # the next round: one right answer, back (Android) and keep playing
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(200)
    st = kk_state(page)
    if st["roundId"] != "t1-2" or st["i"] != 0:
        problems.append(f"kermis: Volgende ronde started {st['roundId']}")
    kk_tap(page, 0, st["q"]["answer"])
    kk_next(page, 0)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    if where(page) != ["kermis-menu", False] or page.inner_text("#kermis-continue").strip() != "Verder spelen":
        problems.append(f"kermis: back from a round went to {where(page)} without Verder spelen")
    page.locator("#kermis-continue").tap()
    page.wait_for_timeout(150)
    st2 = kk_state(page)
    if where(page) != ["kermis", False] or st2["i"] != 1 or st2["roundId"] != "t1-2":
        problems.append(f"kermis: Verder spelen opened {where(page)} at question {st2['i'] + 1}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"kermis: back from the menu went to {where(page)}")

    # the end of the free part: "Meer rondes" offers only OK on the web and lands on the menu
    page.locator("#tile-kermis").click()
    page.evaluate("window.__bubbels.kermis.start('t1-3')")
    page.wait_for_timeout(150)
    for i in range(8):
        page.evaluate(f"window.__bubbels.kermis.tap(0, window.__bubbels.kermis.state().q.answer)")
        kk_next(page, i)
    if "laatste gratis" not in page.inner_text("#ov-text"):
        problems.append(f"kermis: the end of t1-3 says {page.inner_text('#ov-text')!r}")
    if web_offer_ok(page, "kermis t1-3", "kermis-menu", problems) and page.evaluate("window.__bubbels.kermis.stars()").get("t1-3") != 3:
        problems.append(f"kermis: t1-3 not saved ({page.evaluate('window.__bubbels.kermis.stars()')})")

    # together on one tablet (free): two children picked by a real tap, a corner each, taking turns
    page.locator("#kermis-menu .seg-card[data-players='2']").tap()
    page.wait_for_timeout(150)
    if page.evaluate("window.__bubbels.kermis.saved().lastPlayers") != 2:
        problems.append("kermis: Met 2 was not kept")
    page.locator("#kermis-menu .level-cell[data-round='t1-1']").tap()
    kk_cards(page)
    pads = page.eval_on_selector_all("#kk-pads .kk-pad", "els => els.map(e => [...e.classList].find(c => c.startsWith('slot-')))")
    if pads != ["slot-bl", "slot-tr"] or not page.is_visible("#kk-flip"):
        problems.append(f"kermis together: corners {pads}, the sign twice: {page.is_visible('#kk-flip')}")
    for i in range(2):
        st = kk_state(page)
        me, other = st["turn"], 1 - st["turn"]
        if me != i % 2 or "turn" not in (page.get_attribute(f"#kk-pads .kk-pad[data-p='{me}']", "class") or ""):
            problems.append(f"kermis together q{i + 1}: the turn is {me}")
        if not kk_btn(page, other, st["q"]["answer"]).is_disabled():
            problems.append(f"kermis together q{i + 1}: the other corner can tap")
        page.evaluate(f"window.__bubbels.kermis.tap({other}, '{st['q']['answer']}')")
        if kk_state(page)["waiting"]:
            problems.append(f"kermis together q{i + 1}: a tap in the other corner counted")
        if i == 0:
            page.screenshot(path=str(SHOTS / "kermis-together-390x844.png"))
        kk_tap(page, me, st["q"]["answer"])
        kk_next(page, i)
    if not kk_say(page).startswith("Zon, jouw beurt!"):
        problems.append(f"kermis together: the third question says {kk_say(page)!r}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if page.locator("audio").count() or page.evaluate("typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking"):
        problems.append("kermis: something speaks")
    if errors:
        problems.append(f"kermis: page errors {errors[:3]}")
    if foreign:
        problems.append(f"kermis: requests outside the app {foreign[:3]}")
    ctx.close()


def kermis_full(browser, base, problems):
    """The full version at 390x844 by real taps: a round of each tier alone in Rustig (t1-1, t2-1 with
    one wrong answer, t3-1 with the word's colour tapped first: "Dat is wat er staat"), their stars
    saved; a random round counted per tier with the last tier; nothing locked; the turtle racing a
    child alone taps by itself ("Het schildpadje was het eerst!"), the child is "Jij" ("Jij was het
    eerst!"), and the app going to the background stops the race (kept, the turtle does not race on)."""
    ctx, page, errors, foreign = ke_context(browser, base, owned=True)
    page.locator("#tile-kermis").tap()
    page.wait_for_timeout(200)
    if page.locator("#kermis-menu .locked").count():
        problems.append("kermis: something is locked in the full version")
    for rid in ("t1-1", "t2-1", "t3-1"):
        page.locator(f"#kermis-menu .level-cell[data-round='{rid}']").tap()
        kk_cards(page)
        for i in range(8):
            q = kk_state(page)["q"]
            label = f"kermis {rid} q{i + 1}"
            if i == 0 and rid != "t1-1":
                wrong = kk_wrong(q)
                kk_tap(page, 0, wrong)
                page.wait_for_timeout(120)
                said = kk_say(page)
                want = "Dat is wat er staat" if q["kind"] == "stroop" and wrong == q["word"] else "Kijk nog eens"
                if not said.startswith(want) or kk_state(page)["mistakes"] != 1:
                    problems.append(f"{label}: after {wrong} the chameleon says {said!r}")
                if q["kind"] == "stroop":
                    color = page.locator("#kk-show .kk-word").evaluate("e => getComputedStyle(e).color")
                    page.screenshot(path=str(SHOTS / "kermis-t3-390x844.png"))
                    if page.inner_text("#kk-show .kk-word").strip() != ke_t(page, f"kermis.col.{q['word']}"):
                        problems.append(f"{label}: the word on the sign is {page.inner_text('#kk-show .kk-word')!r}")
                    if not color.startswith("rgb"):
                        problems.append(f"{label}: the letters have no ink ({color})")
                else:
                    page.screenshot(path=str(SHOTS / "kermis-t2-390x844.png"))
            kk_tap(page, 0, q["answer"])
            kk_next(page, i)
        page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
        page.click("#ov-buttons button >> text=Rondes")
        page.wait_for_timeout(150)
    got = page.evaluate("window.__bubbels.kermis.stars()")
    if got.get("t1-1") != 3 or got.get("t2-1") != 2 or got.get("t3-1") != 2:
        problems.append(f"kermis: the full rounds saved {got}")
    page.evaluate("window.__bubbels.kermis.random('t3', 7)")
    kk_cards(page)
    for i in range(8):
        page.evaluate("window.__bubbels.kermis.tap(0, window.__bubbels.kermis.state().q.answer)")
        kk_next(page, i)
    done = page.evaluate("window.__bubbels.kermis.saved()")
    if (done.get("random") or {}).get("t3") != 1 or done.get("lastTier") != "t3" or not (done.get("howSeen") or {}).get("t3"):
        problems.append(f"kermis: the save after a random round is {done}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    # alone in a race: the turtle
    page.locator("#kermis-menu .kk-mode-race").tap()
    page.wait_for_timeout(150)
    page.locator("#kermis-menu .seg-card[data-players='1']").tap()
    page.wait_for_timeout(150)
    page.locator("#kermis-menu .level-cell[data-round='t1-1']").tap()
    page.wait_for_timeout(200)
    if page.inner_text("#ov-title").strip() != "Race!" or card_buttons(page) != ["Start!"]:
        problems.append(f"kermis race alone: the race card is {page.inner_text('#ov-title')!r} {card_buttons(page)}")
    kk_cards(page)
    who = page.eval_on_selector_all("#kk-pads .kk-pad", "els => els.map(e => e.dataset.who)")
    if who != ["zon", "turtle"]:
        problems.append(f"kermis race alone: the corners are {who}")
    if not ke_wait(page, "(() => { const s = window.__bubbels.kermis.state(); return s.race.scores[1] === 1 || s.race.tried[1].length > 0; })()", 12000):
        problems.append(f"kermis race alone: the turtle did not tap by itself ({kk_state(page)['race']})")
    elif kk_state(page)["race"]["scores"][1] == 0 and not (kk_state(page)["race"]["out"][1] and page.locator("#kk-pads .kk-pad[data-p='1'] .kk-ans.chip.tried").count()):
        problems.append(f"kermis race alone: the turtle's wrong Ja/Nee does not show or does not put it out ({kk_state(page)['race']})")
    elif kk_state(page)["race"]["scores"][1] == 1 and kk_say(page) != "Het schildpadje was het eerst!":
        problems.append(f"kermis race alone: the chameleon says {kk_say(page)!r} when the turtle wins")
    page.screenshot(path=str(SHOTS / "kermis-race-turtle-390x844.png"))
    # the child alone is "Jij" in its corner and in the bubble
    if not ke_wait(page, "!window.__bubbels.kermis.state().waiting", 4000):
        problems.append("kermis race alone: the next question does not come")
    page.evaluate("window.__bubbels.kermis.tap(0, window.__bubbels.kermis.state().q.answer)")
    page.wait_for_timeout(100)
    if kk_say(page) != "Jij was het eerst!" or page.inner_text("#kk-pads .kk-pad[data-p='0'] .kk-pad-name").strip() != "Jij":
        problems.append(f"kermis race alone: the child's win says {kk_say(page)!r}")
    # the app to the background: the race stops (the turtle would race on) and is kept
    scores = kk_state(page)["race"]["scores"]
    page.evaluate("Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_timeout(150)
    if where(page) != ["kermis-menu", False]:
        problems.append(f"kermis race alone: the background left the race on {where(page)}")
    page.wait_for_timeout(5000)
    page.evaluate("Object.defineProperty(document, 'hidden', { value: false, configurable: true })")
    if kk_state(page)["race"]["scores"] != scores:
        problems.append(f"kermis race alone: the turtle raced on in the background ({scores} -> {kk_state(page)['race']['scores']})")
    page.evaluate("window.__bubbels.back()")
    if errors:
        problems.append(f"kermis full: page errors {errors[:3]}")
    if foreign:
        problems.append(f"kermis full: requests outside the app {foreign[:3]}")
    ctx.close()


def kermis_race(browser, base, problems):
    """A race of two children at 390x844 by real multi-touch (Chromium's touch events, two fingers in
    one touchStart): the race and Met 2 picked by real taps, the race card with Start!; both fingers at
    once, one right and one wrong: the right one wins the star ("Maan was het eerst!"), the other corner
    pauses (quietly, no point lost); a wrong Ja/Nee alone pauses that corner and puts it out of the
    question, so its right tap does nothing; back + Verder spelen in the middle keeps the question as it
    was; both wrong at once: nobody gets the star and the answer is shown; the whole race to the end, a
    cheerful card with both placed."""
    ctx, page, errors, foreign = ke_context(browser, base, owned=True)
    cdp = ctx.new_cdp_session(page)
    page.locator("#tile-kermis").tap()
    page.wait_for_timeout(200)
    page.locator("#kermis-menu .kk-mode-race").tap()
    page.wait_for_timeout(150)
    page.locator("#kermis-menu .seg-card[data-players='2']").tap()
    page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "kermis-menu-race-390x844.png"), full_page=True)
    page.locator("#kermis-menu .level-cell[data-round='t1-2']").tap()
    page.wait_for_timeout(200)
    titles = []
    for _ in range(2):
        if where(page)[1]:
            titles.append(page.inner_text("#ov-title").strip())
            page.click("#ov-buttons button")
            page.wait_for_timeout(200)
    if titles[-1:] != ["Race!"]:
        problems.append(f"kermis race: the cards were {titles}")
    st = kk_state(page)
    if st["mode"] != "race" or len(st["players"]) != 2 or not st["started"]:
        problems.append(f"kermis race: started {st['mode']} with {st['players']}")
    want = [0, 0]
    pad_cls = lambda k: page.get_attribute(f"#kk-pads .kk-pad[data-p='{k}']", "class") or ""
    for i in range(8):
        st = kk_state(page)
        q = st["q"]
        right, wrong = q["answer"], kk_wrong(q)
        label = f"kermis race q{i + 1}"
        winner = None
        if i == 1:
            # a wrong tap alone: only that corner pauses and, on Ja/Nee, is out of the question, so
            # its right tap does nothing (no winning by elimination)
            kk_fingers(cdp, [kk_xy(page, 0, wrong)])
            page.wait_for_timeout(120)
            st = kk_state(page)
            if "out" not in pad_cls(0) or not st["race"]["out"][0] or st["race"]["paused"][0] <= 0 or st["race"]["scores"] != want:
                problems.append(f"{label}: after a wrong tap: {st['race']} class {pad_cls(0)!r}")
            if "paused" in pad_cls(1) or "out" in pad_cls(1):
                problems.append(f"{label}: the other corner pauses too")
            page.screenshot(path=str(SHOTS / "kermis-race-pause-390x844.png"))
            kk_fingers(cdp, [kk_xy(page, 0, right)])
            page.wait_for_timeout(80)
            if kk_state(page)["race"]["winner"] is not None:
                problems.append(f"{label}: a right tap after a wrong Ja/Nee counted")
            # back in the middle of the race, then keep playing: the question goes on as it was
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(150)
            if where(page) != ["kermis-menu", False] or not page.is_visible("#kermis-continue"):
                problems.append(f"{label}: back in a race went to {where(page)}")
            page.locator("#kermis-continue").tap()
            page.wait_for_timeout(200)
            st = kk_state(page)
            if where(page) != ["kermis", False] or st["i"] != 1 or not st["race"]["out"][0] or st["race"]["scores"] != want or st["race"]["tried"][0] != [wrong]:
                problems.append(f"{label}: Verder spelen in a race: {where(page)} {st['race']}")
            page.wait_for_timeout(1500)
            kk_fingers(cdp, [kk_xy(page, 0, right), kk_xy(page, 1, right)])
            winner = 1
        elif i == 2:
            # both fingers wrong at once: everyone is out, the answer is shown, nobody gets the star
            kk_fingers(cdp, [kk_xy(page, 0, wrong), kk_xy(page, 1, wrong)])
            page.wait_for_timeout(150)
            st = kk_state(page)
            rights = page.locator(f"#kk-pads .kk-ans.right[data-a='{right}']").count()
            if not st["nobody"] or st["race"]["scores"] != want or not kk_say(page).startswith("Niemand dit keer") or rights != 2:
                problems.append(f"{label}: everyone out: nobody={st['nobody']} {st['race']['scores']} {kk_say(page)!r}, the answer shown in {rights} corners")
            page.screenshot(path=str(SHOTS / "kermis-race-nobody-390x844.png"))
        else:
            winner = 1 if i % 2 == 0 else 0
            loser = 1 - winner
            # two fingers at the same moment, the winner's right and the other's wrong
            kk_fingers(cdp, [kk_xy(page, loser, wrong), kk_xy(page, winner, right)])
        page.wait_for_timeout(120)
        if winner is not None:
            want[winner] += 1
            st = kk_state(page)
            if st["race"]["winner"] != winner or st["race"]["scores"] != want:
                problems.append(f"{label}: winner {st['race']['winner']} scores {st['race']['scores']}, want {winner} {want}")
            if i != 1 and "paused" not in pad_cls(1 - winner):
                problems.append(f"{label}: the corner that tapped wrong does not pause")
            if "won" not in pad_cls(winner):
                problems.append(f"{label}: the winning corner does not glow")
            score = page.inner_text(f"#kk-pads .kk-pad[data-p='{winner}'] .kk-score").strip()
            if score != str(want[winner]):
                problems.append(f"{label}: the corner shows {score!r}")
            name = "Zon" if winner == 0 else "Maan"
            if kk_say(page) != f"{name} was het eerst!":
                problems.append(f"{label}: the chameleon says {kk_say(page)!r}")
        if i == 0:
            page.wait_for_timeout(200)
            page.screenshot(path=str(SHOTS / "kermis-race-390x844.png"))
        kk_next(page, i)
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    page.screenshot(path=str(SHOTS / "kermis-race-end-390x844.png"))
    rows = page.eval_on_selector_all("#ov-art .kk-place", "els => els.map(e => [e.querySelector('.kk-medal').textContent, e.querySelector('.kk-place-name').textContent])")
    top = "Zon" if want[0] > want[1] else "Maan"
    want_title = "Gelijk!" if want[0] == want[1] else f"{top} is eerste!"
    if len(rows) != 2 or page.inner_text("#ov-title").strip() != want_title or card_buttons(page) != ["Nog een race", "Rondes"]:
        problems.append(f"kermis race: the end card {page.inner_text('#ov-title')!r} {rows} {card_buttons(page)}")
    if page.evaluate("window.__bubbels.kermis.stars()").get("t1-2"):
        problems.append("kermis race: a race saved stars")
    page.click("#ov-buttons button >> text=Rondes")
    page.wait_for_timeout(150)
    if errors:
        problems.append(f"kermis race: page errors {errors[:3]}")
    if foreign:
        problems.append(f"kermis race: requests outside the app {foreign[:3]}")
    ctx.close()


KK_LAYOUT = (("t1", "calm", 1), ("t3", "calm", 1), ("t2", "calm", 2), ("t3", "race", 4), ("t1", "race", 1))


def kermis_layouts(browser, base, problems):
    """Alone (Ja/Nee and the four colours), two together taking turns, four racing and one racing the
    turtle at 320x568, 390x844 in English (Colour Fair), 568x320, 844x390 and desktop: every target
    (the back button, every answer) 48 px or more, on screen and not overlapping another; the sign and
    both its copies on screen; the chameleon and its bubble (when shown) inside the stall with the
    line inside the bubble; the word inside its sign; no sideways scroll."""
    for w, h, lang in ((320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "nl"), (1280, 800, "nl")):
        label0 = f"kermis {w}x{h} {lang}"
        ctx, page, errors, _ = ke_context(browser, base, w, h, lang, owned=True)
        if lang == "en" and page.inner_text("#tile-kermis .tile-name").strip() != "Colour Fair":
            problems.append(f"{label0}: the tile says {page.inner_text('#tile-kermis .tile-name')!r}")
        page.click("#tile-kermis")
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / f"kermis-menu-{w}x{h}-{lang}.png"))
        for tier, mode, n in KK_LAYOUT:
            label = f"{label0} {tier} {mode} {n}"
            page.evaluate(f"window.__bubbels.kermis.setup({{ mode: '{mode}', players: {n} }})")
            page.evaluate(f"window.__bubbels.kermis.random('{tier}', 11)")
            kk_cards(page)
            # the longest word on the sign (English "yellow"/"orange", Dutch "oranje")
            targets = ["#kermis-back"] + [f"#kk-pads button.kk-ans >> nth={k}" for k in range(page.locator("#kk-pads button.kk-ans").count())]
            boxes = []
            for sel in targets:
                r = page.locator(sel).bounding_box()
                if not r or r["x"] < -0.5 or r["y"] < -0.5 or r["x"] + r["width"] > w + 0.5 or r["y"] + r["height"] > h + 0.5:
                    problems.append(f"{label}: {sel} not on screen ({r})")
                elif r["width"] < 47.5 or r["height"] < 47.5:
                    problems.append(f"{label}: {sel} only {r['width']:.0f}x{r['height']:.0f} px")
                if r:
                    boxes.append((sel, r))
            for a in range(len(boxes)):
                for b in range(a + 1, len(boxes)):
                    ra, rb = boxes[a][1], boxes[b][1]
                    if ra["x"] < rb["x"] + rb["width"] - 0.5 and rb["x"] < ra["x"] + ra["width"] - 0.5 and ra["y"] < rb["y"] + rb["height"] - 0.5 and rb["y"] < ra["y"] + ra["height"] - 0.5:
                        problems.append(f"{label}: {boxes[a][0]} and {boxes[b][0]} overlap")
            shown = ["#kk-show"] + (["#kk-flip"] if n > 1 else [])
            mid = page.locator("#kk-mid").bounding_box()
            for sel in shown:
                r = page.locator(sel).bounding_box()
                if not r or r["height"] < 40 or r["x"] < mid["x"] - 0.5 or r["y"] < mid["y"] - 0.5 or r["x"] + r["width"] > mid["x"] + mid["width"] + 0.5 or r["y"] + r["height"] > mid["y"] + mid["height"] + 0.5:
                    problems.append(f"{label}: {sel} not inside the stall ({r} in {mid})")
            for sel in ("#kk-host", ".kk-bubble"):
                if page.is_visible(sel):
                    r = page.locator(sel).bounding_box()
                    if r["x"] < mid["x"] - 0.5 or r["y"] < mid["y"] - 0.5 or r["x"] + r["width"] > mid["x"] + mid["width"] + 0.5 or r["y"] + r["height"] > mid["y"] + mid["height"] + 0.5:
                        problems.append(f"{label}: {sel} is cut off by the stall")
            if page.is_visible(".kk-bubble") and page.locator("#kk-say").evaluate("e => e.closest('.kk-bubble').scrollHeight > e.closest('.kk-bubble').clientHeight + 1"):
                problems.append(f"{label}: the line does not fit its bubble: {kk_say(page)!r}")
            if n == 1 and mode == "calm" and not page.is_visible("#kk-host svg"):
                problems.append(f"{label}: no chameleon")
            for longest in (["oranje", "geel"] if tier != "t1" else []):
                page.evaluate(f"(c) => {{ const w = document.querySelector('#kk-show .kk-word'); w.textContent = c; }}", ke_t(page, f"kermis.col.{longest}"))
                if page.locator("#kk-show").evaluate("e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1"):
                    problems.append(f"{label}: the word {longest!r} does not fit the sign")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label}: the page scrolls sideways")
            page.screenshot(path=str(SHOTS / f"kermis-{tier}-{mode}{n}-{w}x{h}-{lang}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        if errors:
            problems.append(f"{label0}: page errors {errors[:3]}")
        ctx.close()


def kermis_csp(browser, base, problems):
    """Kleurenkermis under the real CSP (no bypass): round t1-1 played to the end by real taps (one
    wrong answer first) without a single violation; a screenshot of a question."""
    ctx, page, errors, foreign = ke_context(browser, base, csp=True)
    page.locator("#tile-kermis").tap()
    page.wait_for_timeout(150)
    page.locator("#kermis-menu .level-cell[data-round='t1-1']").tap()
    kk_cards(page)
    for i in range(8):
        q = kk_state(page)["q"]
        if i == 0:
            kk_tap(page, 0, kk_wrong(q))
            page.wait_for_timeout(100)
            page.screenshot(path=str(SHOTS / "kermis-csp-390x844.png"))
        kk_tap(page, 0, q["answer"])
        kk_next(page, i)
    if not ke_wait(page, "!document.querySelector('#overlay').hidden"):
        problems.append("kermis csp: no end card")
    if page.evaluate("window.__bubbels.kermis.stars()").get("t1-1") != 2:
        problems.append(f"kermis csp: t1-1 saved {page.evaluate('window.__bubbels.kermis.stars()')}")
    csp = page.evaluate("window.__csp || []")
    if csp:
        problems.append(f"kermis csp: the CSP blocked {csp[:3]}")
    if errors:
        problems.append(f"kermis csp: page errors {errors[:3]}")
    if foreign:
        problems.append(f"kermis csp: requests outside the app {foreign[:3]}")
    ctx.close()


# ---------- the website's unlock code (web/js/unlock-code.js) ----------

ACTIVATE_URL = "https://api.westerweel.work/bazibo/activate"
PAY_TEST_URL = "https://buy.stripe.com/smoke_stand_in"  # set only through ?test (window.__baziboPayUrl)
CSP_WATCH = "document.addEventListener('securitypolicyviolation', (e) => (window.__csp = window.__csp || []).push(`${e.violatedDirective} ${e.blockedURI} ${e.sample || ''}`.trim()))"

# Signs test codes in the page with a key made there (WebCrypto Ed25519): the real private key is
# never near the tests. Returns the public key and codes by name.
UNLOCK_KEYGEN_JS = """async () => {
  const s = crypto.subtle, ED = { name: 'Ed25519' };
  const enc = (b) => btoa(String.fromCharCode(...b)).replace(/\\+/g, '-').replace(/\\//g, '_').replace(/=+$/, '');
  const k = await s.generateKey(ED, true, ['sign', 'verify']);
  const other = await s.generateKey(ED, true, ['sign', 'verify']);
  const ctx = new TextEncoder().encode('bazibo-unlock-v1');
  const code = async (n, key = k.privateKey) => {
    const p = new Uint8Array(16); p[0] = 1; p[1] = 1; p[5] = 7; p.fill(n, 6);
    const d = new Uint8Array(ctx.length + 16); d.set(ctx); d.set(p, ctx.length);
    return 'BZB1.' + enc(p) + '.' + enc(new Uint8Array(await s.sign(ED, key, d)));
  };
  const hex = (n) => n.toString(16).padStart(2, '0').repeat(10);
  return { pub: enc(new Uint8Array(await s.exportKey('raw', k.publicKey))),
    a: await code(1), b: await code(2), c: await code(3), d: await code(4), revoked: await code(9), revokedId: hex(9),
    forged: await code(5, other.privateKey) };
}"""


def unlock_codes(browser, base):
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(base + "/robots.txt")  # any page of ours: WebCrypto needs a secure context
    codes = page.evaluate(UNLOCK_KEYGEN_JS)
    ctx.close()
    return codes


def wu_locked_counts(page, base, url):
    """Per game, how many locked choices (or a "Volledige versie" fold) its first screen shows."""
    out = {}
    ids = page.evaluate("[...document.querySelectorAll('#tile-groups .tile[data-game]')].map(t => t.dataset.game)")
    for gid in ids:
        ok = False
        for attempt in range(2):
            page.goto(url)
            try:
                page.wait_for_selector("html[data-ready='1']", timeout=30000)
                ok = True
                break
            except Exception:
                # one start in about 40 hung here now and then (ganzen locally, kralen in CI, 1 Dec
                # 2026); a second start is allowed, but it is printed so it stays visible
                print(f"WARNING unlock: a start before {gid} never got ready (attempt {attempt + 1}): {page.evaluate('document.documentElement.dataset.ready')}")
        if not ok:
            out[gid] = f"not ready after {gid}: {page.evaluate('document.documentElement.dataset.ready')}"
            continue
        page.locator(f"#tile-{gid}").click()
        page.wait_for_timeout(250)
        if page.is_visible("#overlay"):  # a how-to card
            page.click("#ov-buttons button >> nth=0")
            page.wait_for_timeout(120)
        out[gid] = page.evaluate("document.querySelectorAll('.screen.active .locked, .screen.active details.full-fold').length")
    return out


def web_unlock(browser, base, problems):
    """The website's unlock code under the real CSP: the parents' way in under the offer's OK, the
    gate, the BMC link opened (never fetched), wrong, forged and revoked codes refused before any
    call, the activation answered 409 (refused), 200 (open), 503 and a network failure (open
    anyway, retried once on the next start), every game open, kept after a reload, a tampered and a
    revoked kept code closed again, the deep link (removed from the address), a code read by the
    transfer screen's scanner; no request outside the origin but the one activation, none on a plain
    start, no CSP violation. Screenshots `shots/unlock-*`."""
    codes = unlock_codes(browser, base)
    ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(CSP_WATCH)
    ctx.add_init_script(f"window.__baziboUnlockTestKey = {json.dumps(codes['pub'])}; window.__baziboUnlockTestRevoked = [{json.dumps(codes['revokedId'])}]; window.__baziboPayUrl = {json.dumps(PAY_TEST_URL)};")
    mode = {"answer": 200}
    calls, foreign = [], []

    def activation(route):
        req = route.request
        cors = {"access-control-allow-origin": base, "access-control-allow-methods": "POST", "access-control-allow-headers": "content-type"}
        if req.method == "OPTIONS":
            route.fulfill(status=204, headers=cors)
            return
        calls.append(json.loads(req.post_data or "{}"))
        if mode["answer"] == "abort":
            route.abort("internetdisconnected")
        else:
            # the server's contract (internetnl-cli): 200 ok, 409 limit, 403 revoked, 400 invalid, 503 off
            body = {200: {"status": "ok"}, 409: {"error": "limit"}, 403: {"error": "revoked"}, 400: {"error": "invalid"}, 503: {"error": "off"}}[mode["answer"]]
            route.fulfill(status=mode["answer"], headers={**cors, "content-type": "application/json"}, body=json.dumps(body))

    ctx.route(ACTIVATE_URL, activation)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    # the browser itself logs the activation's 409, 503 and the cut network: those are the test
    page.on("console", lambda m: m.type == "error" and not m.text.startswith("Failed to load resource") and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    url = base + "/index.html?test"

    def ready(u=url):
        if "#" in u:
            page.goto("about:blank")  # a new load, as from the mail (only a #fragment would not reload)
        page.goto(u)
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_timeout(200)

    def text():
        return page.inner_text("#ov-text") if page.is_visible("#overlay") else ""

    def wait_card(want, label):
        for _ in range(60):
            if want in text():
                return True
            page.wait_for_timeout(100)
        problems.append(f"unlock {label}: expected a card with {want!r}, got {text()!r}")
        return False

    def enter(code, label, key=False):
        page.wait_for_selector(".code-input")
        page.fill(".code-input", code)
        if key:
            page.press(".code-input", "Enter")  # Enter in the field submits too
        else:
            page.click("#ov-buttons button >> nth=0")
        page.wait_for_timeout(150)

    def again():
        page.click("#ov-buttons button >> nth=0")  # Opnieuw proberen
        page.wait_for_selector(".code-input")

    def save():
        return page.evaluate("window.__bubbels.save()")

    # a plain start: no call, nothing open, the code adapter in use
    ready()
    if page.evaluate("window.__bubbels.unlockKind()") != "code" or page.evaluate("window.__bubbels.full()"):
        problems.append(f"unlock: plain start: kind {page.evaluate('window.__bubbels.unlockKind()')}, full {page.evaluate('window.__bubbels.full()')}")
    if page.evaluate("!!document.querySelector('meta[data-app-csp]')"):
        problems.append("unlock: the app's CSP was added on the website")
    before = wu_locked_counts(page, base, url)
    if sum(1 for n in before.values() if n) < 15:
        problems.append(f"unlock: too few games show something locked before the code: {before}")

    # the offer from Settings: the child's card says only OK; under it the parents' way in
    ready()
    page.click("#btn-settings")
    page.click("#btn-full")
    page.wait_for_timeout(150)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    parents = page.locator("#ov-parents button")
    if labels != ["Oké"] or parents.count() != 1 or not parents.is_visible() or parents.inner_text() != "Voor ouders: volledige versie (€1)":
        problems.append(f"unlock: the web offer shows {labels} and parents {parents.all_inner_texts()}")
    else:
        box = parents.bounding_box()
        if box["height"] < 48:
            problems.append(f"unlock: the parents' button is {box['height']} px tall")
    page.screenshot(path=str(SHOTS / "unlock-offer.png"))
    parents.click()
    page.wait_for_selector(".gate-input")
    page.click("#ov-buttons button >> nth=1")  # cancelled: nothing opens
    page.wait_for_timeout(100)
    if page.is_visible("#overlay"):
        problems.append("unlock: cancelling the gate left a card open")
    page.click("#btn-full")
    page.locator("#ov-parents button").click()
    page.evaluate("() => { window.__opened = []; window.open = (u, t) => (window.__opened.push([u, t]), { opener: 1 }); }")
    solve_gate(page, "nl")  # with Enter: it must not also press the next card's first button
    page.wait_for_timeout(150)
    if page.evaluate("window.__opened"):
        problems.append(f"unlock: the gate's Enter also opened {page.evaluate('window.__opened')}")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Naar betalen (€1)", "Ik heb al een code", "Later"]:
        problems.append(f"unlock: after the gate the card shows {labels}")
    # how it works, in plain words, before anyone leaves for the payment page
    steps = page.locator("#ov-steps li").all_inner_texts()
    if page.inner_text("#ov-text") != "Zo werkt het:" or len(steps) != 4 or "Stripe" not in steps[0] or "Betaal €1 via Stripe (bijvoorbeeld iDEAL of kaart)" not in steps[1] \
            or "meteen op het scherm" not in steps[2] or "per mail" not in steps[2] or "Ik heb al een code" not in steps[3]:
        problems.append(f"unlock: the how-it-works steps are {page.inner_text('#ov-text')!r} {steps}")
    # where the code works and where not, before paying (Mark, 3 Dec 2026)
    note = page.inner_text("#ov-note") if page.is_visible("#ov-note") else ""
    if not all(w in note for w in ("elke recente browser", "tot 10 apparaten", "Android-app vanaf versie 1.17", "niet in de iPhone- en iPad-app")):
        problems.append(f"unlock: the line where the code works is {note!r}")
    if page.evaluate("(() => { const c = document.querySelector('#overlay .card'); return c.scrollWidth > c.clientWidth + 1; })()"):
        problems.append("unlock: the how-it-works card scrolls sideways")
    page.screenshot(path=str(SHOTS / "unlock-how.png"))
    page.evaluate("() => { window.__opened = []; window.open = (u, t) => (window.__opened.push([u, t]), { opener: 1 }); }")
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(100)
    if page.evaluate("window.__opened") != [[PAY_TEST_URL, "_blank"]]:
        problems.append(f"unlock: the buy button opened {page.evaluate('window.__opened')}")
    page.click("#ov-buttons button >> nth=1")  # Ik heb al een code
    page.wait_for_selector(".code-input")
    page.screenshot(path=str(SHOTS / "unlock-code-entry.png"))
    # the lasting way in for a parent with a code: Settings, behind the gate (no lock tapped first)
    page.click("#ov-buttons button >> nth=2")  # Annuleren
    code_btn = page.locator("#btn-code")
    if not code_btn.is_visible() or code_btn.inner_text() != "Voor ouders: ik heb een code" or code_btn.bounding_box()["height"] < 48:
        problems.append(f"unlock: Settings has no visible 'Voor ouders: ik heb een code' ({code_btn.count()})")
    page.screenshot(path=str(SHOTS / "unlock-settings.png"))
    code_btn.click()
    page.wait_for_selector(".gate-input")
    if page.locator(".code-input").count():
        problems.append("unlock: Settings' code entry skipped the parental gate")
    solve_gate(page, "nl")
    page.wait_for_selector(".code-input")

    # refused before any call: garbled, forged, revoked
    for code, want, label in (("BZB1.dit-is-geen-code", "Deze code klopt niet", "garbled"), (codes["forged"], "Deze code klopt niet", "forged"),
                              (codes["a"][:-10] + ("B" if codes["a"][-10] == "A" else "A") + codes["a"][-9:], "Deze code klopt niet", "changed"), (codes["revoked"], "Deze code is ingetrokken", "revoked")):
        enter(code, label, key=label == "forged")
        wait_card(want, label)
        again()
    if calls:
        problems.append(f"unlock: a code that failed offline still called the server: {len(calls)}")
    # 400: not accepted (cannot happen for a code that passed offline): a kind "try later"
    mode["answer"] = 400
    enter(codes["a"], "400")
    wait_card("niet geaccepteerd", "400")
    if page.evaluate("window.__bubbels.full()") or "webUnlock" in save():
        problems.append("unlock: a 400 opened the full version or kept the code")
    again()
    # 409: over the device limit
    mode["answer"] = 409
    enter(codes["a"], "409")
    wait_card("al op 10 apparaten gebruikt", "409")
    if page.evaluate("window.__bubbels.full()") or "webUnlock" in save():
        problems.append("unlock: a 409 opened the full version or kept the code")
    again()
    # 200: open
    mode["answer"] = 200
    enter(codes["a"], "200")
    if wait_card("Alles is open", "200"):
        page.screenshot(path=str(SHOTS / "unlock-done.png"))
    if not page.evaluate("window.__bubbels.full()") or save().get("webUnlock") != {"code": codes["a"], "activated": True, "retried": False}:
        problems.append(f"unlock: after 200 full {page.evaluate('window.__bubbels.full()')}, save {save().get('webUnlock')}")
    if len(calls) != 3 or calls[-1].get("code") != codes["a"] or not re.fullmatch(r"[0-9a-f]{32}", calls[-1].get("device", "")) or sorted(calls[-1]) != ["code", "device"]:
        problems.append(f"unlock: the activation calls were {calls}")
    device = calls[-1].get("device")
    page.click("#ov-buttons button >> nth=0")

    # every game open; kept after a reload, with no call
    n = len(calls)
    after = wu_locked_counts(page, base, url)
    still = {g: c for g, c in after.items() if c}
    if still:
        problems.append(f"unlock: still locked after the code: {still}")
    ready()
    if not page.evaluate("window.__bubbels.full()") or len(calls) != n:
        problems.append(f"unlock: after a reload full {page.evaluate('window.__bubbels.full()')}, calls {len(calls) - n}")
    page.click("#btn-settings")
    if page.locator("#btn-code").is_visible():
        problems.append("unlock: Settings still offers a code with the full version open")

    # a tampered kept code closes again; a revoked kept code says so
    page.evaluate("""(c) => { const s = JSON.parse(localStorage.getItem('bubbels.save')); s.webUnlock.code = c; localStorage.setItem('bubbels.save', JSON.stringify(s)); }""", codes["a"][:40] + ("B" if codes["a"][40] == "A" else "A") + codes["a"][41:])
    ready()
    if page.evaluate("window.__bubbels.full()") or "webUnlock" in save():
        problems.append("unlock: a tampered kept code still opens (or stays kept)")
    page.evaluate("""(c) => { const s = JSON.parse(localStorage.getItem('bubbels.save')); s.webUnlock = { code: c, activated: true }; localStorage.setItem('bubbels.save', JSON.stringify(s)); }""", codes["revoked"])
    ready()
    wait_card("Deze code is ingetrokken", "revoked kept code")
    if page.evaluate("window.__bubbels.full()"):
        problems.append("unlock: a revoked kept code still opens")
    if len(calls) != n:
        problems.append(f"unlock: starting with a kept code called the server {len(calls) - n} times")

    # the mail's deep link (#unlock=) with our server switched off (503 off): open anyway, the address
    # cleaned, one retry on the next start
    mode["answer"] = 503
    ready(f"{url}#unlock={codes['b']}")
    wait_card("Alles is open", "deep link 503")
    if "unlock" in page.url or not page.url.endswith("?test"):
        problems.append(f"unlock: the deep link stayed in the address: {page.url}")
    if not page.evaluate("window.__bubbels.full()") or save().get("webUnlock") != {"code": codes["b"], "activated": False, "retried": False}:
        problems.append(f"unlock: deep link with 503: full {page.evaluate('window.__bubbels.full()')}, save {save().get('webUnlock')}")
    if len(calls) != n + 1 or calls[-1].get("device") != device:
        problems.append(f"unlock: the deep link made {len(calls) - n} calls, device kept: {calls[-1].get('device') == device}")
    mode["answer"] = 200
    ready()
    page.wait_for_timeout(400)
    if len(calls) != n + 2 or save().get("webUnlock") != {"code": codes["b"], "activated": True, "retried": True} or not page.evaluate("window.__bubbels.full()"):
        problems.append(f"unlock: the retry: calls {len(calls) - n - 1}, save {save().get('webUnlock')}")
    ready()
    page.wait_for_timeout(300)
    if len(calls) != n + 2:
        problems.append("unlock: a start after the retry called the server again")

    # a network failure, with the older ?unlock= link: open anyway; a garbled deep link: a kind card with only OK
    page.evaluate("localStorage.removeItem('bubbels.save')")
    mode["answer"] = "abort"
    ready(f"{url}&unlock={codes['c']}")
    if "unlock" in page.url:
        problems.append(f"unlock: the ?unlock= link stayed in the address: {page.url}")
    wait_card("Alles is open", "deep link network failure")
    if not page.evaluate("window.__bubbels.full()") or save().get("webUnlock", {}).get("activated") is not False:
        problems.append(f"unlock: a network failure: full {page.evaluate('window.__bubbels.full()')}, save {save().get('webUnlock')}")
    page.evaluate("localStorage.removeItem('bubbels.save')")
    mode["answer"] = 200
    ready()
    # the mail's link in a tab that already shows Bazibo: only the #fragment changes (hashchange)
    page.evaluate("location.hash = '#unlock=BZB1.kapot'")
    wait_card("Deze code klopt niet", "garbled deep link")
    if "unlock" in page.url:
        problems.append(f"unlock: the #unlock= of a hashchange stayed in the address: {page.url}")
    if page.locator("#ov-buttons button").all_inner_texts() != ["Oké"] or page.evaluate("window.__bubbels.full()"):
        problems.append(f"unlock: a garbled deep link: {page.locator('#ov-buttons button').all_inner_texts()}")

    # the transfer screen's scanner takes a code too (Scan de QR-code)
    page.click("#ov-buttons button >> nth=0")
    page.click("#btn-settings")
    page.click("#btn-full")
    page.locator("#ov-parents button").click()
    solve_gate(page, "nl")
    page.wait_for_timeout(120)
    page.click("#ov-buttons button >> nth=1")
    page.wait_for_selector(".code-input")
    page.click("#ov-buttons button >> nth=1")  # Scan de QR-code
    page.wait_for_timeout(300)
    if page.evaluate("window.__bubbels.transfer.tab()") != "receive" or not page.is_visible("#screen-transfer"):
        problems.append("unlock: 'Scan de QR-code' did not open the scanner")
    page.evaluate("(c) => window.__bubbels.transfer.take(c)", codes["d"])
    wait_card("Alles is open", "scanned code")
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(150)
    if not page.evaluate("window.__bubbels.full()") or not page.is_visible("#screen-settings"):
        problems.append("unlock: a scanned code did not open everything (or did not land on Settings)")

    bad = [u for u in foreign if u != ACTIVATE_URL]
    if bad:
        problems.append(f"unlock: requests outside the origin: {bad[:3]}")
    csp = page.evaluate("window.__csp || []")
    if csp:
        problems.append(f"unlock: the CSP blocked {csp[:3]}")
    if errors:
        problems.append(f"unlock: page errors {errors[:3]}")
    ctx.close()


def sw_update(browser, base, problems):
    """A new version reaches a returning visitor without a second reload (27 Nov 2026: a browser that had
    visited bazibo.nl kept the old cached build, without the code entry): the app is served from a copy
    of web/, a new sw.js and main.js are put there, the worker updates, and the page reloads itself on
    the home screen at once; with a card open it waits until the card is closed. `base` is not used:
    this part runs its own server on the copy."""
    import shutil
    import tempfile

    tmp = Path(tempfile.mkdtemp(prefix="bazibo-sw-"))
    root = tmp / "web"
    shutil.copytree(WEB, root)
    sw0 = (root / "js" / "main.js").read_text()
    sw_src = (root / "sw.js").read_text()

    def release(n):
        (root / "js" / "main.js").write_text(sw0 + f"\nwindow.__swBuild = {n};\n")
        (root / "sw.js").write_text(re.sub(r"const VERSION = '[^']+';", f"const VERSION = 'bubbels-smoke-{n}';", sw_src))

    # the build that was live before this fix (bazibo #127): its worker took over without telling
    # anyone and its page never reloaded, so the old page has no listener and does not answer
    old_activate = """self.addEventListener('activate', (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
"""
    old_sw = re.sub(r"// A page that answers.*?\n\}\);\n", lambda m: old_activate, sw_src, count=1, flags=re.S)
    old_sw = old_sw.replace("const CACHE_NAME = CACHE_PREFIX + VERSION;", "const CACHE_NAME = VERSION;")
    old_sw = old_sw.replace("c.addAll(ASSETS.map((url) => new Request(url, { cache: 'reload' })))", "c.addAll(ASSETS)")
    if "tellOrReload" in old_sw or "new Request(url" in old_sw or "e.data?.type !== 'bazibo-updated'" not in sw0:
        problems.append("sw update: could not build the old version for the test")
    # ... and, like the builds from before the code existed, it leaves the mail's #unlock= alone
    old_main = sw0.replace("e.data?.type !== 'bazibo-updated'", "true").replace("const deepCode = takeUnlockParam(window);", "const deepCode = null;").replace("if (WEB_CODE) {\n  window.addEventListener('hashchange'", "if (false) {\n  window.addEventListener('hashchange'")
    if old_main.count("const deepCode = null;") != 1 or "if (false) {" not in old_main:
        problems.append("sw update: could not build the old page for the test")
    (root / "js" / "main.js").write_text(old_main + "\nwindow.__swBuild = 0;\n")
    (root / "sw.js").write_text(re.sub(r"const VERSION = '[^']+';", "const VERSION = 'bubbels-0000000000';", old_sw))
    port = free_port()
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(root)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/index.html?test"
    ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def build():
        try:
            return page.evaluate("window.__swBuild")
        except Exception:
            return None  # reloading

    def wait_build(n, seconds=15):
        for _ in range(seconds * 10):
            if build() == n:
                return True
            page.wait_for_timeout(100)
        return False

    def update():
        page.evaluate("navigator.serviceWorker.getRegistration().then((r) => r && r.update())")

    try:
        page.goto(url + "#unlock=BZB1.kapot")  # the mail's link, opened in the old build
        page.wait_for_selector("html[data-ready='1']")
        page.evaluate("navigator.serviceWorker.ready.then(() => true)")
        for _ in range(50):
            if page.evaluate("!!navigator.serviceWorker.controller"):
                break
            page.wait_for_timeout(100)
        page.reload()  # a returning visitor: served by the old worker from now on
        page.wait_for_selector("html[data-ready='1']")
        if build() != 0:
            problems.append(f"sw update: the old build is {build()}")

        # the old build in place, this fix arrives: the new worker reloads the old page itself
        # (the old page cannot answer), so the visitor never keeps the stale build
        if "#unlock=" not in page.url or page.is_visible("#overlay"):
            problems.append(f"sw update: the old build should have left the link alone: {page.url}")
        release(1)
        update()
        if not wait_build(1):
            problems.append(f"sw update: the old page kept build {build()} after the fix arrived")
        page.wait_for_selector("html[data-ready='1']")
        # the code from the link came along (as ?unlock=) and was checked by the new build
        for _ in range(50):
            if page.is_visible("#overlay") and "Deze code klopt niet" in page.inner_text("#ov-text"):
                break
            page.wait_for_timeout(100)
        else:
            problems.append(f"sw update: the link's code was lost in the reload ({page.url})")
        if "unlock" in page.url:
            problems.append(f"sw update: the code stayed in the address: {page.url}")
        if page.is_visible("#overlay"):
            page.click("#ov-buttons button >> nth=0")

        # on the home screen, nothing open: the new build is there without a second reload
        release(2)
        update()
        if not wait_build(2):
            problems.append(f"sw update: still build {build()} on the home screen after an update")
        page.wait_for_selector("html[data-ready='1']")

        # a card open: no reload until it is closed (never in the middle of something)
        page.evaluate("window.__bubbels.offer()")
        page.wait_for_selector("#overlay:not([hidden])")
        release(3)
        update()
        page.wait_for_timeout(4000)
        if build() != 2 or not page.is_visible("#overlay"):
            problems.append(f"sw update: reloaded with a card open (build {build()}, card {page.is_visible('#overlay')})")
        page.click("#ov-buttons button >> nth=0")
        if not wait_build(3):
            problems.append(f"sw update: still build {build()} after the card was closed")
        if errors:
            problems.append(f"sw update: page errors {errors[:3]}")
    finally:
        ctx.close()
        httpd.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)


def web_unlock_soon(browser, base, problems):
    """Without a payment link (PAY_URL empty, the state until the live Stripe link exists) the parents'
    card says "binnenkort" and offers only "Ik heb al een code" (and Later), never a payment button."""
    ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844})
    ctx.add_init_script("window.__baziboPayUrl = '';")  # as if PAY_URL were empty
    page = ctx.new_page()
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#btn-settings")
    page.click("#btn-full")
    page.locator("#ov-parents button").click()
    solve_gate(page, "nl")
    page.wait_for_timeout(150)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    if labels != ["Ik heb al een code", "Later"] or "binnenkort" not in page.inner_text("#ov-text") or page.is_visible("#ov-steps"):
        problems.append(f"unlock soon: the card without a payment link shows {labels} {page.inner_text('#ov-text')!r}")
    page.screenshot(path=str(SHOTS / "unlock-soon.png"))
    page.click("#ov-buttons button >> nth=0")
    if not page.is_visible(".code-input"):
        problems.append("unlock soon: 'Ik heb al een code' did not open the code card")
    ctx.close()


UNOWNED_APP = OWNED_APP.replace("owned: () => true", "owned: () => false")


def web_unlock_native(browser, base, problems):
    """In a stand-in Android app (the Capacitor bridge) nothing of the website's code card exists:
    the deep link is ignored, the offer is the store's, no payment link, no price for a code and no
    "Ik heb al een code" anywhere, and the app's own CSP blocks the activation address. What it has
    (Mark, 3 Dec 2026) is "Al een code? Vul hem hier in" under the offer and in Settings; a code
    scanned on the transfer screen opens everything offline, with no call to our server."""
    codes = unlock_codes(browser, base)
    ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(CSP_WATCH)
    ctx.add_init_script(UNOWNED_APP)
    ctx.add_init_script(f"window.__baziboUnlockTestKey = {json.dumps(codes['pub'])};")
    calls = []
    ctx.route(ACTIVATE_URL, lambda route: (calls.append(route.request.method), route.abort()))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{base}/index.html?test#unlock={codes['a']}")
    page.wait_for_selector("html[data-ready='1']")
    page.wait_for_timeout(500)
    kind = page.evaluate("window.__bubbels.unlockKind()")
    if kind != "store" or page.evaluate("window.__bubbels.full()") or page.is_visible("#overlay"):
        problems.append(f"unlock native: kind {kind}, full {page.evaluate('window.__bubbels.full()')}, card {page.is_visible('#overlay')}")
    if "unlock=" not in page.url:
        problems.append("unlock native: the app touched its address")
    page.click("#btn-settings")
    if not page.is_visible("#btn-app-code") or page.inner_text("#btn-app-code").strip() != "Al een code? Vul hem hier in":
        problems.append("unlock native: Settings has no \"Al een code?\" under the full version")
    page.click("#btn-full")
    page.wait_for_timeout(150)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    parents = page.locator("#ov-parents button").all_inner_texts() if page.is_visible("#ov-parents") else []
    if labels != ["Voor ouders: kopen", "Aankoop herstellen", "Later"] or parents != ["Al een code? Vul hem hier in"]:
        problems.append(f"unlock native: the offer shows {labels}, parents' link {parents}")
    page.screenshot(path=str(SHOTS / "unlock-native-offer.png"))
    page.click("#ov-buttons button >> nth=2")
    dom = page.evaluate("document.documentElement.outerHTML + document.body.innerText")
    if page.locator("#btn-code").count():
        problems.append("unlock native: Settings has the website's code button")
    for word in ("buymeacoffee", "Buy Me a Coffee", "stripe", "Stripe", "Naar betalen", "Ik heb al een code", "ik heb een code", "btn-code", "Voor ouders: volledige versie"):
        if word in dom:
            problems.append(f"unlock native: {word!r} is in the app's page")
    page.click("#btn-transfer")
    solve_gate(page, "nl")
    page.wait_for_timeout(200)
    page.click("[data-transfer='receive']")
    page.wait_for_timeout(200)
    page.evaluate("(c) => window.__bubbels.transfer.take(c)", codes["a"])
    page.wait_for_timeout(400)
    if not page.evaluate("window.__bubbels.full()") or "Alles is open" not in (page.inner_text("#ov-text") if page.is_visible("#overlay") else ""):
        problems.append("unlock native: a code scanned in the Android app did not open everything")
    if not page.evaluate("!!document.querySelector('meta[data-app-csp]')"):
        problems.append("unlock native: the app's own CSP is missing")
    page.evaluate("""() => fetch('https://api.westerweel.work/bazibo/activate', { method: 'POST' }).then(() => 'reached', () => 'blocked')""")
    page.wait_for_timeout(200)
    csp = page.evaluate("window.__csp || []")
    if not any("connect-src" in c and "api.westerweel.work" in c for c in csp) or calls:
        problems.append(f"unlock native: the activation address was not blocked by the app's CSP: {csp}, calls {calls}")
    if errors:
        problems.append(f"unlock native: page errors {errors[:3]}")
    ctx.close()


# Google Play on a restricted profile (or offline): the store never sets up (no product); or it sets
# up but every order fails. Both from the same stand-in as UNOWNED_APP.
# Like the plugin, initialize() sets up once: a second call returns [] (billing-native.js asks again
# with update()), and the product never comes.
NO_PLAY_APP = UNOWNED_APP.replace("initialize: async () => []", "initialize: async function () { if (this.inited) return []; this.inited = true; return [{ code: 6777001, message: 'billing unavailable' }]; }, update: async () => {}").replace(
    "get: () => ({ pricing: { price: '1' }, getOffer: () => ({}) })", "get: () => undefined")
PLAY_FAILS_APP = UNOWNED_APP.replace("order: async () => null", "order: async () => ({ code: 6777003, message: 'purchase not allowed' })")


def app_code_flow(page, code, problems, where):
    """From the gate on: the app's code card, a wrong code first, then the right one."""
    solve_gate(page, "nl")
    page.wait_for_selector(".code-input")
    labels = page.locator("#ov-buttons button").all_inner_texts()
    text = page.inner_text("#ov-text")
    if labels != ["Ontgrendelen", "Scan de QR-code", "Annuleren"] or page.is_visible("#ov-steps") or re.search(r"€|stripe|betalen|bazibo\.nl", text, re.I):
        problems.append(f"{where}: the code card shows {labels}, steps {page.is_visible('#ov-steps')}, text {text!r}")
    page.screenshot(path=str(SHOTS / f"{where.replace(' ', '-')}-card.png"))
    page.fill(".code-input", "BZB1.nietgoed")
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    if page.inner_text("#ov-title").strip() != "Dat lukte niet":
        problems.append(f"{where}: a wrong code got {page.inner_text('#ov-title')!r}")
    page.click("#ov-buttons button >> nth=0")  # Opnieuw proberen
    page.wait_for_selector(".code-input")
    page.fill(".code-input", code)
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(400)
    if not page.evaluate("window.__bubbels.full()") or page.inner_text("#ov-title").strip() != "Gelukt!":
        problems.append(f"{where}: the right code did not open everything ({page.inner_text('#ov-title')!r})")
    page.click("#ov-buttons button >> nth=0")


def web_unlock_android_code(browser, base, problems):
    """The Android app takes a Bazibo code a parent already has (Mark, 3 Dec 2026): Settings, "Al
    een code? Vul hem hier in", the gate, the code card (no price, no payment link, no steps), a
    wrong code says so kindly, the right one opens everything offline with no request to our server,
    and after a restart it is still open. A restricted profile (Google Play never sets up) gets a
    calm offer with the code instead of a buy button; a store whose orders fail gets a calm card
    with the code, not a loop back to Play."""
    codes = unlock_codes(browser, base)

    def app(stub):
        ctx = browser.new_context(locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        # the app's own CSP would stop a call to our server before the route sees it: watch the CSP too
        ctx.add_init_script(CSP_WATCH)
        ctx.add_init_script(stub)
        ctx.add_init_script(f"window.__baziboUnlockTestKey = {json.dumps(codes['pub'])};")
        calls = []
        ctx.route(ACTIVATE_URL, lambda route: (calls.append(route.request.method), route.abort()))
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(f"{base}/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_timeout(400)
        return ctx, page, calls, errors

    def server_calls(page, calls):
        return calls + [c for c in page.evaluate("window.__csp || []") if "westerweel" in c]

    # 1. Settings, on a device where Google Play works
    ctx, page, calls, errors = app(UNOWNED_APP)
    page.click("#btn-settings")
    page.click("#btn-app-code")
    app_code_flow(page, codes["b"], problems, "unlock android settings")
    if page.is_visible("#btn-app-code") or page.is_visible("#btn-full"):
        problems.append("unlock android settings: the code and buy buttons still show with the full version")
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    page.wait_for_timeout(400)
    if not page.evaluate("window.__bubbels.full()"):
        problems.append("unlock android settings: the code did not keep the full version open after a restart")
    if server_calls(page, calls) or errors:
        problems.append(f"unlock android settings: requests to our server {server_calls(page, calls)}, page errors {errors[:3]}")
    ctx.close()

    # 2. A restricted profile: Google Play never sets up, also not when asked again (three offers)
    ctx, page, calls, errors = app(NO_PLAY_APP)
    page.click("#btn-settings")
    for i in range(3):
        page.click("#btn-full")
        page.wait_for_timeout(300)
        labels = page.locator("#ov-buttons button").all_inner_texts()
        text = page.inner_text("#ov-text")
        if labels != ["Code invullen", "Later"] or "beperkt kinderprofiel" not in text:
            problems.append(f"unlock android no play: offer {i + 1} shows {labels} with {text!r}")
            break
        if i < 2:
            page.click("#ov-buttons button >> nth=1")  # Later
    page.screenshot(path=str(SHOTS / "unlock-android-no-play.png"))
    if not problems or not problems[-1].startswith("unlock android no play"):
        page.click("#ov-buttons button >> nth=0")
        app_code_flow(page, codes["c"], problems, "unlock android no play")
    if server_calls(page, calls) or errors:
        problems.append(f"unlock android no play: requests to our server {server_calls(page, calls)}, page errors {errors[:3]}")
    ctx.close()

    # 3. Google Play sets up, but this order does not go through: a calm card with the code, not
    #    "Play is not reachable", and the next offer still has the buy button
    ctx, page, calls, errors = app(PLAY_FAILS_APP)
    page.click("#btn-settings")
    page.click("#btn-full")
    page.wait_for_timeout(150)
    page.click("#ov-buttons button >> nth=0")  # Voor ouders: kopen
    solve_gate(page, "nl")
    page.wait_for_timeout(400)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    text = page.inner_text("#ov-text")
    page.screenshot(path=str(SHOTS / "unlock-android-buy-fails.png"))
    if labels != ["Code invullen", "Later"] or "lukte nu niet" not in text or "niet bereikbaar" in text or "Bazibo-code" not in text:
        problems.append(f"unlock android buy fails: the card shows {labels} with {text!r}")
    else:
        page.click("#ov-buttons button >> nth=1")  # Later
        page.click("#btn-full")
        page.wait_for_timeout(200)
        again = page.locator("#ov-buttons button").all_inner_texts()
        if again != ["Voor ouders: kopen", "Aankoop herstellen", "Later"]:
            problems.append(f"unlock android buy fails: after one failed order the offer shows {again}")
        page.click("#ov-parents button")  # Al een code? Vul hem hier in
        solve_gate(page, "nl")
        page.wait_for_selector(".code-input")
        page.fill(".code-input", codes["d"])
        page.click("#ov-buttons button >> nth=0")
        page.wait_for_timeout(400)
        if not page.evaluate("window.__bubbels.full()"):
            problems.append("unlock android buy fails: the code did not open everything")
    page.click("#ov-buttons button >> nth=0") if page.is_visible("#overlay") else None
    if server_calls(page, calls) or errors:
        problems.append(f"unlock android buy fails: requests to our server {server_calls(page, calls)}, page errors {errors[:3]}")
    ctx.close()

    # 4. "Aankoop herstellen" finds no Play purchase: one calm line for a parent who bought on the
    #    website (Mark, 3 Dec 2026), and "Code invullen" leads to the code field (no link, no price)
    ctx, page, calls, errors = app(UNOWNED_APP)
    page.click("#btn-settings")
    page.click("#btn-full")
    page.wait_for_timeout(150)
    page.click("#ov-buttons button >> nth=1")  # Aankoop herstellen
    solve_gate(page, "nl")
    page.wait_for_timeout(400)
    labels = page.locator("#ov-buttons button").all_inner_texts()
    text = page.inner_text("#ov-text")
    page.screenshot(path=str(SHOTS / "unlock-android-restore-none.png"))
    if labels != ["Code invullen", "Later"] or "geen aankoop gevonden" not in text or "Gekocht op de website? Vul dan je code in." not in text \
            or any(w in text for w in ("bazibo.nl", "€", "http", "Stripe")):
        problems.append(f"unlock android restore none: the card shows {labels} with {text!r}")
    else:
        page.click("#ov-buttons button >> nth=0")  # Code invullen
        page.wait_for_timeout(150)
        if not page.is_visible(".code-input"):
            problems.append("unlock android restore none: 'Code invullen' did not open the code field")
    if server_calls(page, calls) or errors:
        problems.append(f"unlock android restore none: requests to our server {server_calls(page, calls)}, page errors {errors[:3]}")
    ctx.close()


HOME_GRID_JS = """() => {
  const groups = [...document.querySelectorAll('#tile-groups .tile-group')].map((g) => {
    const box = g.getBoundingClientRect();
    const tiles = [...g.querySelectorAll('.tile')].map((t) => t.getBoundingClientRect());
    const rows = [];
    for (const r of tiles) {
      const row = rows.find((x) => Math.abs(x.top - r.top) < 2);
      if (row) row.n++; else rows.push({ top: r.top, n: 1 });
    }
    return { id: g.dataset.group, width: box.width, left: box.left, right: box.right, rows: rows.map((x) => x.n),
      small: tiles.filter((r) => r.width < 48 || r.height < 48).length,
      tw: tiles.map((r) => r.width), out: tiles.filter((r) => r.left < box.left - 0.5 || r.right > box.right + 0.5).length };
  });
  const s = getComputedStyle(document.getElementById('tile-groups'));
  return { groups, min: parseFloat(s.getPropertyValue('--tile-min')), scroll: document.documentElement.scrollWidth, vw: innerWidth };
}"""


def home_grid(browser, base, problems):
    """Balanced rows on the home screen (Mark, 27 Nov 2026: "Should be 2*4 tiles", Leren was 7 and
    one alone): at 1920x1080, 1366x768, 1024x768, 820x1180, 390x844, 844x390, 360x640 and
    320x568 no section ends with one tile alone in a row of its own (at 2 columns an odd count
    ends in one centred tile), every section is as wide as the others, the tiles are
    --tile-min or wider and 48 px or more, inside their section, and nothing scrolls sideways;
    also after a resize from wide to narrow. Screenshots `shots/home-grid-<w>x<h>-<n>.png`, one per screenful."""
    sizes = ((1920, 1080), (1366, 768), (1024, 768), (820, 1180), (390, 844), (844, 390), (360, 640), (320, 568))
    for w, h in sizes:
        mobile = w < 1000
        ctx = browser.new_context(locale="nl-NL", viewport={"width": w, "height": h}, device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.wait_for_timeout(200)
        checks = [("", w, h)]
        if (w, h) == (1920, 1080):
            checks.append((" after a resize", 700, 900))
        for when, cw, ch in checks:
            if when:
                page.set_viewport_size({"width": cw, "height": ch})
                page.wait_for_timeout(300)
            label = f"home grid {cw}x{ch}{when}"
            got = page.evaluate(HOME_GRID_JS)
            print(f"[home grid] {cw}x{ch}{when}: " + ", ".join(f"{g['id']} {g['rows']} {g['width']:.0f}px" for g in got["groups"]))
            widths = [g["width"] for g in got["groups"]]
            if max(widths) - min(widths) > 1:
                problems.append(f"{label}: the sections are not equally wide: {[round(x) for x in widths]}")
            for g in got["groups"]:
                # at 2 columns (320 px) an odd count ends in one centred tile: 3 would be under --tile-min
                if len(g["rows"]) > 1 and g["rows"][-1] == 1 and max(g["rows"]) > 2:
                    problems.append(f"{label}: {g['id']} ends with one tile alone: rows {g['rows']}")
                if max(g["rows"]) - min(g["rows"]) > 1:
                    problems.append(f"{label}: {g['id']} rows are not balanced: {g['rows']}")
                if g["small"]:
                    problems.append(f"{label}: {g['id']} has {g['small']} tiles under 48 px")
                if min(g["tw"]) < got["min"] - 1:
                    problems.append(f"{label}: {g['id']} tiles {min(g['tw']):.0f} px, under --tile-min {got['min']}")
                if g["out"] or g["left"] < -0.5 or g["right"] > got["vw"] + 0.5:
                    problems.append(f"{label}: {g['id']} sticks out ({g['left']:.0f}..{g['right']:.0f}, {g['out']} tiles outside)")
            if got["scroll"] > got["vw"] + 1:
                problems.append(f"{label}: the page scrolls sideways ({got['scroll']} > {got['vw']})")
            # the home scrolls inside #screen-home: one shot per screenful, -1 at the top
            total = page.evaluate("document.getElementById('screen-home').scrollHeight")
            for k in range(min(6, -(-total // ch))):
                page.evaluate(f"document.getElementById('screen-home').scrollTop = {k * ch}")
                page.wait_for_timeout(80)
                page.screenshot(path=str(SHOTS / f"home-grid-{cw}x{ch}-{k + 1}.png"))
            page.evaluate("document.getElementById('screen-home').scrollTop = 0")
        if errors:
            problems.append(f"home grid {w}x{h}: page errors {errors[:2]}")
        ctx.close()

# ---------- batch 1 of Mark's ideas (issue #136): Blokkenregen, Mollentuin, Steen papier schaar,
# Kralenketting. Shared helpers first. ----------

def bz_page(browser, base, w=390, h=844, lang="nl", owned=False, touch=True, csp=False):
    """A fresh context and page on the home screen: (ctx, page, cdp, errors, foreign)."""
    ctx = browser.new_context(bypass_csp=not csp, locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": w, "height": h},
                              device_scale_factor=2, is_mobile=touch, has_touch=touch)
    if owned:
        ctx.add_init_script(OWNED_APP)
    if csp:
        ctx.add_init_script("document.addEventListener('securitypolicyviolation', (e) => (window.__csp = window.__csp || []).push(`${e.violatedDirective} ${e.blockedURI}`))")
    page = ctx.new_page()
    cdp = ctx.new_cdp_session(page)
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    return ctx, page, cdp, errors, foreign


def bz_done(label, page, errors, foreign, problems):
    if page.locator("audio").count() or page.evaluate("typeof speechSynthesis !== 'undefined' && speechSynthesis.speaking"):
        problems.append(f"{label}: something speaks")
    if errors:
        problems.append(f"{label}: page errors {errors[:3]}")
    if foreign:
        problems.append(f"{label}: requests outside the app {foreign[:3]}")
    csp = page.evaluate("window.__csp || []")
    if csp:
        problems.append(f"{label}: the CSP blocked {csp[:3]}")


def bz_wait(page, js, timeout=4000):
    """Poll a condition with page.evaluate (wait_for_function evaluates a string, which the real CSP blocks)."""
    for _ in range(max(1, timeout // 50)):
        if page.evaluate(js):
            return True
        page.wait_for_timeout(50)
    return False


def bz_on_screen(b, w, h):
    return bool(b) and b["x"] >= -0.5 and b["y"] >= -0.5 and b["x"] + b["width"] <= w + 0.5 and b["y"] + b["height"] <= h + 0.5


def bz_overlap(a, b):
    return a["x"] < b["x"] + b["width"] - 0.5 and b["x"] < a["x"] + a["width"] - 0.5 and a["y"] < b["y"] + b["height"] - 0.5 and b["y"] < a["y"] + a["height"] - 0.5


def bz_tile(page, gid, want_name, want_group, label, problems):
    """The game's tile: its name and its section; then a real tap opens its menu."""
    name = page.inner_text(f"#tile-{gid} .tile-name").strip()
    if name != want_name:
        problems.append(f"{label}: the tile says {name!r}")
    group = page.evaluate(f"document.querySelector('#tile-{gid}').closest('.tile-group').querySelector('.group-name').textContent")
    if group != want_group:
        problems.append(f"{label}: the tile is in {group!r}, not {want_group!r}")
    page.locator(f"#tile-{gid}").scroll_into_view_if_needed()
    page.locator(f"#tile-{gid}").screenshot(path=str(SHOTS / f"{gid}-tile.png"))
    page.locator(f"#tile-{gid}").tap()
    page.wait_for_timeout(150)


def bz_locked_offers_ok(page, sel, menu, label, problems):
    """A locked choice (in the fold) offers only OK on the web, and OK leaves the child on the menu."""
    choose(page, sel, tap=True)
    page.wait_for_timeout(150)
    if card_buttons(page) != [TEXT["nl"]["ok"]]:
        problems.append(f"{label}: the locked {sel} offers {card_buttons(page)}, not the web's OK")
    if where(page)[1]:
        page.click("#ov-buttons button")
        page.wait_for_timeout(120)
    if where(page) != [menu, False]:
        problems.append(f"{label}: after OK on {sel}: {where(page)}")


def bz_finger(cdp, page, pts, steps=6, hold=0):
    """One finger along these points (touch events), then up."""
    x, y = pts[0]
    pi_touch(cdp, "touchStart", [{"x": x, "y": y}])
    if hold:
        page.wait_for_timeout(hold)
    for (x1, y1) in pts[1:]:
        for k in range(1, steps + 1):
            pi_touch(cdp, "touchMove", [{"x": x + (x1 - x) * k / steps, "y": y + (y1 - y) * k / steps}])
        x, y = x1, y1
    pi_touch(cdp, "touchEnd", [])
    page.wait_for_timeout(50)


# ---------- Blokkenregen (Block Rain) ----------

def bk_state(page):
    return page.evaluate("window.__bubbels.blokken.state()")


def bk_place(page, cdp, use_buttons=False):
    """Put the falling shape where a careful child would, by real input: taps on the well turn it,
    a finger slides it (or the buttons), a swipe down drops it. Returns the state after the drop."""
    best = page.evaluate("window.__bubbels.blokken.best()")
    st = bk_state(page)
    guard = 0
    while st["piece"]["rot"] != best["rot"] and guard < 4:
        guard += 1
        if use_buttons:
            page.locator("#bk-pad [data-act='turn']").tap()
        else:
            x, y = page.evaluate(f"window.__bubbels.blokken.at({st['w'] // 2}, {st['h'] // 2})")
            bz_finger(cdp, page, [(x, y)], steps=1)
        page.wait_for_timeout(40)
        st = bk_state(page)
    dx = best["x"] - st["piece"]["x"]
    if dx:
        if use_buttons:
            for _ in range(abs(dx)):
                page.locator(f"#bk-pad [data-act='{'right' if dx > 0 else 'left'}']").tap()
                page.wait_for_timeout(30)
        else:
            x, y = page.evaluate(f"window.__bubbels.blokken.at({st['piece']['x']}, {max(0, st['piece']['y'])})")
            bz_finger(cdp, page, [(x, y + 2), (x + dx * st["cell"], y + 4)], steps=max(3, abs(dx) * 3))
    st = bk_state(page)
    n = st["rows"], st["board"]
    if use_buttons:
        page.locator("#bk-pad [data-act='drop']").tap()
    else:
        x, y = page.evaluate(f"window.__bubbels.blokken.at({st['w'] // 2}, 1)")
        bz_finger(cdp, page, [(x, y), (x, y + 3 * st["cell"])], steps=4)
    page.wait_for_timeout(60)
    return best


def bk_wait_calm(page, timeout=3000):
    page.wait_for_function("!window.__bubbels.blokken.state().busy", timeout=timeout)


def blokken_flow(browser, base, problems):
    """Blokkenregen at 390x844 by real touch: the tile in Actie, 6-7 and 8-10 in the fold offering
    only OK on the web; a 3-5 round after the how-to card: a tap on the well turns the shape, a finger
    slides it square by square, a swipe down drops it, the shape falls by itself a row a second (and
    stops on the menu and in the background), the shadow shows where it lands; played to its 5 rows
    by real input (fingers and the buttons), a full row floating away; a full well empties gently and
    play goes on (one help, 2 stars); the end card, saved per age with the last age; back + keep
    playing, the Android back button; no voice, nothing from outside."""
    label = "blokken"
    ctx, page, cdp, errors, foreign = bz_page(browser, base)
    bz_tile(page, "blokken", "Blokkenregen", "Actie", label, problems)
    if where(page) != ["blokken-menu", False]:
        problems.append(f"{label}: the tile opened {where(page)}")
    ages = page.eval_on_selector_all("#blokken-menu .bk-age", "els => els.map(e => [e.dataset.age, e.classList.contains('locked'), !!e.closest('details.full-fold')])")
    if ages != [["a3", False, False], ["a6", True, True], ["a8", True, True]]:
        problems.append(f"{label}: the age cards are {ages}")
    page.screenshot(path=str(SHOTS / "blokken-menu-390x844.png"), full_page=True)
    for age in ("a6", "a8"):
        bz_locked_offers_ok(page, f"#blokken-menu .bk-age[data-age='{age}']", "blokken-menu", label, problems)
    page.locator("#blokken-menu .bk-age[data-age='a3']").tap()
    page.wait_for_timeout(200)
    if not where(page)[1] or page.inner_text("#ov-title") != "Blokkenregen":
        problems.append(f"{label}: the first round opens without the how-to card ({where(page)})")
    page.screenshot(path=str(SHOTS / "blokken-how-390x844.png"))
    if bk_state(page)["falling"]:
        problems.append(f"{label}: the shape falls behind the how-to card")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    st = bk_state(page)
    if st["w"] != 6 or st["h"] != 10 or st["goal"] != 5 or not st["falling"]:
        problems.append(f"{label}: the 3-5 round starts as {st}")
    if st["cell"] < 44:
        problems.append(f"{label}: squares of {st['cell']} px for the youngest at 390x844")
    # the fall: a row a second, by itself
    y0 = st["piece"]["y"]
    page.wait_for_timeout(1150)
    if bk_state(page)["piece"]["y"] != y0 + 1:
        problems.append(f"{label}: the shape did not fall one row in a second ({y0} -> {bk_state(page)['piece']['y']})")
    # a tap turns
    st = bk_state(page)
    x, y = page.evaluate(f"window.__bubbels.blokken.at({st['w'] // 2}, {st['h'] - 2})")
    bz_finger(cdp, page, [(x, y)], steps=1)
    if bk_state(page)["piece"]["rot"] != (st["piece"]["rot"] + 1) % 4:
        problems.append(f"{label}: a tap on the well did not turn the shape ({st['piece']} -> {bk_state(page)['piece']})")
    # a finger slides it two squares left, then a swipe down drops it
    st = bk_state(page)
    x, y = page.evaluate(f"window.__bubbels.blokken.at({st['piece']['x']}, {st['h'] - 3})")
    bz_finger(cdp, page, [(x, y), (x - 2 * st["cell"], y + 3)], steps=8)
    if bk_state(page)["piece"]["x"] != max(0, st["piece"]["x"] - 2):
        problems.append(f"{label}: a slide of two squares left moved the shape to {bk_state(page)['piece']['x']} from {st['piece']['x']}")
    page.screenshot(path=str(SHOTS / "blokken-play-390x844.png"))
    if page.evaluate("document.querySelector('#bk-ghost').childElementCount") == 0:
        problems.append(f"{label}: no shadow where the shape will land")
    before = sum(1 for v in bk_state(page)["board"] if v)
    st = bk_state(page)
    x, y = page.evaluate(f"window.__bubbels.blokken.at({st['w'] // 2}, 2)")
    bz_finger(cdp, page, [(x, y), (x, y + 3 * st["cell"])], steps=4)
    page.wait_for_timeout(80)
    after = bk_state(page)
    if sum(1 for v in after["board"] if v) <= before or after["piece"]["y"] > 1:
        problems.append(f"{label}: the swipe down did not drop the shape ({after['piece']})")
    # play to the goal: fingers for the first shapes, then the buttons
    k = 0
    shot = False
    while not bk_state(page)["done"] and k < 60:
        bk_wait_calm(page)
        if bk_state(page)["done"]:
            break
        rows = bk_state(page)["rows"]
        bk_place(page, cdp, use_buttons=k % 2 == 1)
        if bk_state(page)["rows"] > rows and not shot:
            page.screenshot(path=str(SHOTS / "blokken-row-390x844.png"))
            shot = True
            if "rij" not in page.inner_text("#bk-status"):
                problems.append(f"{label}: a full row says {page.inner_text('#bk-status')!r}")
        k += 1
        if bk_state(page)["rows"] >= 2 and not bk_state(page)["helps"] and not bk_state(page)["done"]:
            # a full well: the next landing empties it gently, and play goes on (from 2 rows on, not at
            # exactly 3: a random round can clear two rows at once and jump from 2 to 4; seen in CI)
            bk_wait_calm(page)
            page.evaluate("window.__bubbels.blokken.fill()")
            page.locator("#bk-pad [data-act='drop']").tap()
            page.wait_for_timeout(250)
            page.screenshot(path=str(SHOTS / "blokken-emptied-390x844.png"))
            if "opruimen" not in page.inner_text("#bk-status"):
                problems.append(f"{label}: a full well says {page.inner_text('#bk-status')!r}")
            bk_wait_calm(page)
            st = bk_state(page)
            if st["helps"] != 1 or any(st["board"]) or st["done"] or not st["piece"]:
                problems.append(f"{label}: after the full well {st}")
    if not bk_state(page)["done"]:
        problems.append(f"{label}: the round did not end ({bk_state(page)['rows']} rows)")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    if page.inner_text("#ov-title") != "Knap gedaan!" or card_buttons(page) != ["Nog een", "Menu"]:
        problems.append(f"{label}: the end card {page.inner_text('#ov-title')!r} {card_buttons(page)}")
    page.screenshot(path=str(SHOTS / "blokken-win-390x844.png"))
    saved = page.evaluate("window.__bubbels.save().games.blokken")
    if saved.get("random") != {"a3": 1} or saved.get("lastAge") != "a3":
        problems.append(f"{label}: saved {saved}")
    page.click("#ov-buttons button")  # Nog een
    page.wait_for_timeout(150)
    if where(page) != ["blokken", False] or bk_state(page)["n"] != 2:
        problems.append(f"{label}: Nog een opened {where(page)} round {bk_state(page)['n']}")
    page.locator("#blokken-back").tap()
    page.wait_for_timeout(150)
    if where(page) != ["blokken-menu", False] or not page.locator("#blokken-continue").count() or page.inner_text("#blokken-continue").strip() != "Verder spelen":
        problems.append(f"{label}: back from a round went to {where(page)} without Verder spelen")
    y0 = bk_state(page)["piece"]["y"]
    page.wait_for_timeout(1300)
    if bk_state(page)["falling"] or bk_state(page)["piece"]["y"] != y0:
        problems.append(f"{label}: the shape keeps falling on the menu")
    if "1 keer gehaald" not in page.inner_text("#blokken-menu .bk-age[data-age='a3']"):
        problems.append(f"{label}: the 3-5 card does not say 1 keer gehaald")
    if page.locator("#blokken-continue").count():
        page.locator("#blokken-continue").tap()
        page.wait_for_timeout(150)
    if where(page) != ["blokken", False] or not bk_state(page)["falling"]:
        problems.append(f"{label}: Verder spelen opened {where(page)}, falling {bk_state(page)['falling']}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["blokken-menu", False]:
        problems.append(f"{label}: the Android back button in a round went to {where(page)}")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["home", False]:
        problems.append(f"{label}: back from the menu went to {where(page)}")
    bz_done(label, page, errors, foreign, problems)
    ctx.close()


def blokken_layouts(browser, base, problems):
    """Every age (the full version) on phones (320x568, 390x844 in English, 568x320, 844x390),
    tablets (768x1024, 1024x768) and desktop: the well, every square and the four buttons on
    screen, the buttons 48 px or more and clear of the well, no sideways scroll, a shape moved by a
    real drag; the youngest's squares 44 px or more upright from 360 px wide (32 at 320); the English names (Block Rain); the
    real CSP on the tablet."""
    for w, h, lang in ((320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "nl"), (768, 1024, "nl"), (1024, 768, "en"), (1280, 800, "nl")):
        mobile = w < 1100
        label = f"blokken {w}x{h} {lang}"
        ctx, page, cdp, errors, foreign = bz_page(browser, base, w, h, lang, owned=True, touch=mobile, csp=(w, h) == (768, 1024))
        if lang == "en" and page.inner_text("#tile-blokken .tile-name").strip() != "Block Rain":
            problems.append(f"{label}: the tile says {page.inner_text('#tile-blokken .tile-name')!r}")
        page.click("#tile-blokken")
        page.wait_for_timeout(150)
        if page.locator("#blokken-menu .locked").count():
            problems.append(f"{label}: something is locked in the full version")
        page.screenshot(path=str(SHOTS / f"blokken-menu-{w}x{h}-{lang}.png"))
        for age in ("a3", "a6", "a8"):
            page.evaluate(f"window.__bubbels.blokken.start('{age}', 7)")
            page.wait_for_timeout(150)
            if where(page)[1]:
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            st = bk_state(page)
            r = page.locator("#bk-well").bounding_box()
            if not bz_on_screen(r, w, h):
                problems.append(f"{label} {age}: the well is off screen ({r})")
            if st["cell"] < 22 or (age == "a3" and h > w and st["cell"] < (44 if w >= 360 else 32)):
                problems.append(f"{label} {age}: squares of {st['cell']} px")
            for act in ("left", "turn", "right", "drop"):
                b = page.locator(f"#bk-pad [data-act='{act}']").bounding_box()
                if not bz_on_screen(b, w, h) or min(b["width"], b["height"]) < 48:
                    problems.append(f"{label} {age}: the {act} button is {b}")
                elif bz_overlap(b, r):
                    problems.append(f"{label} {age}: the {act} button covers the well")
            for sel in ("#blokken-back", "#bk-next", "#bk-status", "#bk-dots"):
                if not bz_on_screen(page.locator(sel).bounding_box(), w, h):
                    problems.append(f"{label} {age}: {sel} is not on screen")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label} {age}: the page scrolls sideways")
            x0 = st["piece"]["x"]
            x, y = page.evaluate(f"window.__bubbels.blokken.at({x0}, {st['h'] - 2})")
            if mobile:
                bz_finger(cdp, page, [(x, y), (x - st["cell"], y)], steps=5)
            else:
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(x - st["cell"] / 2, y, steps=3)
                page.mouse.move(x - st["cell"], y, steps=3)
                page.mouse.up()
            page.wait_for_timeout(60)
            if bk_state(page)["piece"]["x"] != x0 - 1:
                problems.append(f"{label} {age}: a drag of one square moved the shape from {x0} to {bk_state(page)['piece']['x']}")
            page.screenshot(path=str(SHOTS / f"blokken-{age}-{w}x{h}-{lang}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        bz_done(label, page, errors, foreign, problems)
        ctx.close()


# ---------- Mollentuin (Mole Garden) ----------

def ml_state(page):
    return page.evaluate("window.__bubbels.mollen.state()")


def ml_tap(page, cdp, i, hold=0):
    x, y = page.evaluate(f"window.__bubbels.mollen.at({i})")
    bz_finger(cdp, page, [(x, y)], steps=1, hold=hold)
    page.wait_for_timeout(60)


def mollen_flow(browser, base, problems):
    """Mollentuin at 390x844 by real touch: the tile in Puzzels, 6-7 and 8-10 in the fold offering
    only OK on the web; a 3-5 garden after the how-to card: the first tap is always safe and opens an
    area (the garden is made then), a held finger puts up a sign, the spade on a sign takes it away,
    the sign tool takes one down and puts one up by a tap, a tap on a mole only makes it peek (a sign
    that stays, one peek, a friendly line, never an end), the rest lifted by real taps; the end card (2 stars),
    saved per age with the last age; "Nog een tuin", back + keep playing, the Android back button; no
    voice, nothing from outside."""
    label = "mollen"
    ctx, page, cdp, errors, foreign = bz_page(browser, base)
    bz_tile(page, "mollen", "Mollentuin", "Puzzels", label, problems)
    if where(page) != ["mollen-menu", False]:
        problems.append(f"{label}: the tile opened {where(page)}")
    ages = page.eval_on_selector_all("#mollen-menu .ml-age", "els => els.map(e => [e.dataset.age, e.classList.contains('locked'), !!e.closest('details.full-fold')])")
    if ages != [["a3", False, False], ["a6", True, True], ["a8", True, True]]:
        problems.append(f"{label}: the age cards are {ages}")
    page.screenshot(path=str(SHOTS / "mollen-menu-390x844.png"), full_page=True)
    for age in ("a6", "a8"):
        bz_locked_offers_ok(page, f"#mollen-menu .ml-age[data-age='{age}']", "mollen-menu", label, problems)
    page.locator("#mollen-menu .ml-age[data-age='a3']").tap()
    page.wait_for_timeout(200)
    if not where(page)[1] or page.inner_text("#ov-title") != "Mollentuin":
        problems.append(f"{label}: the first garden opens without the how-to card ({where(page)})")
    page.screenshot(path=str(SHOTS / "mollen-how-390x844.png"))
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    st = ml_state(page)
    if st["made"] or st["w"] != 5 or st["cell"] < 44:
        problems.append(f"{label}: the 3-5 garden starts as {st}")
    ml_tap(page, cdp, 12)
    st = ml_state(page)
    if not st["made"] or 12 not in st["opened"] or len(st["opened"]) < 2 or 12 in st["moles"] or st["peeks"]:
        problems.append(f"{label}: the first tap opened {st['opened']} (moles {st['moles']}, peeks {st['peeks']})")
    page.screenshot(path=str(SHOTS / "mollen-first-390x844.png"))
    closed_moles = [m for m in st["moles"]]
    m1, m2 = closed_moles[0], closed_moles[1]
    ml_tap(page, cdp, m1, hold=950)
    if ml_state(page)["signs"] != [m1]:
        problems.append(f"{label}: a held finger on {m1} put up {ml_state(page)['signs']}")
    page.screenshot(path=str(SHOTS / "mollen-sign-390x844.png"))
    ml_tap(page, cdp, m1)
    if ml_state(page)["peeks"] or ml_state(page)["signs"] or "bordje is weg" not in page.inner_text("#ml-status"):
        problems.append(f"{label}: the spade on a sign did not take it away: {ml_state(page)['signs']}, says {page.inner_text('#ml-status')!r}")
    ml_tap(page, cdp, m1, hold=950)
    page.locator("#ml-tools [data-tool='sign']").tap()
    page.wait_for_timeout(80)
    ml_tap(page, cdp, m1)
    if ml_state(page)["signs"] or ml_state(page)["tool"] != "sign":
        problems.append(f"{label}: the sign tool did not take the held sign down: {ml_state(page)['signs']}")
    ml_tap(page, cdp, m1)
    if ml_state(page)["signs"] != [m1]:
        problems.append(f"{label}: the sign tool and a tap gave {ml_state(page)['signs']}")
    page.locator("#ml-tools [data-tool='dig']").tap()
    page.wait_for_timeout(80)
    ml_tap(page, cdp, m2)
    st = ml_state(page)
    if st["peeks"] != [m2] or m2 not in st["signs"] or st["done"] or "Oei" not in page.inner_text("#ml-status"):
        problems.append(f"{label}: a tap on a mole: peeks {st['peeks']} signs {st['signs']} done {st['done']} says {page.inner_text('#ml-status')!r}")
    ml_tap(page, cdp, m2)
    if ml_state(page)["peeks"] != [m2] or m2 not in ml_state(page)["signs"]:
        problems.append(f"{label}: a peeked mole lost its sign or peeked twice: {ml_state(page)}")
    page.screenshot(path=str(SHOTS / "mollen-peek-390x844.png"))
    k = 0
    while not ml_state(page)["done"] and k < 30:
        i = page.evaluate("window.__bubbels.mollen.next()")
        ml_tap(page, cdp, i)
        k += 1
    if not ml_state(page)["done"]:
        problems.append(f"{label}: the garden did not end")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    if page.inner_text("#ov-title") != "Knap gezocht!" or card_buttons(page) != ["Nog een tuin", "Menu"]:
        problems.append(f"{label}: the end card {page.inner_text('#ov-title')!r} {card_buttons(page)}")
    page.screenshot(path=str(SHOTS / "mollen-win-390x844.png"))
    saved = page.evaluate("window.__bubbels.save().games.mollen")
    if saved.get("random") != {"a3": 1} or saved.get("lastAge") != "a3":
        problems.append(f"{label}: saved {saved}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    st = ml_state(page)
    if where(page) != ["mollen", False] or st["made"] or st["n"] != 2:
        problems.append(f"{label}: Nog een tuin opened {where(page)} {st}")
    ml_tap(page, cdp, 0)
    page.locator("#mollen-back").tap()
    page.wait_for_timeout(150)
    if where(page) != ["mollen-menu", False] or not page.locator("#mollen-continue").count():
        problems.append(f"{label}: back from a garden went to {where(page)} without Verder spelen")
    elif "Klaar: 1" not in page.inner_text("#mollen-menu .ml-age[data-age='a3']"):
        problems.append(f"{label}: the 3-5 card does not count the garden")
    if page.locator("#mollen-continue").count():
        page.locator("#mollen-continue").tap()
        page.wait_for_timeout(150)
        if where(page) != ["mollen", False] or 0 not in ml_state(page)["opened"]:
            problems.append(f"{label}: Verder spelen opened {where(page)} without the lifted grass")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["mollen-menu", False]:
        problems.append(f"{label}: the Android back button in a garden went to {where(page)}")
    bz_done(label, page, errors, foreign, problems)
    ctx.close()


def mollen_layouts(browser, base, problems):
    """Every age (the full version) on phones (320x568, 390x844 in English, 568x320, 844x390),
    tablets (768x1024, 1024x768) and desktop: every square on screen (3-5 44 px or more, 6-7 38,
    the 9 by 9 garden 32), the tools 48 px or more and clear of the lawn, no sideways scroll, a first
    tap by a real tap or click; the English names (Mole Garden); the real CSP on the tablet."""
    floor = {"a3": 44, "a6": 38, "a8": 32}
    for w, h, lang in ((320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "nl"), (768, 1024, "nl"), (1024, 768, "en"), (1280, 800, "nl")):
        mobile = w < 1100
        label = f"mollen {w}x{h} {lang}"
        ctx, page, cdp, errors, foreign = bz_page(browser, base, w, h, lang, owned=True, touch=mobile, csp=(w, h) == (768, 1024))
        if lang == "en" and page.inner_text("#tile-mollen .tile-name").strip() != "Mole Garden":
            problems.append(f"{label}: the tile says {page.inner_text('#tile-mollen .tile-name')!r}")
        page.click("#tile-mollen")
        page.wait_for_timeout(150)
        if page.locator("#mollen-menu .locked").count():
            problems.append(f"{label}: something is locked in the full version")
        page.screenshot(path=str(SHOTS / f"mollen-menu-{w}x{h}-{lang}.png"))
        for age in ("a3", "a6", "a8"):
            page.evaluate(f"window.__bubbels.mollen.start('{age}', 5)")
            page.wait_for_timeout(150)
            if where(page)[1]:
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            st = ml_state(page)
            if st["cell"] < floor[age]:
                problems.append(f"{label} {age}: squares of {st['cell']} px")
            board = page.locator("#ml-board").bounding_box()
            if not bz_on_screen(board, w, h):
                problems.append(f"{label} {age}: the lawn is off screen ({board})")
            for sel in ("#mollen-back", "#mollen-new", "#ml-tools [data-tool='dig']", "#ml-tools [data-tool='sign']"):
                b = page.locator(sel).bounding_box()
                if not bz_on_screen(b, w, h) or min(b["width"], b["height"]) < 44:
                    problems.append(f"{label} {age}: {sel} is {b}")
                elif bz_overlap(b, board):
                    problems.append(f"{label} {age}: {sel} covers the lawn")
            if not bz_on_screen(page.locator("#ml-status").bounding_box(), w, h):
                problems.append(f"{label} {age}: the line of help is off screen")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label} {age}: the page scrolls sideways")
            mid = (st["h"] // 2) * st["w"] + st["w"] // 2
            x, y = page.evaluate(f"window.__bubbels.mollen.at({mid})")
            if mobile:
                bz_finger(cdp, page, [(x, y)], steps=1)
            else:
                page.mouse.click(x, y)
            page.wait_for_timeout(80)
            if mid not in ml_state(page)["opened"]:
                problems.append(f"{label} {age}: a first tap in the middle opened {ml_state(page)['opened'][:5]}")
            page.screenshot(path=str(SHOTS / f"mollen-{age}-{w}x{h}-{lang}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        bz_done(label, page, errors, foreign, problems)
        ctx.close()


# ---------- Steen, papier, schaar (Rock, Paper, Scissors) ----------

def sps_state(page):
    return page.evaluate("window.__bubbels.sps.state()")


def sps_round(page, mine, theirs, wait=True):
    """One round by a real tap on the child's hand, the friend's hand known (test hook)."""
    page.evaluate(f"window.__bubbels.sps.force('{theirs}')")
    page.locator(f"#sps-hands [data-hand='{mine}']").tap()
    if wait:
        page.wait_for_function("!window.__bubbels.sps.state().busy", timeout=4000)
        page.wait_for_timeout(60)


def sps_flow(browser, base, problems):
    """Steen, papier, schaar at 390x844 by real taps: the tile in Bordspellen, the rules as a picture
    in the menu, 5 games, the owl and the frog in the fold offering only OK on the web; against the
    otter after the how-to card: the count ("Steen... papier... schaar!", both fists shaking, the hands
    to pick waiting), a win explained by its picture, a tie that counts for nobody, a loss (the otter
    smiles), the match won 2-1 with the end card, saved; "Nog een potje"; back + keep playing; the count
    switched off in the menu (the round shows at once); the Android back button; no voice, nothing
    from outside."""
    label = "sps"
    ctx, page, cdp, errors, foreign = bz_page(browser, base)
    bz_tile(page, "sps", "Steen, papier, schaar", "Bordspellen", label, problems)
    if where(page) != ["sps-menu", False]:
        problems.append(f"{label}: the tile opened {where(page)}")
    if not page.locator("#sps-menu .sps-rules svg").count():
        problems.append(f"{label}: no rules picture in the menu")
    friends = page.eval_on_selector_all("#sps-menu .sps-friend", "els => els.map(e => [e.dataset.friend, e.classList.contains('locked'), !!e.closest('details.full-fold')])")
    if friends != [["otter", False, False], ["uil", True, True], ["kikker", True, True]]:
        problems.append(f"{label}: the friends are {friends}")
    page.screenshot(path=str(SHOTS / "sps-menu-390x844.png"), full_page=True)
    bz_locked_offers_ok(page, "#sps-menu .sps-best-card[data-best='5']", "sps-menu", label, problems)
    bz_locked_offers_ok(page, "#sps-menu .sps-friend[data-friend='uil']", "sps-menu", label, problems)
    page.locator("#sps-menu .sps-friend[data-friend='otter']").tap()
    page.wait_for_timeout(200)
    if not where(page)[1] or page.inner_text("#ov-title") != "Steen, papier, schaar":
        problems.append(f"{label}: the first match opens without the how-to card ({where(page)})")
    page.screenshot(path=str(SHOTS / "sps-how-390x844.png"))
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    st = sps_state(page)
    if st["friend"] != "otter" or st["best"] != 3 or not st["count"]:
        problems.append(f"{label}: the match starts as {st}")
    page.screenshot(path=str(SHOTS / "sps-start-390x844.png"))
    # a win, with the count
    sps_round(page, "steen", "schaar", wait=False)
    page.wait_for_timeout(120)
    if not sps_state(page)["busy"] or page.inner_text("#sps-say").strip() != "Steen…" or not page.locator("#sps-hands button[disabled]").count():
        problems.append(f"{label}: the count did not start: say {page.inner_text('#sps-say')!r}")
    page.screenshot(path=str(SHOTS / "sps-count-390x844.png"))
    page.wait_for_function("!window.__bubbels.sps.state().busy", timeout=4000)
    st = sps_state(page)
    status = page.inner_text("#sps-status")
    if (st["kid"], st["them"]) != (1, 0) or "Jij wint" not in status or "Steen maakt de schaar bot" not in status or not page.locator("#sps-why svg").count() or page.locator("#sps-kid-hand .sps-won-star").count() != 1 or page.locator("#sps-friend-hand .sps-won-star").count():
        problems.append(f"{label}: a win shows {st['kid']}-{st['them']}, says {status!r}")
    page.screenshot(path=str(SHOTS / "sps-win-round-390x844.png"))
    # a tie counts for nobody
    sps_round(page, "papier", "papier")
    st = sps_state(page)
    if (st["kid"], st["them"]) != (1, 0) or "Gelijk" not in page.inner_text("#sps-status"):
        problems.append(f"{label}: a tie gave {st['kid']}-{st['them']}, says {page.inner_text('#sps-status')!r}")
    # a loss: the otter smiles, gently
    sps_round(page, "schaar", "steen")
    st = sps_state(page)
    if (st["kid"], st["them"]) != (1, 1) or "Otter wint deze ronde" not in page.inner_text("#sps-status") or page.locator("#sps-friend-hand .sps-won-star").count() != 1:
        problems.append(f"{label}: a loss gave {st['kid']}-{st['them']}, says {page.inner_text('#sps-status')!r}")
    page.screenshot(path=str(SHOTS / "sps-lose-round-390x844.png"))
    sps_round(page, "schaar", "papier")
    st = sps_state(page)
    if not st["done"] or st["winner"] != "kid":
        problems.append(f"{label}: 2-1 did not end the match: {st}")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    if page.inner_text("#ov-title") != "Jij wint!" or card_buttons(page) != ["Nog een potje", "Menu"]:
        problems.append(f"{label}: the end card {page.inner_text('#ov-title')!r} {card_buttons(page)}")
    page.screenshot(path=str(SHOTS / "sps-end-390x844.png"))
    saved = page.evaluate("window.__bubbels.sps.saved()")
    if saved["stars"] != {"wins-otter": 1} or saved["lastFriend"] != "otter":
        problems.append(f"{label}: saved {saved}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if where(page) != ["sps", False] or sps_state(page)["history"]:
        problems.append(f"{label}: Nog een potje opened {where(page)} {sps_state(page)}")
    sps_round(page, "steen", "schaar")
    page.locator("#sps-back").tap()
    page.wait_for_timeout(150)
    if where(page) != ["sps-menu", False] or not page.locator("#sps-continue").count():
        problems.append(f"{label}: back from a match went to {where(page)} without Verder spelen")
    elif "1 keer gewonnen" not in page.inner_text("#sps-menu .sps-friend[data-friend='otter']"):
        problems.append(f"{label}: the otter's card does not count the win")
    page.locator("#sps-menu .sps-count-card[data-count='off']").tap()
    page.wait_for_timeout(100)
    if page.evaluate("window.__bubbels.sps.saved().count") is not False:
        problems.append(f"{label}: Meteen was not saved")
    if page.locator("#sps-continue").count():
        page.locator("#sps-continue").tap()
        page.wait_for_timeout(150)
    if where(page) != ["sps", False] or sps_state(page)["kid"] != 1:
        problems.append(f"{label}: Verder spelen opened {where(page)} {sps_state(page)}")
    sps_round(page, "papier", "steen", wait=False)
    page.wait_for_timeout(30)
    if sps_state(page)["busy"] or sps_state(page)["kid"] != 2:
        problems.append(f"{label}: without the count the round did not show at once ({sps_state(page)})")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["sps-menu", False]:
        problems.append(f"{label}: the Android back button on the end card went to {where(page)}")
    bz_done(label, page, errors, foreign, problems)
    ctx.close()


def sps_layouts(browser, base, problems):
    """Every friend (the full version, 5 games) on phones (320x568, 390x844 in English, 568x320,
    844x390), tablets (768x1024, 1024x768) and desktop: both hands in the arena, the picture of why
    and the line on screen, the three hands to pick 64 px or more, on screen and clear of the arena,
    no sideways scroll, a round by a real tap or click; the English names (Rock, Paper, Scissors);
    the real CSP on the tablet."""
    for w, h, lang in ((320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "nl"), (768, 1024, "nl"), (1024, 768, "en"), (1280, 800, "nl")):
        mobile = w < 1100
        label = f"sps {w}x{h} {lang}"
        ctx, page, cdp, errors, foreign = bz_page(browser, base, w, h, lang, owned=True, touch=mobile, csp=(w, h) == (768, 1024))
        if lang == "en" and page.inner_text("#tile-sps .tile-name").strip() != "Rock, Paper, Scissors":
            problems.append(f"{label}: the tile says {page.inner_text('#tile-sps .tile-name')!r}")
        page.click("#tile-sps")
        page.wait_for_timeout(150)
        if page.locator("#sps-menu .locked").count():
            problems.append(f"{label}: something is locked in the full version")
        page.screenshot(path=str(SHOTS / f"sps-menu-{w}x{h}-{lang}.png"))
        for k, friend in enumerate(("otter", "uil", "kikker")):
            page.evaluate(f"window.__bubbels.sps.start('{friend}', 5)")
            page.wait_for_timeout(150)
            if where(page)[1]:
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            mine, theirs = [("steen", "schaar"), ("papier", "schaar"), ("schaar", "papier")][k]
            page.evaluate(f"window.__bubbels.sps.force('{theirs}')")
            if mobile:
                page.locator(f"#sps-hands [data-hand='{mine}']").tap()
            else:
                page.click(f"#sps-hands [data-hand='{mine}']")
            bz_wait(page, "!window.__bubbels.sps.state().busy")
            page.wait_for_timeout(300)
            if len(sps_state(page)["history"]) != 1:
                problems.append(f"{label} {friend}: a tap did not play a round")
            arena = [page.locator(s).bounding_box() for s in ("#sps-kid-hand", "#sps-friend-hand")]
            for b in arena:
                if not bz_on_screen(b, w, h) or min(b["width"], b["height"]) < 64:
                    problems.append(f"{label} {friend}: a hand in the arena is {b}")
            if bz_overlap(arena[0], arena[1]):
                problems.append(f"{label} {friend}: the two hands overlap")
            for sel in ("#sps-why", "#sps-status", "#sps-back", "#sps-friend-face", "#sps-kid-pips", "#sps-friend-pips"):
                if not bz_on_screen(page.locator(sel).bounding_box(), w, h):
                    problems.append(f"{label} {friend}: {sel} is not on screen")
            for hand in ("steen", "papier", "schaar"):
                b = page.locator(f"#sps-hands [data-hand='{hand}']").bounding_box()
                if not bz_on_screen(b, w, h) or min(b["width"], b["height"]) < 64:
                    problems.append(f"{label} {friend}: the {hand} button is {b}")
                elif any(bz_overlap(b, a) for a in arena) or bz_overlap(b, page.locator("#sps-status").bounding_box()):
                    problems.append(f"{label} {friend}: the {hand} button covers the arena or the line")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label} {friend}: the page scrolls sideways")
            page.screenshot(path=str(SHOTS / f"sps-{friend}-{w}x{h}-{lang}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        bz_done(label, page, errors, foreign, problems)
        ctx.close()


# ---------- Kralenketting (Bead Patterns) ----------

def kr_state(page):
    return page.evaluate("window.__bubbels.kralen.state()")


def kr_drag(page, cdp, k, to, touch=True):
    """A real drag of tray bead k to a point (x, y): a finger (touch events) or the mouse."""
    x, y = page.evaluate(f"window.__bubbels.kralen.optAt({k})")
    tx, ty = to
    if touch:
        bz_finger(cdp, page, [(x, y), ((x + tx) / 2, (y + ty) / 2), (tx, ty)], steps=6)
    else:
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move((x + tx) / 2, (y + ty) / 2, steps=5)
        page.mouse.move(tx, ty, steps=5)
        page.mouse.up()
    page.wait_for_timeout(80)


def kr_next(page, i):
    """Wait until question i is on screen (after the found bead's moment)."""
    bz_wait(page, f"(() => {{ const s = window.__bubbels.kralen.state(); return s && (s.done || (s.i === {i} && !s.filled)); }})()", 5000)


def kr_answer_by_tap(page, cdp):
    st = kr_state(page)
    x, y = page.evaluate(f"window.__bubbels.kralen.optAt({st['right']})")
    bz_finger(cdp, page, [(x, y)], steps=1)
    page.wait_for_timeout(60)


def kralen_flow(browser, base, problems):
    """Kralenketting at 390x844 by real touch: the tile in Leren, 6-7, 8-10 and the random card in the
    fold offering only OK on the web; round t1-1 after the how-to card: a wrong bead dragged onto the
    empty place rolls back (greyed, counted once, a kind line), the right bead dropped off the string
    goes back, then dragged onto the place it fills it (the repeats bracketed); the next question with
    two wrong taps (the right bead glows after the first), the rest by taps; the end card (2 stars) saved with the last
    tier; the next round, back + keep playing, the Android back button; the end of the free part (t1-6)
    offers only OK and lands on the menu; no voice, nothing from outside."""
    label = "kralen"
    ctx, page, cdp, errors, foreign = bz_page(browser, base)
    bz_tile(page, "kralen", "Kralenketting", "Leren", label, problems)
    if where(page) != ["kralen-menu", False]:
        problems.append(f"{label}: the tile opened {where(page)}")
    cells = page.eval_on_selector_all("#kralen-menu .level-cell[data-round]", "els => els.map(e => [e.dataset.round, e.classList.contains('locked'), !!e.closest('details.full-fold')])")
    if [c for c in cells if c[0].startswith("t1")] != [[f"t1-{n}", False, False] for n in range(1, 7)] or any(not c[1] or not c[2] for c in cells if not c[0].startswith("t1")):
        problems.append(f"{label}: the rounds are {cells}")
    page.screenshot(path=str(SHOTS / "kralen-menu-390x844.png"), full_page=True)
    bz_locked_offers_ok(page, "#kralen-menu .level-cell[data-round='t3-1']", "kralen-menu", label, problems)
    bz_locked_offers_ok(page, "#kralen-menu .random-btn", "kralen-menu", label, problems)
    page.locator("#kralen-menu .level-cell[data-round='t1-1']").tap()
    page.wait_for_timeout(200)
    if not where(page)[1] or page.inner_text("#ov-title") != "Kralenketting":
        problems.append(f"{label}: the first round opens without the how-to card ({where(page)})")
    page.screenshot(path=str(SHOTS / "kralen-how-390x844.png"))
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    st = kr_state(page)
    page.screenshot(path=str(SHOTS / "kralen-q1-390x844.png"))
    if st["r"] < 18:
        problems.append(f"{label}: beads of radius {st['r']} at 390x844")
    gap = page.evaluate("window.__bubbels.kralen.gapAt()")
    wrong = [k for k in range(len(st["q"]["options"])) if k != st["right"]]
    kr_drag(page, cdp, wrong[0], (gap[0], gap[1]))
    st = kr_state(page)
    if st["tried"] != [wrong[0]] or st["filled"] or st["mistakes"] != 1 or "nog eens" not in page.inner_text("#kr-status"):
        problems.append(f"{label}: a wrong bead on the place: tried {st['tried']} filled {st['filled']} mistakes {st['mistakes']} says {page.inner_text('#kr-status')!r}")
    page.screenshot(path=str(SHOTS / "kralen-wrong-390x844.png"))
    # Pip (Mark: "een blij diertje"): curious at a bead that does not fit, never sad
    if st["bird"] != {"beads": 0, "mood": "puzzled"} or page.get_attribute("#kr-bird", "data-mood") != "puzzled":
        problems.append(f"{label}: after a wrong bead Pip is {st['bird']}")
    page.screenshot(path=str(SHOTS / "kralen-bird-puzzled-390x844.png"))
    kr_drag(page, cdp, st["right"], (30, 140))
    if kr_state(page)["filled"]:
        problems.append(f"{label}: the right bead dropped off the string still answered")
    kr_drag(page, cdp, st["right"], (gap[0] + 6, gap[1] - 4))
    bird_move = page.get_attribute("#kr-bird", "data-move")
    st = kr_state(page)
    if not st["filled"] or st["mistakes"] != 1 or "patroon" not in page.inner_text("#kr-status"):
        problems.append(f"{label}: the right bead on the place: filled {st['filled']}, says {page.inner_text('#kr-status')!r}")
    if not page.locator("#kr-string .kr-bracket").count():
        problems.append(f"{label}: no brackets under the repeats once the string is complete")
    page.screenshot(path=str(SHOTS / "kralen-right-390x844.png"))
    if st["bird"] != {"beads": 1, "mood": "cheer"} or bird_move != "hop":
        problems.append(f"{label}: after the right bead Pip is {st['bird']}, its move {bird_move!r}")
    page.screenshot(path=str(SHOTS / "kralen-bird-cheer-390x844.png"))
    kr_next(page, 1)
    st = kr_state(page)
    if st["bird"] != {"beads": 1, "mood": "happy"}:
        problems.append(f"{label}: on the next string Pip is {st['bird']}")
    for k in [k for k in range(len(st["q"]["options"])) if k != st["right"]][:2]:
        x, y = page.evaluate(f"window.__bubbels.kralen.optAt({k})")
        bz_finger(cdp, page, [(x, y)], steps=1)
        page.wait_for_timeout(60)
    st = kr_state(page)
    if not st["help"] or st["mistakes"] != 2 or not page.locator(f"#kr-tray .kr-opt.glow[data-k='{st['right']}']").count():
        problems.append(f"{label}: two wrong taps: help {st['help']} mistakes {st['mistakes']}")
    page.screenshot(path=str(SHOTS / "kralen-help-390x844.png"))
    for i in range(1, 6):
        kr_next(page, i)
        kr_answer_by_tap(page, cdp)
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=5000)
    if page.inner_text("#ov-title") != "Knap gedaan!" or card_buttons(page) != ["Volgende ronde", "Nog een keer", "Rondes"]:
        problems.append(f"{label}: the end card {page.inner_text('#ov-title')!r} {card_buttons(page)}")
    page.screenshot(path=str(SHOTS / "kralen-win-390x844.png"))
    if kr_state(page)["bird"] != {"beads": 6, "mood": "party"} or not page.locator("#ov-art .kr-ov-bird svg").count():
        problems.append(f"{label}: at the end Pip is {kr_state(page)['bird']}, on the card: {page.locator('#ov-art .kr-ov-bird').count()}")
    saved = page.evaluate("window.__bubbels.kralen.saved()")
    if saved["stars"] != {"t1-1": 2} or saved["lastTier"] != "t1":
        problems.append(f"{label}: saved {saved}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if where(page) != ["kralen", False] or kr_state(page)["roundId"] != "t1-2":
        problems.append(f"{label}: Volgende ronde opened {where(page)} {kr_state(page) and kr_state(page)['roundId']}")
    if kr_state(page)["bird"] != {"beads": 0, "mood": "happy"} or "party" in (page.get_attribute("#kr-bird", "class") or ""):
        problems.append(f"{label}: Pip in the next round is {kr_state(page)['bird']}, class {page.get_attribute('#kr-bird', 'class')}")
    kr_answer_by_tap(page, cdp)
    page.locator("#kralen-back").tap()
    page.wait_for_timeout(150)
    if where(page) != ["kralen-menu", False] or not page.locator("#kralen-continue").count():
        problems.append(f"{label}: back from a round went to {where(page)} without Verder spelen")
    else:
        page.locator("#kralen-continue").tap()
        page.wait_for_timeout(150)
        if where(page) != ["kralen", False] or kr_state(page)["i"] != 1 or kr_state(page)["filled"]:
            problems.append(f"{label}: Verder spelen opened {where(page)} at question {kr_state(page)['i']}")
        cls = page.get_attribute("#kr-bird", "class") or ""
        if "hop" in cls or "tilt" in cls:
            problems.append(f"{label}: Verder spelen replays Pip's move ({cls})")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(100)
    if where(page) != ["kralen-menu", False]:
        problems.append(f"{label}: the Android back button in a round went to {where(page)}")
    # the end of the free part
    page.evaluate("window.__bubbels.kralen.start('t1-6')")
    page.wait_for_timeout(150)
    for i in range(6):
        kr_next(page, i)
        kr_answer_by_tap(page, cdp)
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=5000)
    if "laatste gratis" not in page.inner_text("#ov-text") or card_buttons(page)[0] != "Meer rondes":
        problems.append(f"{label}: the last free round ends with {page.inner_text('#ov-text')!r} {card_buttons(page)}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if card_buttons(page) != [TEXT["nl"]["ok"]]:
        problems.append(f"{label}: Meer rondes offers {card_buttons(page)}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(120)
    if where(page) != ["kralen-menu", False] or page.evaluate("window.__bubbels.kralen.saved().stars['t1-6']") != 3:
        problems.append(f"{label}: after the offer {where(page)}, saved {page.evaluate('window.__bubbels.kralen.saved()')}")
    bz_done(label, page, errors, foreign, problems)
    ctx.close()


def kralen_layouts(browser, base, problems):
    """Every tier (the full version) on phones (320x568, 390x844 in English, 568x320, 844x390),
    tablets (768x1024, 1024x768) and desktop, and the longest string (a growing pattern, 14 beads):
    every bead and the empty place inside the string's box, beads of 14 px radius or more, the tray's
    beads 64 px or more, on screen and clear of the string, no sideways scroll; the right bead dragged
    onto the empty place by a real finger or the mouse fills it; the English names (Bead Patterns);
    the real CSP on the tablet."""
    for w, h, lang in ((320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "nl"), (768, 1024, "nl"), (1024, 768, "en"), (1280, 800, "nl")):
        mobile = w < 1100
        label = f"kralen {w}x{h} {lang}"
        ctx, page, cdp, errors, foreign = bz_page(browser, base, w, h, lang, owned=True, touch=mobile, csp=(w, h) == (768, 1024))
        if lang == "en" and page.inner_text("#tile-kralen .tile-name").strip() != "Bead Patterns":
            problems.append(f"{label}: the tile says {page.inner_text('#tile-kralen .tile-name')!r}")
        page.click("#tile-kralen")
        page.wait_for_timeout(150)
        if page.locator("#kralen-menu .locked").count():
            problems.append(f"{label}: something is locked in the full version")
        page.screenshot(path=str(SHOTS / f"kralen-menu-{w}x{h}-{lang}.png"))
        for tier in ("t1", "t2", "t3", "grow"):
            if tier == "grow":
                page.evaluate("window.__bubbels.kralen.random('t3', 11)")
            else:
                page.evaluate(f"window.__bubbels.kralen.start('{tier}-1')")
            page.wait_for_timeout(150)
            if where(page)[1]:
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            if tier == "grow":
                for i in range(6):
                    if kr_state(page)["q"]["kind"] == "grow":
                        break
                    kr_answer_by_tap(page, cdp)
                    kr_next(page, i + 1)
                if kr_state(page)["q"]["kind"] != "grow":
                    problems.append(f"{label}: no growing pattern in random t3 seed 11")
            st = kr_state(page)
            box = page.locator("#kr-stringbox").bounding_box()
            if not bz_on_screen(box, w, h):
                problems.append(f"{label} {tier}: the string is off screen ({box})")
            if st["r"] < 14:
                problems.append(f"{label} {tier}: beads of radius {st['r']:.1f} for {len(st['q']['seq'])} beads")
            pos = page.evaluate("[...document.querySelectorAll('#kr-string > g')].map((g) => { const r = g.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; })")
            for (x, y, bw, bh) in pos:
                if x < box["x"] - 0.5 or y < box["y"] - 0.5 or x + bw > box["x"] + box["width"] + 0.5 or y + bh > box["y"] + box["height"] + 0.5:
                    problems.append(f"{label} {tier}: a bead sticks out of the string's box")
                    break
            for k in range(len(st["q"]["options"])):
                b = page.locator(f"#kr-tray .kr-opt[data-k='{k}']").bounding_box()
                if not bz_on_screen(b, w, h) or min(b["width"], b["height"]) < 64:
                    problems.append(f"{label} {tier}: tray bead {k} is {b}")
                elif bz_overlap(b, box):
                    problems.append(f"{label} {tier}: tray bead {k} covers the string")
            for sel in ("#kralen-back", "#kr-status", "#kr-dots", "#kr-bird"):
                if not bz_on_screen(page.locator(sel).bounding_box(), w, h):
                    problems.append(f"{label} {tier}: {sel} is not on screen")
            bird = page.locator("#kr-bird").bounding_box()
            if bird and (min(bird["width"], bird["height"]) < 40 or any(bz_overlap(bird, o) for o in [box, page.locator("#kr-status").bounding_box(), page.locator("#kr-tray").bounding_box()])):
                problems.append(f"{label} {tier}: Pip is {bird}, over the string, the line or the tray")
            if page.evaluate("document.documentElement.scrollWidth") > w:
                problems.append(f"{label} {tier}: the page scrolls sideways")
            page.screenshot(path=str(SHOTS / f"kralen-{tier}-{w}x{h}-{lang}.png"))
            gap = page.evaluate("window.__bubbels.kralen.gapAt()")
            kr_drag(page, cdp, st["right"], (gap[0], gap[1]), touch=mobile)
            if not kr_state(page)["filled"]:
                problems.append(f"{label} {tier}: the right bead dragged onto the place did not fill it")
            if tier == "t1" and (w, h) in ((390, 844), (844, 390)):
                page.screenshot(path=str(SHOTS / f"kralen-bird-cheer-{w}x{h}-{lang}.png"))
            page.evaluate("window.__bubbels.back()")
            page.wait_for_timeout(100)
        if (w, h) in ((390, 844), (844, 390), (320, 568), (568, 320)):
            # the end card with Pip's party: its buttons in sight
            page.evaluate("window.__bubbels.kralen.start('t1-2')")
            for i in range(6):
                kr_next(page, i)
                kr_answer_by_tap(page, cdp) if mobile else page.click(f"#kr-tray .kr-opt[data-k='{kr_state(page)['right']}']")
            page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=5000)
            page.wait_for_timeout(500)
            if not page.locator("#ov-art .kr-ov-bird svg").count():
                problems.append(f"{label}: no Pip on the end card")
            for k in range(page.locator("#ov-buttons button").count()):
                if not bz_on_screen(page.locator("#ov-buttons button").nth(k).bounding_box(), w, h):
                    problems.append(f"{label}: end card button {k} is off screen with Pip on the card")
            page.screenshot(path=str(SHOTS / f"kralen-bird-party-{w}x{h}-{lang}.png"))
        bz_done(label, page, errors, foreign, problems)
        ctx.close()


# ---------- batch 2 (1 Dec 2026, issue #136): Disco, DJ-set, Afval sorteren, Limonade ----------

B2_SIZES = ((390, 844, "nl"), (320, 568, "nl"), (768, 1024, "en"), (844, 390, "nl"))
HIDE_JS = "Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange'))"
SHOW_JS = "delete document.hidden; document.dispatchEvent(new Event('visibilitychange'))"
# every visible button (and slider) on the active screen: its size and whether it is inside the viewport
B2_TARGETS_JS = r"""(sel) => [...document.querySelectorAll('.screen.active ' + sel)].filter((el) => el.offsetParent && !el.closest('[hidden]'))
  .map((el) => { const r = el.getBoundingClientRect(); return { id: el.id || el.dataset.move || el.dataset.song || el.dataset.bin || el.dataset.i || (el.dataset.track ? el.dataset.track + (el.dataset.n || '') : el.className.split(' ').slice(-1)[0]),
    w: r.width, h: r.height, out: r.left < -0.5 || r.top < -0.5 || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5 }; })"""


def b2_context(browser, w, h, lang="nl", owned=False, csp=False):
    mobile = w < 1000
    args = dict(locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
    if not csp:
        args["bypass_csp"] = True
    ctx = browser.new_context(**args)
    if owned:
        ctx.add_init_script(OWNED_APP)
    ctx.add_init_script("document.addEventListener('securitypolicyviolation', (e) => (window.__csp = window.__csp || []).push(`${e.violatedDirective} ${e.blockedURI}`))")
    return ctx


def b2_open(ctx, base):
    page = ctx.new_page()
    errors, foreign = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("request", lambda r: not r.url.startswith(base) and not r.url.startswith("data:") and foreign.append(r.url))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    return page, errors, foreign


def b2_tap(page, sel):
    loc = page.locator(sel).first
    if page.evaluate("navigator.maxTouchPoints > 0"):
        loc.tap()
    else:
        loc.click()


def b2_targets(page, sel, label, problems, least=48, onscreen=True):
    for t in page.evaluate(B2_TARGETS_JS, sel):
        if min(t["w"], t["h"]) < least - 0.5:
            problems.append(f"{label}: {t['id']} is {t['w']:.0f}x{t['h']:.0f} px")
        if t["out"] and onscreen:
            problems.append(f"{label}: {t['id']} is off screen")
    if page.evaluate("document.documentElement.scrollWidth") > page.viewport_size["width"]:
        problems.append(f"{label}: the page scrolls sideways")


def b2_end(page, label, errors, foreign, problems):
    if errors:
        problems.append(f"{label}: page errors {errors[:3]}")
    if foreign:
        problems.append(f"{label}: requests outside the app {foreign[:3]}")
    csp = page.evaluate("window.__csp || []")
    if csp:
        problems.append(f"{label}: the CSP blocked {csp[:3]}")


def disco_flow(browser, base, problems):
    """Disco under the real CSP by real taps (390x844, the web build): the tile in Creatief opens the
    disco quiet; a free song by a tap starts the music (the floor changes on the beat, the dancers
    bob, a player runs); a move button makes all three dance, a tap on a dancer makes that one dance
    the next move, the lights and the confetti; a locked song offers only OK on the web and the music
    stops; the play button starts the last song again; the app to the background stops the music and
    lets the audio context sleep; back home stops it too. Then every size (390x844, 320x568, 768x1024
    in English, 844x390): every button 48 px or more and on screen, the dancers in the room."""
    ctx = b2_context(browser, 390, 844, csp=True)
    page, errors, foreign = b2_open(ctx, base)
    label = "disco"
    if page.evaluate("document.querySelector('#tile-disco').closest('.tile-group').dataset.group") != "creative":
        problems.append("disco: the tile is not in Creatief")
    page.locator("#tile-disco").scroll_into_view_if_needed()
    page.locator("#tile-disco").screenshot(path=str(SHOTS / "disco-tile.png"))
    page.locator("#tile-disco").tap()
    page.wait_for_timeout(200)
    st = page.evaluate("window.__bubbels.disco.state()")
    if where(page) != ["disco", False] or st["playing"] or st["song"]:
        problems.append(f"disco: the tile opened {where(page)} with {st}")
    b2_tap(page, "#dc-songs .dc-song[data-song='blokjes']")
    page.wait_for_timeout(1600)
    st = page.evaluate("window.__bubbels.disco.state()")
    if st["song"] != "blokjes" or not st["playing"] or st["beats"] < 2 or st["players"] != 1:
        problems.append(f"disco: a tap on a song did not start it ({st})")
    floor = st["floor"]
    page.wait_for_timeout(700)
    if page.evaluate("window.__bubbels.disco.state().floor") == floor:
        problems.append("disco: the floor did not change with the beat")
    b2_tap(page, "#dc-moves .dc-move[data-move='jump']")
    page.wait_for_timeout(120)
    moving = page.evaluate("window.__bubbels.disco.state().moving")
    if set(moving.values()) != {"jump"}:
        problems.append(f"disco: the jump button moved {moving}")
    page.wait_for_timeout(900)
    b2_tap(page, "#dc-dancers .dn-punt")
    page.wait_for_timeout(120)
    st = page.evaluate("window.__bubbels.disco.state()")
    if st["moving"]["punt"] != "spin" or st["moving"]["bol"]:
        problems.append(f"disco: a tap on Punt (after a jump) made {st['moving']}")
    b2_tap(page, "#dc-lights")
    b2_tap(page, "#dc-confetti-btn")
    page.wait_for_timeout(300)
    st = page.evaluate("window.__bubbels.disco.state()")
    if st["lights"] != "sea" or st["confetti"] != 1 or page.locator("#dc-confetti i").count() < 20:
        problems.append(f"disco: lights {st['lights']}, confetti {st['confetti']}")
    page.screenshot(path=str(SHOTS / "disco-390x844.png"))
    # a locked song on the web: only OK, and the music stops
    b2_tap(page, "#dc-songs .dc-song[data-song='robotje']")
    page.wait_for_timeout(200)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"disco: a locked song offers {card_buttons(page)}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    st = page.evaluate("window.__bubbels.disco.state()")
    if st["playing"] or where(page) != ["disco", False]:
        problems.append(f"disco: after the offer {where(page)} playing {st['playing']}")
    if page.evaluate("[...document.querySelectorAll('#dc-songs .dc-song')].map((b) => b.classList.contains('locked'))") != [False, False, True, True]:
        problems.append("disco: the locked songs are not after the free ones")
    b2_tap(page, "#dc-play")
    page.wait_for_timeout(500)
    st = page.evaluate("window.__bubbels.disco.state()")
    if st["song"] != "blokjes" or not st["playing"]:
        problems.append(f"disco: play started {st['song']}, not the last song")
    # the background stops the music
    page.evaluate(HIDE_JS)
    page.wait_for_timeout(300)
    st = page.evaluate("window.__bubbels.disco.state()")
    if st["playing"] or st["players"] or st["audio"] != "suspended":
        problems.append(f"disco: in the background still playing ({st['playing']}, players {st['players']}, audio {st['audio']})")
    page.evaluate(SHOW_JS)
    b2_tap(page, "#dc-play")
    page.wait_for_timeout(300)
    page.locator("#disco-back").tap()
    page.wait_for_timeout(200)
    if where(page)[0] != "home" or page.evaluate("window.__bubbels.disco.state().players"):
        problems.append("disco: back home did not stop the music")
    b2_end(page, label, errors, foreign, problems)
    ctx.close()
    for w, h, lang in B2_SIZES:
        label = f"disco {w}x{h} {lang}"
        ctx = b2_context(browser, w, h, lang, owned=True)
        page, errors, foreign = b2_open(ctx, base)
        page.click("#tile-disco")
        page.wait_for_timeout(200)
        page.evaluate("window.__bubbels.disco.play('robotje')")
        page.wait_for_timeout(600)
        b2_tap(page, "#dc-moves .dc-move[data-move='arms']")
        page.wait_for_timeout(250)
        b2_targets(page, ".bar .btn, .dc-btn", label, problems)
        b2_targets(page, ".dn", label, problems, least=60)
        room = page.locator("#dc-room").bounding_box()
        for d in ("bol", "blokje", "punt"):
            r = page.locator(f"#dc-dancers .dn-{d}").bounding_box()
            if r["x"] < room["x"] - 1 or r["x"] + r["width"] > room["x"] + room["width"] + 1 or r["y"] < room["y"] - 1:
                problems.append(f"{label}: {d} stands outside the room")
        page.screenshot(path=str(SHOTS / f"disco-{w}x{h}-{lang}.png"))
        page.evaluate("window.__bubbels.disco.stop()")
        b2_end(page, label, errors, foreign, problems)
        ctx.close()


def dj_flow(browser, base, problems):
    """DJ-set under the real CSP by real taps and drags (390x844, the web build): the tile in
    Creatief; a beat pad by a tap starts the music on the beat, a bass pad joins in step, the same
    pad again turns it off; a locked third loop offers only OK on the web; a volume slider by a real
    drag; the tempo slider by a real drag; record: pads tapped while recording, stop, the set saved as
    a text the game reads back; all off; the set played back turns the same pads on; the background
    stops everything and lets the context sleep. Then every size: pads 48 px or more, every slider
    and button on screen."""
    ctx = b2_context(browser, 390, 844, csp=True)
    page, errors, foreign = b2_open(ctx, base)
    page.locator("#tile-dj").scroll_into_view_if_needed()
    page.locator("#tile-dj").screenshot(path=str(SHOTS / "dj-tile.png"))
    page.locator("#tile-dj").tap()
    page.wait_for_timeout(200)
    st = page.evaluate("window.__bubbels.dj.state()")
    if where(page) != ["dj", False] or st["playing"]:
        problems.append(f"dj: the tile opened {where(page)} {st}")
    b2_tap(page, "#dj-deck .dj-pad[data-track='beat'][data-n='1']")
    page.wait_for_timeout(700)
    b2_tap(page, "#dj-deck .dj-pad[data-track='bass'][data-n='2']")
    page.wait_for_timeout(800)
    st = page.evaluate("window.__bubbels.dj.state()")
    if not st["playing"] or st["loops"] != {"beat": 1, "bass": 2, "melody": 0, "fun": 0} or st["beats"] < 2:
        problems.append(f"dj: two pads did not play ({st})")
    b2_tap(page, "#dj-deck .dj-pad[data-track='bass'][data-n='2']")
    page.wait_for_timeout(150)
    if page.evaluate("window.__bubbels.dj.state().loops.bass") != 0:
        problems.append("dj: the same pad again did not turn it off")
    b2_tap(page, "#dj-deck .dj-pad[data-track='melody'][data-n='3']")
    page.wait_for_timeout(200)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"dj: a locked loop offers {card_buttons(page)}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    # a volume slider by a real drag down to the bottom, the tempo to the right
    vol = page.locator("#dj-deck .dj-beat .dj-vol").bounding_box()
    page.mouse.move(vol["x"] + vol["width"] / 2, vol["y"] + vol["height"] / 2)
    page.mouse.down()
    page.mouse.move(vol["x"] + vol["width"] / 2, vol["y"] + vol["height"] + 40, steps=6)
    page.mouse.up()
    tempo = page.locator("#dj-tempo-box .dj-slider").bounding_box()
    page.mouse.move(tempo["x"] + tempo["width"] / 2, tempo["y"] + tempo["height"] / 2)
    page.mouse.down()
    page.mouse.move(tempo["x"] + tempo["width"] + 30, tempo["y"] + tempo["height"] / 2, steps=6)
    page.mouse.up()
    st = page.evaluate("window.__bubbels.dj.state()")
    if st["vols"]["beat"] != 0 or st["bpm"] != 140:
        problems.append(f"dj: the sliders by real drags gave volume {st['vols']['beat']}, tempo {st['bpm']}")
    page.evaluate("window.__bubbels.dj.volume('beat', 8)")
    # record a short set
    b2_tap(page, "#dj-rec")
    page.wait_for_timeout(300)
    b2_tap(page, "#dj-deck .dj-pad[data-track='melody'][data-n='1']")
    page.wait_for_timeout(900)
    b2_tap(page, "#dj-deck .dj-pad[data-track='fun'][data-n='2']")
    page.wait_for_timeout(900)
    if not page.evaluate("window.__bubbels.dj.state().recording"):
        problems.append("dj: not recording")
    page.screenshot(path=str(SHOTS / "dj-recording-390x844.png"))
    b2_tap(page, "#dj-rec")
    page.wait_for_timeout(200)
    st = page.evaluate("window.__bubbels.dj.state()")
    ok = page.evaluate("async (s) => { const m = await import('./games/dj/mix.js'); const set = m.parseSet(s); return !!set && set.events.filter((e) => e.kind === 'loop').length >= 2 && set.start.loops[0] === 1; }", st["set"] or "")
    if st["recording"] or not ok:
        problems.append(f"dj: the recorded set {st['set']!r}")
    b2_tap(page, "#dj-off")
    page.wait_for_timeout(200)
    st = page.evaluate("window.__bubbels.dj.state()")
    if st["playing"] or any(st["loops"].values()):
        problems.append(f"dj: all off left {st}")
    b2_tap(page, "#dj-set")
    page.wait_for_timeout(2200)
    st = page.evaluate("window.__bubbels.dj.state()")
    if st["mode"] != "set" or st["loops"]["beat"] != 1 or st["loops"]["melody"] != 1:
        problems.append(f"dj: the set played back as {st['mode']} {st['loops']}")
    page.screenshot(path=str(SHOTS / "dj-set-390x844.png"))
    page.evaluate(HIDE_JS)
    page.wait_for_timeout(300)
    st = page.evaluate("window.__bubbels.dj.state()")
    if st["playing"] or st["players"] or st["audio"] != "suspended":
        problems.append(f"dj: in the background still playing ({st})")
    page.evaluate(SHOW_JS)
    # the scratch record and the toetjes (Mark, 1 Dec 2026): a real circular drag scratches, letting
    # go brings the record back to the beat; the pads and keys sound by real taps
    b2_tap(page, "#dj-deck .dj-pad[data-track='beat'][data-n='1']")
    page.locator("#dj-view").tap()
    page.wait_for_timeout(200)
    if page.evaluate("window.__bubbels.dj.view()") != "record" or not page.locator("#dj-record").is_visible():
        problems.append("dj: the record view did not open")
    r = page.locator("#dj-record").bounding_box()
    cx, cy, rad = r["x"] + r["width"] / 2, r["y"] + r["height"] / 2, r["width"] * 0.35
    page.mouse.move(cx, cy - rad)
    page.mouse.down()
    for k in range(1, 13):
        a = math.radians(k * 15 if k <= 8 else (16 - k) * 15)
        page.mouse.move(cx + rad * math.sin(a), cy - rad * math.cos(a))
        page.wait_for_timeout(20)
    d = page.evaluate("window.__bubbels.dj.disc()")
    if not d["held"] or d["scratches"] != 1 or abs(d["rot"]) < 30:
        problems.append(f"dj: a drag on the record did not scratch ({d})")
    page.screenshot(path=str(SHOTS / "dj-scratch-390x844.png"))
    page.mouse.up()
    page.wait_for_timeout(500)
    d = page.evaluate("window.__bubbels.dj.disc()")
    if d["held"] or round(d["rot"]) % 90:
        problems.append(f"dj: letting go did not bring the record back to the beat ({d})")
    for fx in ("rush", "fill", "laser", "tada", "ohyeah"):
        b2_tap(page, f"#dj-fx .dj-fxpad[data-fx='{fx}']")
    for k in range(5):
        b2_tap(page, f"#dj-keys .dj-key[data-key='{k}']")
    page.wait_for_timeout(100)
    # Mark's playtest: the keys play the pad tapped last ("de ingeladen 3 4 en 5"), and a crossfader
    d = page.evaluate("window.__bubbels.dj.disc()")
    if d["loaded"] != "ohyeah" or page.locator("#dj-keys .dj-key svg").count() != 5 or not page.locator("#dj-fx .dj-fxpad.loaded[data-fx='ohyeah']").count():
        problems.append(f"dj: the keys do not carry the last pad ({d['loaded']})")
    fb = page.locator("#dj-fader-box .dj-slider").bounding_box()
    page.mouse.move(fb["x"] + fb["width"] / 2, fb["y"] + fb["height"] / 2)
    page.mouse.down()
    page.mouse.move(fb["x"] - 40, fb["y"] + fb["height"] / 2, steps=6)
    page.mouse.up()
    if page.evaluate("window.__bubbels.dj.disc().fader") != 0:
        problems.append(f"dj: the crossfader by a real drag went to {page.evaluate('window.__bubbels.dj.disc().fader')}")
    page.screenshot(path=str(SHOTS / "dj-fader-390x844.png"))
    if page.evaluate("window.__bubbels.dj.disc().fxPlayed") != 10:  # 5 pads, 5 keys
        problems.append(f"dj: the pads and keys played {page.evaluate('window.__bubbels.dj.disc().fxPlayed')} of 10")
    if page.evaluate("async () => (await import('./js/music.js')).scratching()"):
        problems.append("dj: a scratch voice is still alive after letting go")
    page.locator("#dj-view").tap()
    page.wait_for_timeout(150)
    if page.evaluate("window.__bubbels.dj.view()") != "pads":
        problems.append("dj: back to the pads failed")
    page.evaluate("window.__bubbels.dj.off()")
    b2_end(page, "dj", errors, foreign, problems)
    ctx.close()
    for w, h, lang in B2_SIZES + ((568, 320, "nl"),):
        label = f"dj {w}x{h} {lang}"
        ctx = b2_context(browser, w, h, lang, owned=True)
        page, errors, foreign = b2_open(ctx, base)
        page.click("#tile-dj")
        page.wait_for_timeout(250)
        for tr, n in (("beat", 3), ("bass", 1), ("melody", 2)):
            page.evaluate(f"window.__bubbels.dj.tap('{tr}', {n})")
        page.wait_for_timeout(500)
        b2_targets(page, ".bar .btn, .dj-btn", label, problems)
        b2_targets(page, ".dj-pad", label, problems)
        b2_targets(page, ".dj-slider", label, problems, least=44)
        for t in page.evaluate(B2_TARGETS_JS, ".dj-vol"):
            if max(t["w"], t["h"]) < 90:
                problems.append(f"{label}: a volume slider only {max(t['w'], t['h']):.0f} px long")
        page.screenshot(path=str(SHOTS / f"dj-{w}x{h}-{lang}.png"))
        page.click("#dj-view")
        page.wait_for_timeout(200)
        b2_targets(page, ".dj-fxpad, .dj-key, .bar .btn, .dj-fader", label, problems)
        b2_targets(page, ".dj-record", label, problems, least=150)
        page.screenshot(path=str(SHOTS / f"dj-record-{w}x{h}-{lang}.png"))
        page.click("#dj-view")
        page.evaluate("window.__bubbels.dj.off()")
        b2_end(page, label, errors, foreign, problems)
        ctx.close()


def af_skip_how(page):
    page.wait_for_timeout(150)
    if where(page)[1]:
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)


def af_drag(page, bin_id):
    """A real drag of the thing onto a bin (the mouse, or a finger on a touch screen)."""
    a = page.locator("#af-thing").bounding_box()
    b = page.locator(f"#af-bins .af-bin[data-bin='{bin_id}']").bounding_box()
    x0, y0 = a["x"] + a["width"] / 2, a["y"] + a["height"] / 2
    x1, y1 = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    page.mouse.move(x0, y0)
    page.mouse.down()
    page.mouse.move(x1, y1, steps=8)
    page.mouse.up()
    page.wait_for_timeout(120)


def afval_flow(browser, base, problems):
    """Afval sorteren under the real CSP (390x844, the web build): the tile in Leren, 6-7 and 8-10 in
    the fold offering only OK on the web; round t1-1 (after the how-to card): a wrong bin first by a
    real tap (it bounces, the bin greys, the line names the bin, one mistake), a second wrong (the
    right bin glows), then the right one by a real drag (the line says why), the rest by real taps
    and drags; 2 stars saved; back + keep playing; the end of the free part offers only OK. Then in
    the full version t2-1 and t3-1 by real taps, and every kind at every size: bins 48 px or more,
    on screen, the thing on screen."""
    ctx = b2_context(browser, 390, 844, csp=True)
    page, errors, foreign = b2_open(ctx, base)
    if page.evaluate("document.querySelector('#tile-afval').closest('.tile-group').dataset.group") != "learning":
        problems.append("afval: the tile is not in Leren")
    page.locator("#tile-afval").scroll_into_view_if_needed()
    page.locator("#tile-afval").screenshot(path=str(SHOTS / "afval-tile.png"))
    page.locator("#tile-afval").tap()
    page.wait_for_timeout(200)
    page.screenshot(path=str(SHOTS / "afval-menu-390x844.png"), full_page=True)
    locked = page.eval_on_selector_all("#afval-menu .level-cell.locked", "els => els.map((e) => !!e.closest('details.full-fold'))")
    if len(locked) != 12 or not all(locked):
        problems.append(f"afval: the locked rounds {locked}")
    choose(page, "#afval-menu .level-cell[data-round='t2-1']", tap=True)
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"afval: a locked round offers {card_buttons(page)}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    page.locator("#afval-menu .level-cell[data-round='t1-1']").tap()
    page.wait_for_timeout(200)
    if page.inner_text("#ov-title").strip() != "Afval sorteren":
        problems.append("afval: no how-to card")
    page.screenshot(path=str(SHOTS / "afval-how-390x844.png"))
    af_skip_how(page)
    st = page.evaluate("window.__bubbels.afval.state()")
    wrong = [b for b in st["bins"] if b != st["bin"]]
    page.locator(f"#af-bins .af-bin[data-bin='{wrong[0]}']").tap()
    page.wait_for_timeout(200)
    st2 = page.evaluate("window.__bubbels.afval.state()")
    say = page.inner_text("#af-say")
    if st2["mistakes"] != 1 or st2["tried"] != [wrong[0]] or "Kijk nog eens" not in say and "ergens anders" not in say:
        problems.append(f"afval: a wrong bin gave {st2}, says {say!r}")
    if not page.locator(f"#af-bins .af-bin[data-bin='{wrong[0]}']").is_disabled():
        problems.append("afval: the tried bin is not greyed")
    fl = page.evaluate("window.__bubbels.afval.state().flower")
    if fl != {"grown": 0, "mood": "puzzled"} or page.get_attribute("#af-flower", "data-mood") != "puzzled":
        problems.append(f"afval: after a wrong bin Bloempje is {fl}")
    page.screenshot(path=str(SHOTS / "afval-wrong-390x844.png"))
    page.locator(f"#af-bins .af-bin[data-bin='{wrong[1]}']").tap()
    page.wait_for_timeout(200)
    st2 = page.evaluate("window.__bubbels.afval.state()")
    if st2["mistakes"] != 1 or not st2["help"] or not page.locator(f"#af-bins .af-bin.help[data-bin='{st['bin']}']").count():
        problems.append(f"afval: after two the right bin does not glow ({st2})")
    page.screenshot(path=str(SHOTS / "afval-help-390x844.png"))
    af_drag(page, st["bin"])
    page.wait_for_timeout(250)
    a = page.locator("#af-thing").bounding_box()
    b = page.locator(f"#af-bins .af-bin[data-bin='{st['bin']}']").bounding_box()
    if abs((a["y"] + a["height"] / 2) - (b["y"] + b["height"] / 2)) > b["height"] * 1.5:
        problems.append(f"afval: the thing does not go into the bin it was dropped on ({a} vs {b})")
    say = page.evaluate("async (k) => (await import('./js/i18n.js')).t(k)", f"afval.why.{st['item']}")
    if page.inner_text("#af-say").strip() != say:
        problems.append(f"afval: the right bin by a drag says {page.inner_text('#af-say')!r}, want {say!r}")
    fl = page.evaluate("window.__bubbels.afval.state().flower")
    if fl != {"grown": 1, "mood": "happy"} or "hop" not in (page.get_attribute("#af-flower", "class") or ""):
        problems.append(f"afval: after a right bin Bloempje is {fl}, class {page.get_attribute('#af-flower', 'class')}")
    page.screenshot(path=str(SHOTS / "afval-right-390x844.png"))
    # a drop next to the bins changes nothing
    ke_wait(page, "!window.__bubbels.afval.state().waiting", timeout=6000)  # wait_for_function needs eval, which the real CSP blocks
    st = page.evaluate("window.__bubbels.afval.state()")
    a = page.locator("#af-thing").bounding_box()
    page.mouse.move(a["x"] + a["width"] / 2, a["y"] + a["height"] / 2)
    page.mouse.down()
    page.mouse.move(a["x"] + 5, a["y"] - 60, steps=5)
    page.mouse.up()
    page.wait_for_timeout(150)
    if page.evaluate("window.__bubbels.afval.state()")["i"] != st["i"] or page.evaluate("window.__bubbels.afval.state().mistakes") != 1:
        problems.append("afval: a drop beside the bins counted")
    # back + keep playing
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    if where(page) != ["afval-menu", False]:
        problems.append(f"afval: back went to {where(page)}")
    page.locator("#afval-continue").tap()
    page.wait_for_timeout(150)
    if page.evaluate("window.__bubbels.afval.state()")["i"] != st["i"]:
        problems.append("afval: keep playing lost the round")
    k = 0
    while not page.evaluate("window.__bubbels.afval.state().done") and k < 12:
        st = page.evaluate("window.__bubbels.afval.state()")
        if k % 2:
            af_drag(page, st["bin"])
        else:
            page.locator(f"#af-bins .af-bin[data-bin='{st['bin']}']").tap()
        page.wait_for_timeout(100)
        page.evaluate("window.__bubbels.afval.next()")
        k += 1
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    fl = page.evaluate("window.__bubbels.afval.state().flower")
    if fl != {"grown": 6, "mood": "party"} or not page.locator("#ov-art .af-ov-flower svg").count():
        problems.append(f"afval: at the end Bloempje is {fl}, on the card: {page.locator('#ov-art .af-ov-flower').count()}")
    if page.evaluate("window.__bubbels.afval.stars()") != {"t1-1": 2}:
        problems.append(f"afval: saved {page.evaluate('window.__bubbels.afval.stars()')}")
    page.screenshot(path=str(SHOTS / "afval-win-390x844.png"))
    # the end of the free part
    page.evaluate("window.__bubbels.afval.start('t1-6')")
    af_skip_how(page)
    for _ in range(6):
        st = page.evaluate("window.__bubbels.afval.state()")
        page.evaluate(f"window.__bubbels.afval.choose('{st['bin']}')")
        page.evaluate("window.__bubbels.afval.next()")
    page.wait_for_timeout(200)
    if card_buttons(page)[:1] != ["Meer rondes"]:
        problems.append(f"afval: the end of the free part offers {card_buttons(page)}")
    page.click("#ov-buttons button >> nth=0")
    page.wait_for_timeout(200)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"afval: 'more rounds' offers {card_buttons(page)}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    if where(page) != ["afval-menu", False]:
        problems.append(f"afval: after the offer {where(page)}")
    b2_end(page, "afval", errors, foreign, problems)
    ctx.close()
    for w, h, lang in ((360, 780, "nl"),) + B2_SIZES:
        label = f"afval {w}x{h} {lang}"
        ctx = b2_context(browser, w, h, lang, owned=True)
        page, errors, foreign = b2_open(ctx, base)
        page.click("#tile-afval")
        page.wait_for_timeout(150)
        for rid in ("t1-2", "t2-1", "t3-1"):
            page.evaluate(f"window.__bubbels.afval.start('{rid}')")
            af_skip_how(page)
            st = page.evaluate("window.__bubbels.afval.state()")
            wrong = next(b for b in st["bins"] if b != st["bin"])
            page.locator(f"#af-bins .af-bin[data-bin='{wrong}']").click()
            page.wait_for_timeout(120)
            b2_targets(page, ".bar .btn", label, problems, least=48)
            b2_targets(page, ".af-bin", label, problems, least=72)
            b2_targets(page, ".af-thing", label, problems, least=96)
            # big bins (Mark's playtest: "mogen de prullenbakken iets groter"), never over the thing,
            # its line or Bloempje, and Bloempje over nothing
            least_art = 56 if h < 420 else 60 if h < 620 else 70 if h < 700 else 76
            boxes = page.evaluate("""() => { const r = (el) => { const b = el.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
              return { bins: [...document.querySelectorAll('#af-bins .af-bin')].map(r), arts: [...document.querySelectorAll('#af-bins .af-bin-art')].map((el) => el.getBoundingClientRect().height),
                top: ['#af-thing', '#af-say', '#af-flower', '#af-dots'].map((s) => r(document.querySelector(s))) }; }""")
            if min(boxes["arts"]) < least_art - 0.5:
                problems.append(f"{label} {rid}: a bin's picture is only {min(boxes['arts']):.0f} px tall")
            hit = lambda a, b: a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1
            for t in boxes["top"]:
                if any(hit(t, b) for b in boxes["bins"]):
                    problems.append(f"{label} {rid}: the bins overlap the thing, its line or Bloempje ({t})")
                    break
            for a in range(1, 3):
                if hit(boxes["top"][a], boxes["top"][0]):
                    problems.append(f"{label} {rid}: Bloempje or the line covers the thing")
            say = page.locator("#af-say").bounding_box()
            if say["y"] < 0 or say["y"] + say["height"] > h:
                problems.append(f"{label}: the line is off screen")
            page.screenshot(path=str(SHOTS / f"afval-{rid}-{w}x{h}-{lang}.png"))
            af_drag(page, st["bin"])
            if not page.evaluate("window.__bubbels.afval.state().waiting"):
                problems.append(f"{label} {rid}: a real drag to the right bin did not go in")
        b2_end(page, label, errors, foreign, problems)
        ctx.close()


SK_SOLVE_JS = """async () => { const R = await import('./games/schenken/rules.js'); const s = window.__bubbels.schenken.state();
  const r = R.solve(s.glasses, s.cap, Infinity); return r.moves; }"""
# the animals at the table: [kind, mood, cup, drinks] per seat, from the page (lasting data-* attributes)
SK_SEATS_JS = """() => [...document.querySelectorAll('#sk-table .sk-seat')].map((e) => [Number(e.dataset.colour), e.dataset.mood, e.dataset.cup, Number(e.dataset.drinks)])"""
SK_STATE = "window.__bubbels.schenken.state()"


def sk_glass_tap(page, i):
    loc = page.locator(f"#sk-glasses .sk-glass[data-i='{i}']")
    if page.evaluate("navigator.maxTouchPoints > 0"):
        loc.tap()
    else:
        loc.click()


def sk_full_kind(g, cap):
    """The kind of a glass full of one kind, else None."""
    return g[0] if len(g) == cap and len(set(g)) == 1 else None


def sk_bad_pour(st):
    """Two glasses where a pour cannot happen because another kind is on top (or None)."""
    gs, cap = st["glasses"], st["cap"]
    return next(((a, b) for a in range(len(gs)) for b in range(len(gs)) if a != b and gs[a] and sk_full_kind(gs[a], cap) is None
                 and gs[b] and len(gs[b]) < cap and gs[a][-1] != gs[b][-1]), None)


def sk_wait_party(page, timeout=4000):
    """Wait until every animal cheers (polled: wait_for_function would need eval, which the CSP blocks)."""
    for _ in range(timeout // 100):
        if all(x[1] == "party" for x in page.evaluate(SK_SEATS_JS)):
            return
        page.wait_for_timeout(100)
    raise TimeoutError("no party")


def sk_hook_solve(page):
    """Solve the level in hand through the test hook's taps (the same tap rule as a finger)."""
    for a, b in page.evaluate(SK_SOLVE_JS):
        page.evaluate(f"window.__bubbels.schenken.tap({a})")
        page.evaluate(f"window.__bubbels.schenken.tap({b})")


def schenken_lost(browser, base, problems):
    """Always finishable (Mark, 3 Dec 2026: "limonade op latere leeftijden is ook niet uit te spelen"):
    in the full version at 390x844, level 8-10 #8, three pours by real taps leave nothing to pour; the
    line says how many times to tap the orange button and the undo button glows; tapped that often, it
    can be finished again (the solver from there) and the glow is gone."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script(OWNED_APP)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-schenken")
    page.wait_for_timeout(200)
    page.evaluate("window.__bubbels.schenken.start('t3-8')")
    page.wait_for_timeout(200)
    if where(page)[1]:
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    for a, b in [(3, 8), (6, 9), (1, 3)]:
        sk_glass_tap(page, a)
        sk_glass_tap(page, b)
        page.wait_for_timeout(80)
    st = page.evaluate(SK_STATE)
    line = page.inner_text("#sk-status").strip()
    glow = page.evaluate("document.querySelector('#sk-undo').classList.contains('sk-help')")
    if st["pours"] != 3 or not st["back"] or not glow or "oranje knop" not in line:
        problems.append(f"schenken lost: pours {st['pours']}, back {st['back']}, glow {glow}, line {line!r}")
    page.screenshot(path=str(SHOTS / "schenken-lost-t3-390x844.png"))
    for _ in range(st["back"] or 0):
        page.locator("#sk-undo").tap()
        page.wait_for_timeout(80)
    st = page.evaluate(SK_STATE)
    if st["back"] or page.evaluate("document.querySelector('#sk-undo').classList.contains('sk-help')") or not page.evaluate(SK_SOLVE_JS):
        problems.append(f"schenken lost: after the undos back {st['back']}, still no way through")
    if errors:
        problems.append(f"schenken lost: page errors {errors[:3]}")
    ctx.close()


def schenken_flow(browser, base, problems):
    """Limonade under the real CSP (390x844, the web build): the tile in Puzzels, 6-7 and 8-10 in the
    fold offering only OK on the web; level t1-1 (after the how-to card): a pour and undo by real taps,
    the animals at the table (one per kind of the level, waiting, aria-hidden), then solved by real taps
    along the solver's way with a pour that cannot happen on the way (the line says why, nothing
    changes, every animal looks curious); each finished glass flies to the animal that loves it, which
    drinks it and says mmm; the finished glasses keep their straw, every animal cheers, the win card has
    the party; stars saved; back + keep playing. The same with reduced motion (no flying glass, no move,
    the faces still change). Then every tier in the full version at every size: every glass 44 px wide
    or more and on screen, the HUD on screen, the table on screen over nothing, a pour by real taps, and
    the win card with its party and its buttons on screen."""
    ctx = b2_context(browser, 390, 844, csp=True)
    page, errors, foreign = b2_open(ctx, base)
    if page.evaluate("document.querySelector('#tile-schenken').closest('.tile-group').dataset.group") != "puzzles":
        problems.append("schenken: the tile is not in Puzzels")
    page.locator("#tile-schenken").scroll_into_view_if_needed()
    page.locator("#tile-schenken").screenshot(path=str(SHOTS / "schenken-tile.png"))
    page.locator("#tile-schenken").tap()
    page.wait_for_timeout(200)
    page.screenshot(path=str(SHOTS / "schenken-menu-390x844.png"), full_page=True)
    choose(page, "#schenken-menu .level-cell[data-level='t3-1']", tap=True)
    page.wait_for_timeout(150)
    if card_buttons(page) != ["Oké"]:
        problems.append(f"schenken: a locked level offers {card_buttons(page)}")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    page.locator("#schenken-menu .level-cell[data-level='t1-1']").tap()
    page.wait_for_timeout(200)
    if page.inner_text("#ov-title").strip() != "Limonade schenken":
        problems.append("schenken: no how-to card")
    page.click("#ov-buttons button")
    page.wait_for_timeout(150)
    st = page.evaluate(SK_STATE)
    cap = st["cap"]
    # the animals: one for every kind of the level, each waiting, decoration only
    seats = page.evaluate(SK_SEATS_JS)
    if sorted(x[0] for x in seats) != sorted(st["palette"]) or any(x[1] != "wait" or x[2] != "none" for x in seats):
        problems.append(f"schenken: the table {seats} for the kinds {st['palette']}")
    if page.get_attribute("#sk-table", "aria-hidden") != "true":
        problems.append("schenken: the table is not aria-hidden")
    moves = page.evaluate(SK_SOLVE_JS)
    a, b = moves[0]
    sk_glass_tap(page, a)
    if page.evaluate(f"{SK_STATE}.sel") != a:
        problems.append("schenken: a tap did not pick the glass up")
    page.screenshot(path=str(SHOTS / "schenken-picked-390x844.png"))
    sk_glass_tap(page, b)
    page.wait_for_timeout(100)
    s2 = page.evaluate(SK_STATE)
    if s2["pours"] != 1 or s2["glasses"] == st["glasses"]:
        problems.append(f"schenken: a pour by real taps {s2}")
    page.locator("#sk-undo").tap()
    page.wait_for_timeout(100)
    if page.evaluate(f"{SK_STATE}.glasses") != st["glasses"]:
        problems.append("schenken: undo did not take the pour back")
    # solved by real taps along the solver's way; a pour that cannot happen on the way
    curious_seen = drink_seen = False
    for a, b in page.evaluate(SK_SOLVE_JS):
        cur = page.evaluate(SK_STATE)
        bad = None if curious_seen else sk_bad_pour(cur)
        if bad:
            curious_seen = True
            sk_glass_tap(page, bad[0])
            sk_glass_tap(page, bad[1])
            page.wait_for_timeout(100)
            s2 = page.evaluate(SK_STATE)
            if s2["glasses"] != cur["glasses"] or s2["pours"] != cur["pours"] or page.inner_text("#sk-status").strip() != "Daar zit een andere limonade bovenop.":
                problems.append(f"schenken: a pour onto another colour {s2['glasses']}, says {page.inner_text('#sk-status')!r}")
            if not page.locator(f"#sk-glasses .sk-glass.nope[data-i='{bad[1]}']").count():
                problems.append("schenken: the glass that cannot take it does not shake")
            moods = [x[1] for x in page.evaluate(SK_SEATS_JS)]
            if "curious" not in moods or any(m not in ("curious", "drink", "yum") for m in moods):
                problems.append(f"schenken: after a pour that cannot happen the animals are {moods}")
            page.screenshot(path=str(SHOTS / "schenken-curious-390x844.png"))
            if page.evaluate(f"{SK_STATE}.sel") is not None:
                sk_glass_tap(page, page.evaluate(f"{SK_STATE}.sel"))  # put the glass down again
            page.wait_for_timeout(1000)  # the curious look is over
            if any(x[1] == "curious" for x in page.evaluate(SK_SEATS_JS)):
                problems.append("schenken: the animals stay curious")
        before = page.evaluate(SK_SEATS_JS)
        sk_glass_tap(page, a)
        sk_glass_tap(page, b)
        page.wait_for_timeout(60)
        after = page.evaluate(SK_STATE)
        kind = sk_full_kind(after["glasses"][b], cap)
        if kind is None or sk_full_kind(cur["glasses"][b], cap) is not None:
            continue
        # this pour finished a glass: the animal that loves that kind drinks it
        seat = next((x for x in page.evaluate(SK_SEATS_JS) if x[0] == kind), None)
        was = next((x for x in before if x[0] == kind), None)
        if not seat or seat[3] != was[3] + 1:
            problems.append(f"schenken: a full glass of {kind}, the table says {seat}")
        if not drink_seen and not after["done"]:
            drink_seen = True
            if not page.locator(".sk-fly").count():
                problems.append("schenken: the finished glass does not fly to the table")
            page.wait_for_timeout(560)
            seat = next(x for x in page.evaluate(SK_SEATS_JS) if x[0] == kind)
            if seat[1:3] != ["drink", "drink"]:
                problems.append(f"schenken: the animal does not drink ({seat})")
            page.screenshot(path=str(SHOTS / "schenken-drink-390x844.png"))
            page.wait_for_timeout(950)
            seat = next(x for x in page.evaluate(SK_SEATS_JS) if x[0] == kind)
            if seat[1:3] != ["yum", "empty"]:
                problems.append(f"schenken: after the drink no mmm ({seat})")
            page.screenshot(path=str(SHOTS / "schenken-yum-390x844.png"))
            if page.locator(".sk-fly").count():
                problems.append("schenken: the flying glass stays")
            if page.evaluate(f"{SK_STATE}.glasses") != after["glasses"]:
                problems.append("schenken: the drink changed the glasses")
    if not curious_seen:
        problems.append("schenken: no pour that cannot happen on the way")
    if not drink_seen:
        problems.append("schenken: no drink seen")
    s2 = page.evaluate(SK_STATE)
    if not s2["done"]:
        problems.append(f"schenken: not solved by the solver's way ({s2})")
    if page.locator("#sk-glasses .sk-glass.done").count() != len(st["palette"]):
        problems.append("schenken: the finished glasses get no straw")
    if any(x[3] < 1 for x in page.evaluate(SK_SEATS_JS)):
        problems.append(f"schenken: not every animal had a drink {page.evaluate(SK_SEATS_JS)}")
    page.screenshot(path=str(SHOTS / "schenken-done-390x844.png"))
    try:
        sk_wait_party(page)
    except Exception:
        problems.append(f"schenken: no party at the end {page.evaluate(SK_SEATS_JS)}")
    page.screenshot(path=str(SHOTS / "schenken-party-390x844.png"))
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
    if page.locator("#ov-art .sk-ov-table .sk-seat").count() != len(st["palette"]):
        problems.append("schenken: the win card has no party")
    page.screenshot(path=str(SHOTS / "schenken-win-390x844.png"))
    stars = page.evaluate("window.__bubbels.schenken.stars()")
    if not stars.get("t1-1"):
        problems.append(f"schenken: saved {stars}")
    page.click("#ov-buttons button >> nth=0")  # the next level
    page.wait_for_timeout(200)
    s3 = page.evaluate(SK_STATE)
    if s3["palette"] == st["palette"]:
        problems.append("schenken: the next level has the same kinds of lemonade")
    if any(x[1] != "wait" or x[3] for x in page.evaluate(SK_SEATS_JS)):
        problems.append(f"schenken: the next level's table {page.evaluate(SK_SEATS_JS)}")
    sk_glass_tap(page, page.evaluate(SK_SOLVE_JS)[0][0])
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(150)
    if where(page) != ["schenken-menu", False]:
        problems.append(f"schenken: back went to {where(page)}")
    page.locator("#schenken-continue").tap()
    page.wait_for_timeout(150)
    if page.evaluate(f"{SK_STATE}.id") != "t1-2":
        problems.append("schenken: keep playing lost the level")
    b2_end(page, "schenken", errors, foreign, problems)
    ctx.close()
    # reduced motion: no flying glass and no moves, but the faces still change
    ctx = b2_context(browser, 390, 844)
    page, errors, foreign = b2_open(ctx, base)
    page.emulate_media(reduced_motion="reduce")
    page.click("#tile-schenken")
    page.wait_for_timeout(150)
    page.evaluate("window.__bubbels.schenken.start('t1-3')")
    page.wait_for_timeout(150)
    if where(page)[1]:
        page.click("#ov-buttons button")
        page.wait_for_timeout(120)
    seen = []
    cap = page.evaluate(SK_STATE)["cap"]
    for a, b in page.evaluate(SK_SOLVE_JS):
        cur = page.evaluate(SK_STATE)
        sk_glass_tap(page, a)
        sk_glass_tap(page, b)
        kind = sk_full_kind(page.evaluate(SK_STATE)["glasses"][b], cap)
        if kind is not None and sk_full_kind(cur["glasses"][b], cap) is None and not seen:
            if page.locator(".sk-fly").count():
                problems.append("schenken reduced motion: a glass flies")
            for wait, mood in ((560, "drink"), (950, "yum")):
                page.wait_for_timeout(wait)
                seen.append(next(x[1] for x in page.evaluate(SK_SEATS_JS) if x[0] == kind))
                running = page.evaluate("document.querySelector('#screen-schenken').getAnimations({ subtree: true }).filter((a) => a.playState === 'running').length")
                if running:
                    problems.append(f"schenken reduced motion: {running} animations while the animal is {mood}")
            page.screenshot(path=str(SHOTS / "schenken-reduced-yum-390x844.png"))
    if seen != ["drink", "yum"]:
        problems.append(f"schenken reduced motion: the face went {seen}")
    try:
        sk_wait_party(page)
    except Exception:
        problems.append("schenken reduced motion: no party (a still pose)")
    b2_end(page, "schenken reduced motion", errors, foreign, problems)
    ctx.close()
    hit = lambda p, q: p["x"] < q["x"] + q["width"] - 1 and q["x"] < p["x"] + p["width"] - 1 and p["y"] < q["y"] + q["height"] - 1 and q["y"] < p["y"] + p["height"] - 1
    for w, h, lang in B2_SIZES:
        label = f"schenken {w}x{h} {lang}"
        ctx = b2_context(browser, w, h, lang, owned=True)
        page, errors, foreign = b2_open(ctx, base)
        page.click("#tile-schenken")
        page.wait_for_timeout(150)
        for lid in ("t1-1", "t1-12", "t2-12", "t3-12"):
            page.evaluate(f"window.__bubbels.schenken.start('{lid}')")
            page.wait_for_timeout(200)
            if where(page)[1]:
                page.click("#ov-buttons button")
                page.wait_for_timeout(150)
            a, b = page.evaluate(SK_SOLVE_JS)[0]
            # the table (before a glass is lifted): every animal on screen, 28 px or more, over no glass, the line or the HUD
            boxes = [page.locator(f"#sk-table .sk-seat >> nth={k}").bounding_box() for k in range(page.locator("#sk-table .sk-seat").count())]
            if len(boxes) != len(page.evaluate(f"{SK_STATE}.palette")):
                problems.append(f"{label} {lid}: {len(boxes)} animals")
            others = [page.locator(sel).bounding_box() for sel in ("#sk-status", "#sk-count", "#screen-schenken .bar")]
            others += [page.locator(f"#sk-glasses .sk-glass >> nth={k}").bounding_box() for k in range(page.locator("#sk-glasses .sk-glass").count())]
            for bx in boxes:
                if bx["width"] < 27.5 or bx["x"] < 0 or bx["y"] < 0 or bx["x"] + bx["width"] > w + 0.5 or bx["y"] + bx["height"] > h + 0.5:
                    problems.append(f"{label} {lid}: an animal at {bx}")
                    break
                if any(hit(bx, o) for o in others):
                    problems.append(f"{label} {lid}: an animal over the glasses, the line or the HUD ({bx})")
                    break
            sk_glass_tap(page, a)
            page.wait_for_timeout(120)
            b2_targets(page, ".sk-glass", label, problems, least=44)
            b2_targets(page, ".bar .btn", label, problems)
            page.screenshot(path=str(SHOTS / f"schenken-{lid}-{w}x{h}-{lang}.png"))
            sk_glass_tap(page, b)
            if page.evaluate(f"{SK_STATE}.pours") != 1:
                problems.append(f"{label} {lid}: a pour by real taps did not happen")
            if lid in ("t1-12", "t3-12"):
                # the end: the party at this size, and the win card with its buttons on screen
                page.evaluate("window.__bubbels.schenken.undo()")
                sk_hook_solve(page)
                try:
                    sk_wait_party(page)
                except Exception:
                    problems.append(f"{label} {lid}: no party {page.evaluate(SK_SEATS_JS)}")
                page.screenshot(path=str(SHOTS / f"schenken-{lid}-party-{w}x{h}-{lang}.png"))
                page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=4000)
                b2_targets(page, "#ov-buttons button", f"{label} {lid} win card", problems)
                page.screenshot(path=str(SHOTS / f"schenken-{lid}-win-{w}x{h}-{lang}.png"))
                page.click("#ov-buttons button >> nth=-1")  # the levels
                page.wait_for_timeout(150)
        b2_end(page, label, errors, foreign, problems)
        ctx.close()


def beweeg_flow(browser, base, problems):
    """Beweegdisco (Move Disco) under the real CSP by real taps (390x844, the web build): the tile in
    Actie, the long session and a locked song offering only OK on the web; Start (after the how-to
    card) plays the warm-up with the music running and the dots counting on the beat; "Klaar" goes to
    the next move; pause stops the music and play goes on; back + keep moving; the app to the
    background pauses it with the audio context asleep; "Klaar" to the end gives the happy end card
    with no score; the calm mode has no jumping. Then 390x844, 320x568, 768x1024 in English and
    844x390: every button 48 px or more and on screen, Blokje inside the room, the move card on screen."""
    ctx = b2_context(browser, 390, 844, csp=True)
    page, errors, foreign = b2_open(ctx, base)
    if page.evaluate("document.querySelector('#tile-beweeg').closest('.tile-group').dataset.group") != "action":
        problems.append("beweeg: the tile is not in Actie")
    page.locator("#tile-beweeg").scroll_into_view_if_needed()
    page.locator("#tile-beweeg").screenshot(path=str(SHOTS / "beweeg-tile.png"))
    page.locator("#tile-beweeg").tap()
    page.wait_for_timeout(200)
    page.screenshot(path=str(SHOTS / "beweeg-menu-390x844.png"), full_page=True)
    for sel in ("#beweeg-menu .bw-length[data-length='long']", "#beweeg-menu .bw-song[data-song='robotje']"):
        choose(page, sel, tap=True)
        page.wait_for_timeout(150)
        if card_buttons(page) != ["Oké"]:
            problems.append(f"beweeg: {sel} offers {card_buttons(page)}")
        page.click("#ov-buttons button")
        page.wait_for_timeout(150)
    page.locator("#beweeg-go").tap()
    page.wait_for_timeout(200)
    if page.inner_text("#ov-title").strip() != "Beweegdisco":
        problems.append("beweeg: no how-to card")
    page.click("#ov-buttons button")
    page.wait_for_timeout(2000)
    st = page.evaluate("window.__bubbels.beweeg.state()")
    if not st or st["move"] != "march" or not st["playing"] or st["count"] < 2 or st["parts"][0] != "warm" or st["parts"][-1] != "cool":
        problems.append(f"beweeg: the session does not start with the music ({st})")
        b2_end(page, "beweeg", errors, foreign, problems)
        ctx.close()
        return
    if page.locator("#bw-dots i.on").count() != st["count"]:
        problems.append("beweeg: the dots do not count along")
    if page.inner_text("#bw-word").strip() != "Marcheren":
        problems.append(f"beweeg: the word says {page.inner_text('#bw-word')!r}")
    page.screenshot(path=str(SHOTS / "beweeg-march-390x844.png"))
    # the small skip button (never needed: the moves go on by themselves)
    nb = page.locator("#bw-next").bounding_box()
    pb = page.locator("#bw-play").bounding_box()
    if nb["width"] >= pb["width"] or nb["width"] < 47.5:
        problems.append(f"beweeg: the skip button is {nb['width']:.0f} px beside a {pb['width']:.0f} px pause button")
    page.locator("#bw-next").tap()
    page.wait_for_timeout(1200)
    st = page.evaluate("window.__bubbels.beweeg.state()")
    if st["index"] != 1 or st["move"] != "arms":
        problems.append(f"beweeg: skip went to {st['index']} {st['move']}")
    page.locator("#bw-play").tap()
    page.wait_for_timeout(200)
    st = page.evaluate("window.__bubbels.beweeg.state()")
    if not st["paused"] or st["players"]:
        problems.append(f"beweeg: pause left the music on ({st})")
    page.locator("#bw-play").tap()
    page.wait_for_timeout(900)
    st = page.evaluate("window.__bubbels.beweeg.state()")
    if st["paused"] or not st["playing"] or st["index"] != 1:
        problems.append(f"beweeg: play did not go on at the same move ({st})")
    page.evaluate("window.__bubbels.back()")
    page.wait_for_timeout(200)
    if where(page) != ["beweeg-menu", False] or not page.evaluate("window.__bubbels.beweeg.state().paused"):
        problems.append(f"beweeg: back went to {where(page)}")
    page.locator("#beweeg-continue").tap()
    page.wait_for_timeout(150)
    page.locator("#bw-play").tap()
    page.wait_for_timeout(600)
    page.evaluate(HIDE_JS)
    page.wait_for_timeout(300)
    st = page.evaluate("window.__bubbels.beweeg.state()")
    if not st["paused"] or st["players"] or st["audio"] != "suspended":
        problems.append(f"beweeg: in the background still moving ({st})")
    page.evaluate(SHOW_JS)
    page.evaluate("window.__bubbels.beweeg.pause()")
    # paused in the bar that shows the next move: play goes on with that move
    page.evaluate("window.__bubbels.beweeg.begin({ length: 'short', mode: 'active', song: 'blokjes', seed: 4, bpm: 240 })")
    for _ in range(80):
        st = page.evaluate("window.__bubbels.beweeg.state()")
        if st["phase"] == "next":
            break
        page.wait_for_timeout(50)
    page.locator("#bw-play").tap()
    page.wait_for_timeout(100)
    page.locator("#bw-play").tap()
    page.wait_for_timeout(600)
    st = page.evaluate("window.__bubbels.beweeg.state()")
    if st["index"] != 1:
        problems.append(f"beweeg: play after a pause in the preview went to move {st['index']}, want 1")
    page.evaluate("window.__bubbels.beweeg.pause()")
    # Mark: "moet vanzelf gaan, niet tussendoor naar next klikken": a whole session from Start to the
    # end card with no tap at all, played fast (the test hook's tempo) so it fits the smoke test
    page.evaluate("window.__bubbels.beweeg.begin({ length: 'short', mode: 'active', song: 'blokjes', seed: 4, bpm: 720 })")
    shot_next = False
    for _ in range(300):
        if where(page)[1]:
            break
        st = page.evaluate("window.__bubbels.beweeg.state()")
        if st and st["phase"] == "next" and not shot_next:
            page.screenshot(path=str(SHOTS / "beweeg-next-390x844.png"))
            shot_next = True
        page.wait_for_timeout(150)
    st = page.evaluate("window.__bubbels.beweeg.state()")
    want = [f"{i}:{ph}" for i in range(len(st["moves"])) for ph in (("move", "next") if i < len(st["moves"]) - 1 else ("move",))]
    if not st["done"] or [k for k in want if k not in st["seen"]]:
        problems.append(f"beweeg: without a tap the session did not run to its end (done {st['done']}, missing {[k for k in want if k not in st['seen']][:4]})")
    if not shot_next:
        problems.append("beweeg: no preview of the next move was seen")
    if page.inner_text("#ov-title").strip() != "Goed bewogen!" or card_buttons(page) != ["Nog een keer", "Menu"]:
        problems.append(f"beweeg: the end card {page.inner_text('#ov-title')!r} {card_buttons(page)}")
    if page.locator("#ov-art .star").count():
        problems.append("beweeg: the end card shows stars (no scores)")
    st = page.evaluate("window.__bubbels.beweeg.state()")
    if not st["done"] or st["players"]:
        problems.append(f"beweeg: after the end {st}")
    page.screenshot(path=str(SHOTS / "beweeg-done-390x844.png"))
    page.click("#ov-buttons button >> nth=1")
    page.wait_for_timeout(150)
    page.locator("#beweeg-menu .bw-mode[data-mode='calm']").tap()
    page.wait_for_timeout(100)
    page.locator("#beweeg-go").tap()
    page.wait_for_timeout(600)
    st = page.evaluate("window.__bubbels.beweeg.state()")
    if st["mode"] != "calm" or any(m in ("jump", "star", "hop") for m in st["moves"]) or st["bpm"] >= 100:
        problems.append(f"beweeg: the calm mode {st['mode']} {st['moves']} at {st['bpm']}")
    page.evaluate("window.__bubbels.beweeg.pause()")
    b2_end(page, "beweeg", errors, foreign, problems)
    ctx.close()
    for w, h, lang in B2_SIZES:
        label = f"beweeg {w}x{h} {lang}"
        ctx = b2_context(browser, w, h, lang, owned=True)
        page, errors, foreign = b2_open(ctx, base)
        page.click("#tile-beweeg")
        page.wait_for_timeout(200)
        b2_targets(page, ".levels-scroll button, .bar .btn", label, problems, onscreen=False)  # a menu scrolls
        page.evaluate("window.__bubbels.beweeg.begin({ length: 'long', mode: 'active', song: 'robotje', seed: 5 })")
        page.wait_for_timeout(200)
        if where(page)[1]:
            page.click("#ov-buttons button")
        page.wait_for_timeout(1500)
        b2_targets(page, ".bar .btn, .bw-play, .bw-next", label, problems)
        room = page.locator("#bw-room").bounding_box()
        d = page.locator("#bw-dancer").bounding_box()
        card = page.locator("#bw-card").bounding_box()
        if d["x"] < room["x"] - 1 or d["x"] + d["width"] > room["x"] + room["width"] + 1 or d["y"] < room["y"] - 1 or d["y"] + d["height"] > room["y"] + room["height"] + 1:
            problems.append(f"{label}: Blokje stands outside the room ({d} in {room})")
        if card["y"] < 0 or card["y"] + card["height"] > h + 0.5 or card["x"] + card["width"] > w + 0.5:
            problems.append(f"{label}: the move card is off screen ({card})")
        page.screenshot(path=str(SHOTS / f"beweeg-{w}x{h}-{lang}.png"))
        page.evaluate("window.__bubbels.beweeg.pause()")
        b2_end(page, label, errors, foreign, problems)
        ctx.close()


ABOUT = {"nl": {"title": "Over Bazibo", "btn": "Lees het verhaal", "privacy": "nl/privacy/index.html", "h1": "Privacyverklaring"},
         "en": {"title": "About Bazibo", "btn": "Read the story", "privacy": "en/privacy/index.html", "h1": "privacy"}}


def about_flow(browser, base, problems):
    """Over Bazibo (Mark, 2 Dec 2026: "bij settings pas een over ons"): Settings > Over Bazibo by
    real taps on a 390x844 phone under the real CSP, in Dutch and English, and at 320x568; every
    paragraph shown, the mail as plain text, the privacy link, no sideways scroll, back to the
    settings by the back arrow and (in a stand-in app) by the Android back button."""
    sizes = (("390x844", 390, 844, "nl", False), ("390x844-en", 390, 844, "en", False),
             ("320x568-en", 320, 568, "en", False), ("app-390x844", 390, 844, "nl", True))
    for label, w, h, lang, app in sizes:
        name = f"about {label}"
        ctx = browser.new_context(locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": w, "height": h},
                                  device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(CSP_WATCH)
        if app:
            ctx.add_init_script(APP_ONLY)
        page = ctx.new_page()
        errors, outside = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: outside.append(r.url) if not r.url.startswith(base) and not r.url.startswith("data:") else None)
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.tap("#btn-settings")
        page.wait_for_selector("#screen-settings.active")
        btn = page.locator("#btn-about")
        btn.scroll_into_view_if_needed()
        box = btn.bounding_box()
        if btn.inner_text().strip() != ABOUT[lang]["btn"] or box["height"] < 48 or box["x"] < 0 or box["x"] + box["width"] > w:
            problems.append(f"{name}: the settings button is {btn.inner_text()!r} {box}")
        page.screenshot(path=str(SHOTS / f"about-{label}-settings.png"))
        btn.tap()
        page.wait_for_selector("#screen-about.active")
        page.wait_for_timeout(150)
        title = page.inner_text("#screen-about h2").strip()
        if title != ABOUT[lang]["title"]:
            problems.append(f"{name}: title {title!r}")
        st = page.evaluate("""() => {
          const s = document.querySelector('#screen-about');
          const sc = s.querySelector('.about-scroll');
          const ps = [...s.querySelectorAll('.about-text p')];
          const back = s.querySelector('[data-go=settings]').getBoundingClientRect();
          const link = s.querySelector('#about-privacy');
          const lr = link.getBoundingClientRect();
          return { texts: ps.map((p) => p.textContent.trim()), small: ps.filter((p) => parseFloat(getComputedStyle(p).fontSize) < 16).length,
                   wide: Math.max(sc.scrollWidth - sc.clientWidth, document.scrollingElement.scrollWidth - innerWidth),
                   out: ps.filter((p) => { const r = p.getBoundingClientRect(); return r.left < -0.5 || r.right > innerWidth + 0.5; }).length,
                   back: [back.width, back.height], href: link.getAttribute('href'), linkH: lr.height,
                   mailto: s.querySelectorAll('a[href^="mailto:"]').length, aria: s.getAttribute('aria-label') }; }""")
        empty = [i for i, t in enumerate(st["texts"]) if not t]
        if len(st["texts"]) < 10 or empty:
            problems.append(f"{name}: {len(st['texts'])} paragraphs, empty: {empty}")
        whole = " ".join(st["texts"])
        for want in ("Mark", "hallo@bazibo.nl", "Bagh-Chal", "€1", "3"):
            if want not in whole:
                problems.append(f"{name}: {want!r} missing from the text")
        if st["small"] or st["wide"] > 0 or st["out"]:
            problems.append(f"{name}: {st['small']} paragraphs under 16px, {st['wide']}px sideways scroll, {st['out']} past the edge")
        if st["back"][0] < 59.5 or st["back"][1] < 59.5:
            problems.append(f"{name}: the back button is {st['back']}")
        if st["href"] != ABOUT[lang]["privacy"] or st["linkH"] < 44 or st["mailto"] or st["aria"] != ABOUT[lang]["title"]:
            problems.append(f"{name}: privacy link {st['href']!r} {st['linkH']}px, mailto links {st['mailto']}, label {st['aria']!r}")
        page.screenshot(path=str(SHOTS / f"about-{label}.png"))
        page.locator("#about-privacy").scroll_into_view_if_needed()
        page.wait_for_timeout(100)
        page.screenshot(path=str(SHOTS / f"about-{label}-end.png"))
        if app:
            page.evaluate("window.__bubbels.back()")  # the Android back button
        else:
            page.tap("#screen-about [data-go='settings']")
        page.wait_for_timeout(150)
        if not page.is_visible("#screen-settings"):
            problems.append(f"{name}: back did not return to the settings")
        csp = page.evaluate("window.__csp || []")
        if not app and label == "390x844":
            # the privacy page opens from here (a page of the app itself, no gate needed)
            page.tap("#btn-about")
            page.wait_for_selector("#screen-about.active")
            page.locator("#about-privacy").scroll_into_view_if_needed()
            page.locator("#about-privacy").tap()
            page.wait_for_url("**/" + ABOUT[lang]["privacy"])
            page.wait_for_selector("h1")
            if ABOUT[lang]["h1"] not in page.inner_text("h1"):
                problems.append(f"{name}: the privacy link went to {page.url}")
        if errors or outside or csp:
            problems.append(f"{name}: errors {errors[:2]}, outside requests {outside[:2]}, CSP {csp[:2]}")
        ctx.close()


IOS_APP = "window.Capacitor = { isNativePlatform: () => true, getPlatform: () => 'ios', Plugins: {} };"


def ios_free_only(browser, base, problems):
    """The iOS app while it sells nothing (js/free-only.js; Apple reviews locked content it cannot
    buy as incomplete): in an iOS stand-in every game's first screen shows no "Volledige versie"
    fold, no locked choice, no padlock and no word about a full version or a free part; Settings has
    no full-version block and Over Bazibo no price; Bubbels' level 10 ends with "Kies er nog een",
    which lands on the level list with no card."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844},
                              device_scale_factor=1, is_mobile=True, has_touch=True)
    ctx.add_init_script(IOS_APP)
    ctx.add_init_script(seeded(BUBBELS_NINE))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    seen = """() => {
      const scr = document.querySelector('.screen.active');
      const vis = (el) => el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
      const bad = [...scr.querySelectorAll('.full-fold, .locked, svg.lock, .kleur-badge.lock, .pg-lock')].filter(vis);
      // a line over a group of choices with nothing visible left under it (Afval's age lines once)
      const orphan = [...scr.querySelectorAll('.menu-line')].filter(vis).filter((p) => {
        // the first visible sibling with a choice in it must come before the next heading
        for (let el = p.nextElementSibling; el; el = el.nextElementSibling) {
          if (!vis(el)) continue;
          if (el.matches('.menu-line, h2, h3')) return true;
          if (el.matches('button, a, input') || [...el.querySelectorAll('button, a, input')].some(vis)) return false;
        }
        return true;
      });
      bad.push(...orphan);
      return { screen: scr.id, bad: bad.map((el) => el.getAttribute('class') + ':' + el.textContent.trim().slice(0, 30)).slice(0, 3),
               words: (scr.innerText.match(/volledige versie|gratis|kopen|€/gi) || []).slice(0, 3) };
    }"""
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if "free-only" not in (page.get_attribute("html", "class") or ""):
        problems.append("ios free-only: the iOS stand-in did not enter free-only")
    ids = page.eval_on_selector_all("[data-game]", "els => els.map((e) => e.dataset.game)")
    if len(ids) < 37:
        problems.append(f"ios free-only: only {len(ids)} game tiles")
    for g in ids:
        page.goto(base + "/index.html?test")
        page.wait_for_selector("html[data-ready='1']")
        page.locator(f'[data-game="{g}"]').first.scroll_into_view_if_needed()
        page.locator(f'[data-game="{g}"]').first.click()
        page.wait_for_timeout(500)
        st = page.evaluate(seen)
        if st["screen"] == "screen-home" or st["bad"] or st["words"]:
            problems.append(f"ios free-only: {g} shows {st}")
            page.screenshot(path=str(SHOTS / f"ios-free-only-{g}.png"))
    # Settings and Over Bazibo
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#btn-settings")
    page.wait_for_selector("#screen-settings.active")
    st = page.evaluate(seen)
    if st["bad"] or st["words"] or page.is_visible("#btn-full"):
        problems.append(f"ios free-only: Settings shows {st}, full-version button visible: {page.is_visible('#btn-full')}")
    if page.is_visible("#roadmap-link"):
        problems.append("ios free-only: Settings links to Plannen (full of the full version)")
    if page.locator("#btn-app-code").count() or "Al een code" in page.inner_text("body"):
        problems.append("ios free-only: the iOS app offers to enter a code (issue #163: web codes stay off iOS)")
    page.click("#btn-about")
    page.wait_for_selector("#screen-about.active")
    st = page.evaluate(seen)
    if st["words"]:
        problems.append(f"ios free-only: Over Bazibo says {st['words']}")
    # the parents' pages the app opens: nothing about buying
    for path in ("nl/privacy/index.html", "nl/voorwaarden/index.html", "en/privacy/index.html", "en/terms/index.html"):
        page.goto(f"{base}/{path}")
        page.wait_for_selector("h1")
        page.wait_for_timeout(300)
        words = page.evaluate(r"() => document.body.innerText.match(/volledige versie|full version|kopen|aankoop|buy|purchase|€|gratis|free part/gi) || []")
        if words:
            problems.append(f"ios free-only: {path} says {words[:4]}")
        links = page.evaluate("() => [...document.querySelectorAll('a[href*=plannen], a[href*=roadmap]')].filter((a) => a.getClientRects().length).length")
        if links:
            problems.append(f"ios free-only: {path} links to Plannen/Roadmap ({links})")
    page.screenshot(path=str(SHOTS / "ios-free-only-about.png"))
    # the end of Bubbels' free part: no offer, just back to the list
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-bubbels")
    page.evaluate("window.__bubbels.play(9)")
    page.wait_for_function("window.__bubbels.state().phase === 'aim'", timeout=4000)
    page.evaluate("window.__bubbels.clear()")
    page.wait_for_selector("#overlay:not([hidden]) #ov-buttons button", timeout=6000)
    labels = card_buttons(page)
    text = page.inner_text("#ov-text").strip()
    page.screenshot(path=str(SHOTS / "ios-free-only-bubbels-10.png"))
    if not labels or labels[0] != "Kies er nog een" or text:
        problems.append(f"ios free-only: the level 10 card is {labels} with text {text!r}")
    else:
        page.click("#ov-buttons button >> nth=0")
        landed(page, "ios free-only bubbels level 10", "levels", problems)
        st = page.evaluate(seen)
        if st["bad"] or st["words"]:
            problems.append(f"ios free-only: the level list after level 10 shows {st}")
    if errors:
        problems.append(f"ios free-only: page errors {errors[:2]}")
    ctx.close()


# The iOS app with its App Store purchase on: the store stand-in of the offer tests on iOS, with the
# App Store's Dutch price (€ 0,99, the price point nearest to € 1).
IOS_STORE_APP = STORE_APP.replace("getPlatform: () => 'android'", "getPlatform: () => 'ios'").replace("'€ 1,00'", "'€ 0,99'")
assert "'ios'" in IOS_STORE_APP and "'€ 0,99'" in IOS_STORE_APP, "IOS_STORE_APP: STORE_APP changed, the stand-in is not iOS"


def ios_store(browser, base, problems):
    """The iOS app with IOS_STORE_PURCHASE on (docs/how-to/ios.md): no free-only mode; Bubbels has
    its "Volledige versie" fold, and its level 11 opens the offer card with the App Store's price,
    "Voor ouders: kopen", "Aankoop herstellen" and "Later"; buying and restoring ask the parental
    gate first; a purchase opens level 11; Settings has the full-version button (the way to restore)
    and no code button; no link out of the app (the Play link, the payment link) is visible."""
    ctx = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844},
                              device_scale_factor=1, is_mobile=True, has_touch=True)
    ctx.add_init_script(IOS_STORE_APP)
    ctx.add_init_script(seeded(BUBBELS_NINE))
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/index.html?test")
    page.wait_for_selector("html[data-ready='1']")
    if "free-only" in (page.get_attribute("html", "class") or ""):
        problems.append("ios store: the iOS app with its purchase on still entered free-only")
    outside = page.evaluate("""() => [...document.querySelectorAll('a[href^="http"]')]
        .filter((a) => a.getClientRects().length).map((a) => a.href)""")
    if outside:
        problems.append(f"ios store: links out of the app on the home screen: {outside[:3]}")
    page.click("#tile-bubbels")
    page.wait_for_timeout(400)
    if not page.locator("#screen-levels .full-fold").count():
        problems.append("ios store: Bubbels shows no Volledige versie fold")
    unfold(page)
    page.locator("#screen-levels .full-fold .level-cell >> nth=0").click()
    page.wait_for_timeout(200)
    labels = card_buttons(page)
    text = page.inner_text("#ov-text") if labels else ""
    page.screenshot(path=str(SHOTS / "ios-store-offer.png"))
    if labels != ["Voor ouders: kopen", "Aankoop herstellen", "Later"] or "€ 0,99" not in text:
        problems.append(f"ios store: level 11's offer card is {labels} with text {text!r}")
    if labels and page.is_visible("#ov-parents"):
        problems.append(f"ios store: the offer has a parents' link {page.inner_text('#ov-parents')!r} (no code entry on iOS)")
    else:
        # restore asks the gate; cancelling it lands back on the list
        page.click("#ov-buttons button >> nth=1")
        page.wait_for_selector(".gate-input")
        page.click("#ov-buttons button >> nth=1")
        landed(page, "ios store restore gate cancelled", "levels", problems)
        # buy through the gate
        page.locator("#screen-levels .full-fold .level-cell >> nth=0").click()
        page.wait_for_timeout(200)
        page.evaluate("window.__storeNext = 'buy'")
        page.click("#ov-buttons button >> nth=0")
        page.wait_for_selector(".gate-input")
        m = re.search(TEXT["nl"]["ask"], page.inner_text("#ov-text"))
        page.fill(".gate-input", str(WORDS["nl"].index(m.group(1)) * WORDS["nl"].index(m.group(2))))
        page.click("#ov-buttons button >> nth=0")
        try:
            page.wait_for_function("!!window.__bubbels.full()", timeout=4000)
        except Exception:
            problems.append("ios store: the purchase did not open the full version")
        page.wait_for_timeout(150)
        if card_buttons(page):
            page.click("#ov-buttons button >> nth=0")
        landed(page, "ios store bought", "levels", problems)
        if page.locator("#screen-levels .full-fold .level-cell").count():
            problems.append("ios store: after the purchase levels are still locked")
    # Settings: the full-version button (the offer card with "Aankoop herstellen"), never a code
    ctx2 = browser.new_context(bypass_csp=True, locale="nl-NL", viewport={"width": 390, "height": 844},
                               device_scale_factor=1, is_mobile=True, has_touch=True)
    ctx2.add_init_script(IOS_STORE_APP)
    page2 = ctx2.new_page()
    page2.on("pageerror", lambda e: errors.append(str(e)))
    page2.goto(base + "/index.html?test")
    page2.wait_for_selector("html[data-ready='1']")
    page2.click("#btn-settings")
    page2.wait_for_selector("#screen-settings.active")
    if not page2.is_visible("#btn-full") or page2.locator("#btn-code").count():
        problems.append(f"ios store: Settings full-version button visible {page2.is_visible('#btn-full')}, code button {page2.locator('#btn-code').count()}")
    if page2.locator("#btn-app-code").count() or "Al een code" in page2.inner_text("body"):
        problems.append("ios store: the iOS app offers to enter a code (issue #163: web codes stay off iOS)")
    else:
        page2.click("#btn-full")
        page2.wait_for_timeout(200)
        got = card_buttons(page2)
        if "Aankoop herstellen" not in got:
            problems.append(f"ios store: Settings' full-version card is {got}, no restore")
    # the parents' pages: their purchase blocks shown, never the website's code or a payment link
    for path in ("nl/voorwaarden/index.html", "en/terms/index.html", "nl/privacy/index.html", "en/privacy/index.html",
                 "nl/plannen/index.html", "en/roadmap/index.html"):
        page2.goto(f"{base}/{path}")
        page2.wait_for_selector("h1")
        page2.wait_for_timeout(300)
        bad = page2.evaluate(r"""() => [document.body.innerText.match(/stripe|ideal/gi) || [],
            [...document.querySelectorAll('a[href^="http"]')].filter((a) => a.getClientRects().length).map((a) => a.href)
              .filter((h) => !/^https:\/\/github\.com\/MWest2020\//.test(h)),
            [...document.querySelectorAll('[data-sales]')].filter((el) => !el.getClientRects().length).length]""")
        if bad[0] or bad[1] or bad[2]:
            problems.append(f"ios store: {path} shows {bad[0][:2]} / links {bad[1][:3]} / {bad[2]} purchase blocks hidden")
    if errors:
        problems.append(f"ios store: page errors {errors[:2]}")
    ctx2.close()
    ctx.close()


def ios_app(browser, base, problems):
    """The iOS app as the switch in billing-native.js has it: selling (ios_store) or free-only."""
    src = (WEB / "js" / "billing-native.js").read_text()
    if "export const IOS_STORE_PURCHASE = true;" in src:
        ios_store(browser, base, problems)
    else:
        ios_free_only(browser, base, problems)


# ---------- accessibility (axe-core) ----------
# axe-core is a test tool, never served or bundled: MPL-2.0, which the app's own licence rule does not
# allow for shipped code, so it is downloaded here (pinned version, checked against its sha512) into
# a cache outside the repository, like Playwright's own browser.
AXE_VERSION = "4.14.1"
AXE_SHA512 = "FHfa+lmNjQZfJz1q8wKqIDwC6DExcHt/pkjNQb09a3NPjCKg2rhu5qb2S4r76ASyFNNtuFooJpZe37OgudVGtQ=="
AXE_BASELINE = ROOT / "tests" / "a11y-baseline.json"
# WCAG 2.0, 2.1 and 2.2, levels A and AA; a violation of impact serious or critical fails the run,
# moderate and minor ones are printed as notes
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
AXE_FAILS = ("serious", "critical")


def axe_source():
    """axe.min.js of AXE_VERSION from the npm registry, cached in ~/.cache/bazibo-axe/<version>/."""
    import hashlib
    import io
    import tarfile
    import urllib.request
    cache = Path(os.environ.get("AXE_CACHE", Path.home() / ".cache" / "bazibo-axe")) / AXE_VERSION
    js = cache / "axe.min.js"
    if not js.exists():
        url = f"https://registry.npmjs.org/axe-core/-/axe-core-{AXE_VERSION}.tgz"
        with urllib.request.urlopen(url, timeout=60) as r:
            data = r.read()
        got = base64.b64encode(hashlib.sha512(data).digest()).decode()
        if got != AXE_SHA512:
            raise RuntimeError(f"axe-core {AXE_VERSION}: sha512 {got} is not the pinned one")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            body = tar.extractfile("package/axe.min.js").read()
        cache.mkdir(parents=True, exist_ok=True)
        js.write_bytes(body)
    return js.read_text(encoding="utf-8")


AXE_RUN_JS = """async (tags) => {
  const r = await axe.run(document, { runOnly: { type: 'tag', values: tags }, resultTypes: ['violations'] });
  return r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help,
    nodes: v.nodes.map((n) => n.target.join(' ')).slice(0, 5), count: v.nodes.length }));
}"""


def axe_check(page, name, src, found):
    """Run axe on what the page shows now; keep every violation under `name`."""
    if not page.evaluate("typeof window.axe === 'object'"):
        page.evaluate(src)
    found[name] = page.evaluate(AXE_RUN_JS, AXE_TAGS)


def a11y(browser, base, problems):
    """Screen readers work on Bazibo (Mark, 3 Dec 2026: "dit is uniek dit moeten we ook houden"):
    axe-core (WCAG 2.0-2.2 A and AA) on the home screen in Dutch and English, Settings, Over Bazibo,
    the parental gate and the offer, the transfer screen, the parents' pages (privacy, terms,
    plans; NL and EN) and five representative games (Bubbels, Paartjes, Vier op een rij, Klok
    kijken, Kleurplaten: a canvas game, a card game, a board game, a learning game with a drag, a
    creative tool), each with its first card (if any) and its menu, and four of them in play; and
    the first screen of every other game, so a new game is checked from its first PR. A serious or critical
    violation that is not in tests/a11y-baseline.json fails; a baseline entry no longer found is
    printed, so the baseline only shrinks. docs/explanation/accessibility.md says why."""
    try:
        src = axe_source()
    except Exception as e:  # keep the rest of the run's report
        problems.append(f"a11y: could not get axe-core {AXE_VERSION}: {e}")
        return
    baseline = json.loads(AXE_BASELINE.read_text(encoding="utf-8"))["known"]
    errors = []
    found = {}
    for lang in ("nl", "en"):
        ctx = browser.new_context(bypass_csp=True, locale="nl-NL" if lang == "nl" else "en-GB", viewport={"width": 390, "height": 844},
                                  device_scale_factor=1, is_mobile=True, has_touch=True, reduced_motion="reduce")
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(f"request {r.url}") if not r.url.startswith(base) and not r.url.startswith("data:") else None)

        def opened(gid):
            # a game screen (or its first card) is up before axe looks, never still the home screen
            page.wait_for_selector("#overlay:not([hidden]), .screen.active:not(#screen-home)", timeout=8000)

        def home():
            page.goto(base + "/index.html?test")
            page.wait_for_selector("html[data-ready='1']")
            page.wait_for_timeout(200)

        home()
        axe_check(page, f"home-{lang}", src, found)
        if lang == "en":
            ctx.close()
            continue
        page.click("#btn-settings")
        page.wait_for_selector("#screen-settings.active")
        axe_check(page, "settings", src, found)
        page.click("#btn-about")
        page.wait_for_selector("#screen-about.active")
        axe_check(page, "about", src, found)
        home()
        page.click("#btn-settings")
        page.click("#btn-transfer")
        page.wait_for_selector(".gate-input")
        axe_check(page, "gate", src, found)
        solve_gate(page, "nl")
        page.wait_for_selector("#screen-transfer.active")
        page.wait_for_timeout(200)
        axe_check(page, "transfer", src, found)
        home()
        page.evaluate("window.__bubbels.offer()")
        page.wait_for_selector("#overlay:not([hidden])")
        axe_check(page, "offer", src, found)
        for gid in ("bubbels", "memory", "vier", "klok", "kleuren"):
            home()
            page.locator(f"#tile-{gid}").scroll_into_view_if_needed()
            page.locator(f"#tile-{gid}").click()
            opened(gid)
            page.wait_for_timeout(300)
            if page.is_visible("#overlay"):
                axe_check(page, f"{gid}-card", src, found)
                page.click("#ov-buttons button >> nth=0")
                page.wait_for_timeout(300)
            axe_check(page, gid, src, found)
            # and one screen in play: the board, the cards, the colouring page, the shooter
            if gid == "memory":
                for sel in (".memory-opt.size-2x3", ".memory-opt.theme-fruit", ".memory-opt.mode-solo"):
                    choose(page, sel)
                page.click("#memory-play")
            elif gid == "vier":
                choose(page, ".option-card.board-small")
                choose(page, ".option-card.mode-duo")
                page.click("#vier-play")
            elif gid == "kleuren":
                choose(page, "#kleur-list .kleur-card[data-page='p:zon']")
            elif gid == "bubbels":
                page.evaluate("window.__bubbels.play(0)")
            else:
                continue
            page.wait_for_timeout(400)
            axe_check(page, f"{gid}-play", src, found)
        # every other game's first screen too, so a new game passes the check from its first PR
        home()
        rest = [g for g in page.eval_on_selector_all("#tile-groups .tile[data-game]", "els => els.map((e) => e.dataset.game)")
                if g not in ("bubbels", "memory", "vier", "klok", "kleuren")]
        for gid in rest:
            home()
            page.locator(f"#tile-{gid}").scroll_into_view_if_needed()
            page.locator(f"#tile-{gid}").click()
            opened(gid)
            page.wait_for_timeout(300)
            axe_check(page, gid, src, found)
        for path in ("nl/privacy/index.html", "en/privacy/index.html", "nl/voorwaarden/index.html", "en/terms/index.html",
                     "nl/plannen/index.html", "en/roadmap/index.html"):
            page.goto(f"{base}/{path}")
            page.wait_for_selector("h1")
            page.wait_for_timeout(200)
            axe_check(page, path.split("/index.html")[0], src, found)
        ctx.close()
    seen = set()
    total = 0
    for name, violations in found.items():
        for v in violations:
            total += 1
            if v["impact"] not in AXE_FAILS:
                print(f"a11y note: {name}: {v['id']} ({v['impact']}) on {v['count']} element(s): {v['nodes'][:2]}")
                continue
            known = baseline.get(name, {}).get(v["id"])
            if known and v["count"] <= known["count"]:
                seen.add((name, v["id"]))
                if v["count"] < known["count"]:
                    print(f"a11y: {name}: {v['id']} is down to {v['count']} element(s); lower its count in tests/a11y-baseline.json")
                continue
            problems.append(f"a11y: {name}: {v['id']} ({v['impact']}, {v['help']}) on {v['count']} element(s): {v['nodes'][:3]}")
    for name, rules in baseline.items():
        if name not in found:
            problems.append(f"a11y: the baseline names the screen {name!r}, which was not checked (renamed or misspelt?)")
            continue
        for rule in rules:
            if (name, rule) not in seen:
                print(f"a11y: the baseline's {name}: {rule} is no longer found; take it out of tests/a11y-baseline.json")
    if errors:
        problems.append(f"a11y: page errors or requests outside the local server: {errors[:3]}")
    print(f"a11y: {len(found)} screens checked with axe-core {AXE_VERSION}, {total} violation(s) of any impact")


def pakjes_pick(page, level):
    b2_tap(page, f"#pakjes-menu [data-level='{level}']")
    page.wait_for_selector("#screen-pakjes.active")


def pakjes_keys(page, route):
    page.locator("#pp-board").focus()
    for char in route:
        page.keyboard.press(dict(U="ArrowUp", R="ArrowRight", D="ArrowDown", L="ArrowLeft")[char])


def pakjes_swipe(page, cdp, dx, dy, cancel=False):
    r = page.locator("#pp-board").bounding_box()
    x, y = r["x"] + r["width"] / 2, r["y"] + r["height"] / 2
    pi_touch(cdp, "touchStart", [dict(x=x, y=y)])
    for ratio in (.35, .7, 1):
        pi_touch(cdp, "touchMove", [dict(x=x + dx * ratio, y=y + dy * ratio)])
    pi_touch(cdp, "touchCancel" if cancel else "touchEnd", [])


def pakjes_flow(browser, base, problems):
    ctx = b2_context(browser, 390, 844, csp=True)
    ctx.add_init_script(OWNED_APP.replace('owned: () => true', 'owned: () => false'))
    ctx.add_init_script(seeded({"version": 1, "games": {"pakjes": {"stars": {"t2-1": 3}}}}))
    page, errors, foreign = b2_open(ctx, base)
    cdp = ctx.new_cdp_session(page)
    tap = lambda sel: b2_tap(page, sel)
    label = lambda: page.inner_text("#pp-description")
    message = lambda: page.inner_text("#pp-message")
    saved = lambda: page.evaluate("JSON.parse(localStorage.getItem('bubbels.save'))?.games?.pakjes || {}")
    check = lambda ok, what: None if ok else problems.append(f"pakjes: {what}")
    tile = page.locator("#tile-pakjes")
    check(tile.evaluate("el => el.closest('.tile-group').dataset.group") == "puzzles", "tile is outside Puzzles")
    tile.tap()
    menu = page.locator("#pakjes-menu")
    check(menu.locator(".next").count() == 1 and menu.locator(".next").get_attribute("data-level") == "t1-1", "not exactly t1-1 marked next")
    tap("#pakjes-how")
    tap("#ov-buttons button")
    check(not saved().get("howSeen"), "menu help persisted the first-play flag")
    tap("#pakjes-menu .full-fold > summary")
    random = menu.locator("[data-random]")
    check(random.count() == 1 and random.evaluate("el => el.closest('.full-fold') && el.parentElement.previousElementSibling.textContent === 'Pittig'"), "random is not only under locked Pittig")
    random.tap()
    check(where(page) == ["pakjes-menu", True] and card_buttons(page)[-1:] == ["Later"], "locked random did not offer full version over menu")
    tap("#ov-buttons button:last-child")
    locked = menu.locator("[data-level='t2-1']")
    check(not locked.locator(".star.on").count() and saved().get("stars", {}).get("t2-1") == 3, "locked result visible or lost")
    locked.tap()
    check(where(page) == ["pakjes-menu", True] and card_buttons(page)[-1:] == ["Later"], "locked board did not offer full version over menu")
    tap("#ov-buttons button:last-child")
    pakjes_pick(page, "t1-1")
    page.wait_for_selector("#overlay:not([hidden])")
    check(page.inner_text("#ov-title") == "Zo speel je", "first-play intro missing")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Escape")
    check(where(page) == ["pakjes-menu", False] and not saved().get("howSeen"), "back from intro did not leave without marking it")
    tap("#pakjes-continue")
    check(where(page) == ["pakjes", True] and "rij 2, kolom 2" in label(), "intro or starting cart not restored")
    tap("#ov-buttons button")
    check(saved().get("howSeen") == {"how": True}, "intro acknowledgement not persisted")
    check(page.locator("#pp-board").evaluate("el => document.activeElement === el"), "intro did not focus the board")
    page.screenshot(path=str(SHOTS / "pakjes-calm-390x844.png"))
    pakjes_swipe(page, cdp, 56, 1)
    page.wait_for_selector("#overlay[data-pakjes-card='win']")
    check(card_buttons(page) == ["Volgende", "Nog eens", "Levels"] and message() == "Alles bezorgd!", "touch win card skipped or incomplete")
    page.screenshot(path=str(SHOTS / "pakjes-win-390x844.png"))
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    tap("#tile-pakjes")
    check(menu.locator("[data-level='t1-1'] .star.on").count() == 3 and not menu.locator("#pakjes-continue").count(), "reload lost stars or kept unfinished board")
    pakjes_pick(page, "t1-2")
    start = label()
    pakjes_swipe(page, cdp, -62, 0, cancel=True)
    check(label() == start, "cancelled touch moved the cart")
    tap("#pp-board")
    check(label() == start, "a tap on the board moved the cart")
    pakjes_swipe(page, cdp, -90, 2)
    check("rij 4, kolom 2" in label(), "long swipe did not take exactly one step")
    tap("#pp-directions [data-dir='up']")
    check("rij 3, kolom 2" in label(), "first real arrow tap after swipe did not work")
    tap("#pp-directions [data-dir='down']")
    page.locator("#pp-directions [data-dir='up']").focus()
    page.keyboard.down("Enter")
    page.keyboard.down("Enter")
    page.keyboard.up("Enter")
    check("rij 3, kolom 2" in label(), "holding Enter on a direction button did not make exactly one step")
    tap("#pp-restart")
    check(label() == start and where(page) == ["pakjes", False], "walk-only restart did not reset immediately")
    pakjes_keys(page, "L")
    tap("#pp-hint")
    stand = page.locator(".pp-hint-stand").get_attribute("transform")
    check(message() == "Ga naar rechts om achter het pakje te komen." and all(page.locator(sel).count() == 1 for sel in
          (".pp-hint-parcel", ".pp-hint-stand", ".pp-hint-path")), "hint does not show all three markers or its shortest walk")
    page.locator("#pp-hint").focus()
    page.keyboard.press("ArrowUp")
    check("rij 4, kolom 2" in label(), "arrow was captured on the Hint button")
    page.locator("#pp-board").focus()
    page.keyboard.down("ArrowUp")
    page.keyboard.down("ArrowUp")
    page.keyboard.up("ArrowUp")
    check("rij 3, kolom 2" in label() and "Ga omlaag" in message() and page.locator(".pp-hint-stand").get_attribute("transform") == stand,
          "held key stepped twice or hint picked a different push after walking")
    pakjes_keys(page, "URD")
    check("één duw terug" in message() and not page.locator(".pp-hint-parcel").count(), "first deadlock missed or hint not cleared")
    tap("#pp-hint")
    check("één duw terug" in message() and not page.locator(".pp-hint-parcel").count(), "Hint suggested a push in a deadlock")
    pakjes_keys(page, "LDR")
    check("2 duwen terug" in message() and page.locator("#pp-undo.pp-recover").count(), "second dead push did not increment recovery")
    pakjes_keys(page, "R")
    check("2 duwen terug" in message(), "blocked movement cleared recovery")
    page.screenshot(path=str(SHOTS / "pakjes-recovery-390x844.png"))
    stuck = label()
    tap("#pakjes-back")
    tap("#pakjes-menu-back")
    tap("#tile-pakjes")
    tap("#pakjes-continue")
    check(label() == stuck and "2 duwen terug" in message(), "leaving to Home lost the board or recovery")
    tap("#pp-restart")
    check(page.locator(":focus").inner_text() == "Annuleren", "restart did not focus Cancel first")
    tap("#ov-buttons button")
    check(label() == stuck and page.locator(":focus").get_attribute("id") == "pp-restart", "cancel changed board or did not return focus")
    tap("#pp-undo")
    check("één duw terug" in message() and "rij 4, kolom 2" in label(), "one undo should restore one push and its cart")
    tap("#pp-undo")
    check(message() == "Je kunt weer verder." and "rij 2, kolom 3" in label() and page.get_attribute("#pp-undo", "aria-disabled") == "true",
          "second undo did not recover the precise snapshot")
    tap("#pp-overview")
    check(page.inner_text("#ov-title") == "Bordoverzicht" and "Pakjes: 3" in page.locator("#ov-steps li").nth(2).inner_text(), "overview missing restored parcel")
    page.keyboard.press("Escape")
    check(where(page) == ["pakjes", False] and page.locator(":focus").get_attribute("id") == "pp-overview", "back from overview left the puzzle or lost focus")
    pakjes_keys(page, "D")
    tap("#pp-restart")
    tap("#ov-buttons button:last-child")
    check(label() == start and not message() and page.get_attribute("#pp-undo", "aria-disabled") == "true", "confirmed restart kept history or recovery")
    pakjes_keys(page, "ULUR")
    page.wait_for_selector("#overlay[data-pakjes-card='win']")
    tap("#ov-buttons button:last-child")
    pakjes_pick(page, "t1-6")
    pakjes_keys(page, "UUURRDRDDLRUUULLLDDRRDRULURDLLLDRR")
    page.wait_for_selector("#overlay[data-pakjes-card='win']")
    check(card_buttons(page)[0] == "Meer puzzels" and saved().get("stars", {}).get("t1-6") == 3, "last free level did not save before the offer")
    tap("#ov-buttons button")
    check(where(page) == ["pakjes-menu", True] and card_buttons(page)[-1:] == ["Later"], "More puzzles opened the offer over the wrong screen")
    tap("#ov-buttons button:last-child")
    check(not menu.locator("#pakjes-continue").count(), "won level appeared as paused")
    b2_end(page, "pakjes flow", errors, foreign, problems)
    ctx.close()


def pakjes_layouts(browser, base, problems):
    axe = axe_source()
    found = {}
    for w, h, lang in [(320, 568, "nl"), (390, 844, "en"), (568, 320, "nl"), (844, 390, "nl"), (768, 1024, "nl"), (1280, 800, "en")]:
        ctx = b2_context(browser, w, h, lang, csp=True)
        ctx.add_init_script(OWNED_APP + "\nwindow.Capacitor.Plugins.App = {addListener: (_, fn) => window.androidBack = fn};")
        page, errors, foreign = b2_open(ctx, base)
        page.emulate_media(reduced_motion="reduce")
        label = f"pakjes {w}x{h} {lang}"
        audit = lang == "en" and w == 390
        if audit:
            axe_check(page, "home", axe, found)
        b2_tap(page, "#tile-pakjes")
        page.wait_for_selector("#pakjes-menu [data-level='t3-6']:not(.locked)")
        if audit:
            axe_check(page, "pakjes-menu-en", axe, found)
        pakjes_pick(page, "t3-6")
        b2_tap(page, "#ov-buttons button")
        if audit:
            axe_check(page, "pakjes-play-en", axe, found)
        page.screenshot(path=str(SHOTS / f"pakjes-tough-{w}x{h}-{lang}.png"))
        pakjes_keys(page, "DLLLLLUURULUR")
        if not page.locator("#pp-undo.pp-recover").count() or not re.search(r"\b2 (duwen|pushes)\b", page.inner_text("#pp-message")):
            problems.append(f"{label}: recovery count missing with reduced motion")
        b2_targets(page, "#screen-pakjes button", label, problems)
        b2_targets(page, "#pakjes-back", label, problems, least=60)
        cells, rectangles, spill = page.evaluate("""() => {
          const box = (el) => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
          const cells = [...document.querySelectorAll('.pp-cell')].map(box);
          const rects = [...document.querySelectorAll('#pp-board,.pp-status,#screen-pakjes button')].map(box);
          const status = document.querySelector('#pp-message');
          return [cells, rects, status.scrollWidth > status.clientWidth];
        }""")
        visible = lambda a: a[0] >= -.5 and a[1] >= -.5 and a[2] <= w + .5 and a[3] <= h + .5
        overlap = lambda a, b: min(a[2], b[2]) - max(a[0], b[0]) > .5 and min(a[3], b[3]) - max(a[1], b[1]) > .5
        if len(cells) != 48 or any(not visible(r) or min(r[2] - r[0], r[3] - r[1]) < 29.9 for r in cells):
            problems.append(f"{label}: the 8×6 cells are not all visible and at least 30 px")
        if spill or any(not visible(r) for r in rectangles) or any(overlap(a, b) for i, a in enumerate(rectangles) for b in rectangles[i + 1:]):
            problems.append(f"{label}: the board, status or controls spill or overlap")
        b2_tap(page, "#pp-overview")
        dialog = page.locator("#overlay .card")
        if not visible(dialog.evaluate("el => { const r = el.getBoundingClientRect(); return [r.left,r.top,r.right,r.bottom]; }")) or page.locator("#ov-steps li").count() != 6:
            problems.append(f"{label}: long overview does not fit in the dialog")
        page.screenshot(path=str(SHOTS / f"pakjes-overview-{w}x{h}-{lang}.png"))
        b2_targets(page, "#overlay:not([hidden]) button", label, problems)
        if (w, h) == (568, 320):
            rows = page.locator("#ov-steps")
            rows.focus()
            page.keyboard.press("End")
            expect(rows.locator("li").last).to_be_in_viewport(ratio=.5)
        page.evaluate("window.androidBack()")
        if where(page) != ["pakjes", False] or page.locator(":focus").get_attribute("id") != "pp-overview":
            problems.append(f"{label}: Android Back did not close the overview and return focus")
        page.evaluate("window.androidBack()")
        if where(page) != ["pakjes-menu", False] or not page.locator("#pakjes-continue").count():
            problems.append(f"{label}: Android Back did not pause the game")
        if w == 1280:
            pakjes_pick(page, "t3-6")
            pakjes_keys(page, "DLDLULLLUURDLDRRRRRURRDDLUUURULDLLLUULLDDDLDRRRRRRURDUULLLLULULDDDLDRRRR")
            expected = ["Play again", "Levels"]
        else:
            pakjes_pick(page, "t1-1")
            pakjes_keys(page, "R")
            expected = ["Next", "Play again", "Levels"] if lang == "en" else ["Volgende", "Nog eens", "Levels"]
        page.wait_for_selector("#overlay[data-pakjes-card='win']")
        if card_buttons(page) != expected:
            problems.append(f"{label}: win buttons {card_buttons(page)} instead of {expected}")
        b2_targets(page, "#overlay:not([hidden]) button", label, problems)
        page.evaluate("window.androidBack()")
        if where(page) != ["pakjes-menu", False] or page.locator("#pakjes-continue").count():
            problems.append(f"{label}: Android Back from a win kept an unfinished board")
        b2_end(page, label, errors, foreign, problems)
        ctx.close()
    inherited = found.pop("home")
    game_violations = 0
    for name, violations in found.items():
        new = [v for v in violations if v not in inherited]
        game_violations += len(new)
        if new:
            problems.append(f"axe {name}: {new}")
    print(f"pakjes: axe on {len(found)} screens, {game_violations} game-specific violations; shared home findings: {[v['id'] for v in inherited]}")


def pakjes_loading(browser, base, problems):
    ctx = browser.new_context(locale="en-GB", service_workers="block")
    page = ctx.new_page()
    held = []
    page.route(re.compile(r"/games/pakjes/hints\.js(?:\?|$)"), lambda route: held.append(route))
    page.goto(base)
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-pakjes")
    if held:
        problems.append("pakjes: lazy data requested before a level was chosen")
    with page.expect_request(re.compile(r"/games/pakjes/hints\.js(?:\?|$)")):
        page.click("#pakjes-menu [data-level='t1-1']")
    held.pop().fulfill(status=404, body="Unavailable")
    page.wait_for_selector("#pp-load-error:not(:empty)")
    if where(page) != ["pakjes-menu", False] or "Try again" not in page.inner_text("#pp-load-error"):
        problems.append("pakjes: failed data load left the menu or did not ask for a retry")
    with page.expect_request(re.compile(r"/games/pakjes/hints\.js\?")):
        page.click("#pakjes-menu [data-level='t1-1']")
    page.click("#pakjes-menu [data-level='t1-2']")
    held.pop().continue_()
    page.wait_for_selector("#overlay[data-pakjes-card='intro']")
    if page.inner_text("#pp-level") != "Easy · Level 2":
        problems.append("pakjes: retry opened an earlier board instead of the latest choice")
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    page.click("#tile-pakjes")
    with page.expect_request(re.compile(r"/games/pakjes/hints\.js(?:\?|$)")):
        page.click("#pakjes-menu [data-level='t1-1']")
    page.click("#pakjes-menu-back")
    page.click("#tile-pakjes")
    held.pop().continue_()
    page.wait_for_load_state("networkidle")
    if where(page) != ["pakjes-menu", False]:
        problems.append("pakjes: stale lazy load opened a board after leaving its menu")
    ctx.close()

    ctx = b2_context(browser, 390, 844, csp=True)
    page, errors, foreign = b2_open(ctx, base)
    cached = page.evaluate("""() => Promise.race([
      (async () => {
        await navigator.serviceWorker.ready;
        if (!navigator.serviceWorker.controller) {
          await new Promise(resolve => navigator.serviceWorker.addEventListener('controllerchange', resolve, { once: true }));
        }
        return !!(await caches.match(new URL('games/pakjes/hints.js', location.href)));
      })(),
      new Promise(resolve => setTimeout(() => resolve(false), 8000))
    ])""")
    if not cached:
        problems.append("pakjes: level data not available in the offline cache")
        ctx.close()
        return
    ctx.set_offline(True)
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    b2_tap(page, "#tile-pakjes")
    pakjes_pick(page, "t1-1")
    b2_tap(page, "#ov-buttons button")
    b2_tap(page, "#pp-directions [data-dir='right']")
    page.wait_for_selector("#overlay[data-pakjes-card='win']")
    b2_end(page, "pakjes offline", errors, foreign, problems)
    ctx.close()


def pakjes_random(browser, base, problems):
    codes = unlock_codes(browser, base)
    ctx = b2_context(browser, 390, 844, csp=True)
    ctx.add_init_script(f"window.__baziboUnlockTestKey = {json.dumps(codes['pub'])}")
    ctx.add_init_script(seeded({"version": 1, "webUnlock": {"code": codes["a"], "activated": True},
                                "games": {"pakjes": {"howSeen": {"how": True}}}}))
    ctx.add_init_script("""const randomValues = crypto.getRandomValues.bind(crypto);
      crypto.getRandomValues = (out) => out instanceof Uint32Array && out.length === 1 ? (out[0] = 5, out) : randomValues(out);""")
    page, errors, foreign = b2_open(ctx, base)
    page.wait_for_function("() => !!navigator.serviceWorker.controller")
    ctx.set_offline(True)
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    tap = lambda sel: b2_tap(page, sel)
    check = lambda ok, what: None if ok else problems.append(f"pakjes random: {what}")
    message = lambda: page.inner_text("#pp-message")
    random = page.locator("#pakjes-menu [data-random]")

    def walls():
        tap("#pp-overview")
        out = [row.split(".")[1] for row in page.locator("#ov-steps li").all_inner_texts()]
        tap("#ov-buttons button")
        return out

    tap("#tile-pakjes")
    check(random.count() == 1 and random.evaluate("el => !el.closest('.full-fold') && el.parentElement.previousElementSibling.textContent === 'Pittig'"), "random is not only under open Pittig")
    with page.expect_event("worker", predicate=lambda worker: worker.url.endswith("/js/gen-worker.js")):
        random.tap()
    page.wait_for_selector("#screen-pakjes.active")
    check(page.inner_text("#pp-level") == "Pittig · Willekeurig", "random board is not labelled")
    first_walls = walls()
    tap("#pp-hint")
    check(page.locator(".pp-hint-parcel").count() == 1, "no visible hint on a fresh board")
    page.screenshot(path=str(SHOTS / "pakjes-random-390x844-nl.png"))
    pakjes_keys(page, "RUL")
    check("één duw terug" in message(), "one deadlocked push was not counted")
    pakjes_keys(page, "DDR")
    check("2 duwen terug" in message(), "two deadlocked pushes were not counted")
    page.screenshot(path=str(SHOTS / "pakjes-random-recovery-390x844-nl.png"))
    tap("#pakjes-back")
    tap("#pakjes-continue")
    check("2 duwen terug" in message(), "keep playing lost the recovery history")
    tap("#pp-undo")
    check("één duw terug" in message(), "undo did not reduce the recovery count")
    tap("#pp-undo")
    check(message() == "Je kunt weer verder.", "undo did not recover a solvable state")
    tap("#pp-restart")
    pakjes_keys(page, "LURRRRDLDLURRRDLLULLLDDRULURRRRRDLLLULLDDRULURRRR")
    page.wait_for_selector("#overlay[data-pakjes-card='win']")
    page.screenshot(path=str(SHOTS / "pakjes-random-win-390x844-nl.png"))
    tap("#ov-buttons button:first-child")
    page.wait_for_selector("#screen-pakjes.active")
    check(walls() != first_walls, "another puzzle reused the same warehouse")
    page.reload()
    page.wait_for_selector("html[data-ready='1']")
    tap("#tile-pakjes")
    check("1 opgelost" in random.inner_text() and not page.locator("#pakjes-continue").count(), "wrong saved count or unfinished puzzle after reload")
    b2_end(page, "pakjes random offline", errors, foreign, problems)
    ctx.close()


def main():
    SHOTS.mkdir(exist_ok=True)
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(WEB)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    problems = []
    only = sorted(set(sys.argv[1:]))  # e.g. `tests/smoke.py dammen`: only that game's parts
    unknown = [n for n in only if n not in PARTS]
    if unknown:
        httpd.shutdown()
        print(f"unknown part(s): {', '.join(unknown)}; known: {', '.join(sorted(PARTS))}")
        return 2
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME)
            if only:
                for name in only:
                    for fn in PARTS[name]:
                        fn(browser, base, problems)
                browser.close()
                return report(problems)
            run(browser, base, "desktop", {"viewport": {"width": 1280, "height": 800}}, problems)
            run(
                browser,
                base,
                "phone",
                {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True},
                problems,
            )
            run(
                browser,
                base,
                "phone-en",
                {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 2, "is_mobile": True, "has_touch": True},
                problems,
                lang="en",
            )
            run_sideways(browser, base, problems)
            run_small_phone(browser, base, problems)
            for w, h in ((320, 568), (568, 320), (640, 360)):
                slang_glyphs(browser, base, w, h, problems)
            run_returning(browser, base, problems)
            random_play(browser, base, problems)
            random_cards_fit(browser, base, problems)
            kleuren_fits(browser, base, problems)
            tekenen_fits(browser, base, problems)
            tekenen_locked_four(browser, base, problems)
            tekenen_delete(browser, base, problems)
            kleuren_delete(browser, base, problems)
            klok_layouts(browser, base, problems)
            klok_touch(browser, base, problems)
            klok_digital(browser, base, problems)
            klok_digital_layouts(browser, base, problems)
            letters_play(browser, base, problems)
            doolhof_play(browser, base, problems)
            transfer_flow(browser, base, problems)
            transfer_camera_race(browser, base, problems)
            dammen_flow(browser, base, problems)
            dammen_layouts(browser, base, problems)
            baghchal_flow(browser, base, problems)
            baghchal_back_mid_move(browser, base, problems)
            baghchal_layouts(browser, base, problems)
            schaak_flow(browser, base, problems)
            schaak_layouts(browser, base, problems)
            ganzen_flow(browser, base, problems)
            ganzen_layouts(browser, base, problems)
            ludo_flow(browser, base, problems)
            ludo_back_mid_walk(browser, base, problems)
            ludo_layouts(browser, base, problems)
            pachisi_flow(browser, base, problems)
            pachisi_back_mid_walk(browser, base, problems)
            pachisi_layouts(browser, base, problems)
            offers_bubbels(browser, base, problems)
            offers_others(browser, base, problems)
            memory_flow(browser, base, problems)
            memory_layouts(browser, base, problems)
            kwartet_flow(browser, base, problems)
            kwartet_layouts(browser, base, problems)
            legpuzzel_flow(browser, base, problems)
            legpuzzel_layouts(browser, base, problems)
            legpuzzel_big(browser, base, problems)
            piano_flow(browser, base, problems)
            piano_layouts(browser, base, problems)
            piano_big(browser, base, problems)
            drums_flow(browser, base, problems)
            drums_layouts(browser, base, problems)
            verstop_flow(browser, base, problems)
            verstop_layouts(browser, base, problems)
            verstop_hints(browser, base, problems)
            verstop_hint_pixels(browser, base, problems)
            treintje_flow(browser, base, problems)
            treintje_layouts(browser, base, problems)
            treintje_csp(browser, base, problems)
            treintje_walls(browser, base, problems)
            blokken_flow(browser, base, problems)
            blokken_layouts(browser, base, problems)
            mollen_flow(browser, base, problems)
            mollen_layouts(browser, base, problems)
            sps_flow(browser, base, problems)
            sps_layouts(browser, base, problems)
            kralen_flow(browser, base, problems)
            kralen_layouts(browser, base, problems)
            kangoeroe_flow(browser, base, problems)
            kangoeroe_layouts(browser, base, problems)
            keuken_flow(browser, base, problems)
            keuken_layouts(browser, base, problems)
            keuken_csp(browser, base, problems)
            keuken_motion(browser, base, problems)
            kermis_flow(browser, base, problems)
            kermis_full(browser, base, problems)
            kermis_race(browser, base, problems)
            kermis_layouts(browser, base, problems)
            kermis_csp(browser, base, problems)
            winkel_flow(browser, base, problems)
            winkel_full(browser, base, problems)
            winkel_layouts(browser, base, problems)
            winkel_csp(browser, base, problems)
            winkel_motion(browser, base, problems)
            kaart_flow(browser, base, problems)
            kaart_layouts(browser, base, problems)
            papegaai_flow(browser, base, problems)
            papegaai_no_mic(browser, base, problems)
            papegaai_permission(browser, base, problems)
            papegaai_layouts(browser, base, problems)
            store_links(browser, base, problems)
            home_targets(browser, base, problems)
            home_calm(browser, base, problems)
            web_unlock(browser, base, problems)
            web_unlock_soon(browser, base, problems)
            web_unlock_native(browser, base, problems)
            web_unlock_android_code(browser, base, problems)
            sw_update(browser, base, problems)
            home_grid(browser, base, problems)
            disco_flow(browser, base, problems)
            dj_flow(browser, base, problems)
            afval_flow(browser, base, problems)
            schenken_flow(browser, base, problems)
            schenken_lost(browser, base, problems)
            pakjes_flow(browser, base, problems)
            pakjes_layouts(browser, base, problems)
            pakjes_loading(browser, base, problems)
            pakjes_random(browser, base, problems)
            beweeg_flow(browser, base, problems)
            about_flow(browser, base, problems)
            ios_app(browser, base, problems)
            a11y(browser, base, problems)
            browser.close()
    finally:
        httpd.shutdown()
    return report(problems)


# the parts that can be run on their own: `uv run --with playwright python tests/smoke.py dammen`
PARTS = {"dammen": (dammen_flow, dammen_layouts), "baghchal": (baghchal_flow, baghchal_back_mid_move, baghchal_layouts),
         "schaak": (schaak_flow, schaak_layouts),
         "ganzen": (ganzen_flow, ganzen_layouts),
         "ludo": (ludo_flow, ludo_back_mid_walk, ludo_layouts),
         "pachisi": (pachisi_flow, pachisi_back_mid_walk, pachisi_layouts),
         "offers": (offers_bubbels, offers_others), "bubbels": (offers_bubbels,),
         "memory": (memory_flow, memory_layouts),
         "kwartet": (kwartet_flow, kwartet_layouts),
         "legpuzzel": (legpuzzel_flow, legpuzzel_layouts, legpuzzel_big),
         "piano": (piano_flow, piano_layouts, piano_big, piano_bars),
         "drums": (drums_flow, drums_layouts, drums_bars),
         "letters": (letters_play,),
         "kangoeroe": (kangoeroe_flow, kangoeroe_layouts),
         "keuken": (keuken_flow, keuken_layouts, keuken_csp, keuken_motion),
         "kermis": (kermis_flow, kermis_full, kermis_race, kermis_layouts, kermis_csp),
         "winkel": (winkel_flow, winkel_full, winkel_layouts, winkel_csp, winkel_motion),
         "treintje": (treintje_flow, treintje_layouts, treintje_csp, treintje_walls),
         "blokken": (blokken_flow, blokken_layouts),
         "mollen": (mollen_flow, mollen_layouts),
         "sps": (sps_flow, sps_layouts),
         "kralen": (kralen_flow, kralen_layouts),
         "verstop": (verstop_flow, verstop_layouts, verstop_hints, verstop_hint_pixels),
         "verstop-pixels": (verstop_hint_pixels,),
         "kaart": (kaart_flow, kaart_layouts),
         "papegaai": (papegaai_flow, papegaai_no_mic, papegaai_permission, papegaai_layouts),
         "doolhof": (doolhof_play,),
         "klok": (klok_layouts, klok_touch, klok_digital, klok_digital_layouts),
         "store": (store_links, home_targets, home_calm),
         "unlock": (web_unlock, web_unlock_soon, web_unlock_native, web_unlock_android_code, sw_update),
         "home": (home_grid,),
         "tekenen": (tekenen_play, tekenen_delete, tekenen_fits, tekenen_locked_four),
         "kleuren": (kleuren_play, kleuren_delete, kleuren_fits),
         "disco": (disco_flow,), "dj": (dj_flow,), "afval": (afval_flow,), "schenken": (schenken_flow, schenken_lost), "beweeg": (beweeg_flow,),
         "batch2": (disco_flow, dj_flow, afval_flow, schenken_flow),
         "pakjes": (pakjes_flow, pakjes_layouts, pakjes_loading, pakjes_random),
         "about": (about_flow,),
         "ios": (ios_app,),
         "a11y": (a11y,)}


def report(problems):
    if problems:
        print("FAIL")
        for line in problems:
            print(" -", line)
        return 1
    print(f"OK: screenshots in {SHOTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
