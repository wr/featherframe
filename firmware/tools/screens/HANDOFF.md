# Boot / first-run screens — handoff

State of the illustrated boot + onboarding panel screens on the EE03 (10.3" ED103TC2,
IT8951, 1404×1872 portrait / 1872×1404 native landscape). Branch
`wells/w-574-frame-buttons-check-now-collage-status-page`.

## Current status — working, flashed
Boot sequence on the panel:
`splash → "Connecting to Wi-Fi" (wren flies in) → "Connecting to server" (empty house)
→ "Downloading image" (wren in the hole) → server bird plate`. First run shows the
setup-portal steps instead, then hands over to the SAME flow after one full repaint —
there is no separate onboarding checklist.
- Splash + each connecting screen render; the birdhouse + wordmark hold steady and only
  the changed box (bird / wren / pill) repaints.
- The plate (e.g. American Goldfinch from `10.0.2.15:8090`) loads ~10–12 s after
  "Downloading…" (server render + transfer time).
- Button toasts are baked pills too (`toast_assets`): in-progress toasts carry the
  sweeping mark, "Already up-to-date" a check, failures a slashed icon; every pill is black — all
  pushed as DU tiles at the toast band over the plate margin (the old GFX-font
  1-bit toast path is gone). Dark mode is gone (W-821): nothing baked is ever
  inverted. Type keeps clear of the mat (~4%/edge); art bleeds.
- Error states (W-587): a dead-ended attempt swaps the pill band in place (the black
  pill with a slashed icon; HTTP 503 has no icon: "Waiting for the first image")
  with a "Trying again in N min" line beneath; over a painted plate only a small
  slashed glyph appears in the margin corner past ≥4 fails and ≥30 min. Backoff:
  deep-sleep 1→5→15 min capped (RTC-tracked); always-awake 15 s→60 s. The portal
  never auto-opens when credentials exist (first run / KEY3-hold only), and the
  watchdog is armed in both power models.

## How it's built
**Bake pipeline** — `bake_screens.py` (run with the server venv):
`server/.venv/bin/python firmware/tools/screens/bake_screens.py [--preview]`
- **Art** — `boot_art.py`, a plate's own setting in the Audubon manner (W-716, 4–5 Sep
  2026): a lichened hawthorn limb entering from the RIGHT, one bough climbing bare to the
  upper left and a lower limb ending bare toward the left, blossom and leaves at the fork
  as counter-mass; a Carolina Wren arrives on the wing (Wi-Fi), perches clear on the upper
  tip (server), and its mate joins on the lower limb (download) — the folio's pair. Laid
  out exactly as a single-species plate: full-bleed art from the panel's top to the caption
  gap above the wordmark (rows 0..1361), stems cut flush at that edge. `generate` buys four
  square gpt-image-2 draws through the server's `OpenAIImageModel` (`/v1/images/edits`, wren
  plates 83/78/18 as style references) — the setting, an edit adding the flying wren, an
  edit with it perched, and an edit of THAT sheet adding the mate; `cut` writes
  `art/plate_base/fly/perch/second.png` + `plate_layout.json` at panel width with 60 rows of
  paper on top so the composition clears the mat, each with a `_color` twin (the same cut
  of the same colour draw) that the EE02's screens are baked from, plus the server's
  fallback-plate bough (`server/featherframe/art/bough.png` + `bough_color.png`). Things learned the hard way, all in the
  script: the plates' paper normaliser crushes a mostly-paper sheet to a silhouette (own
  linear levels); thin armatures give phase correlation no scale to lock on (translation
  only); the model moves twigs to make room for a bird, so the flying wren is *added ink*
  off the setting with its DU box moved by search to bare paper inside the mat, and each
  perched wren is cut as ink off the base twig and stood on that twig by its feet (the
  mate is the added blob that isn't the first bird). Raw colour draws + prompt sidecars
  live in `art/raw/`; generate runs on the box (`--key-from-db`), cut anywhere with plates.
  Screens: splash/setup = setting, Wi-Fi = arriving, server = perched, download = the pair.
- Type is set by the SERVER's own typography module (`sys.path` → `server/`): the
  wordmark IS the plate title (the bundled script, Pinyon Script, at the plates' auto-fit
  `theme.SCRIPT_TITLE_SIZE`, via `typography.draw_script`), and the splash
  version line is the plates' engraved capitals (`typography.draw_engraved`, IM Fell Double Pica SC
  at `theme.SUBTITLE_SIZE`) under a hedera. A plate-typography change on the
  server re-bakes straight into the boot face. The designer's original `boot_v2.svg` (7.6 MB) left the repo in W-738; every clone before it still carries it.
- Pills: Inter Medium (vendored in `./fonts`, OFL) for readability, with a
  three-diamond **loading mark** — the solid diamond sweeps left→right. The bake
  emits per-screen animation tiles + native mirrored coords (`FfLoader` in the
  header); baked screens carry frame 0, and tiles are byte-checked against them.
- The bird / pill boxes are baked **binary on purpose** so their windows refresh
  with DU (no flash): both wren boxes are **Bayer-dithered** (the engraved wren is
  wash over line; a threshold blobs it — do not change this back). The perch box
  takes its bit of base twig with it and re-dithers identically on both screens it
  appears on. Everything else stays 16-level gray.
- The **setup** screen (`screen_setup`) shares the splash's setting and lays a card
  over it, with the network, password and address in white tables (W-1262). The
  **welcome** screen (`screen_welcome`) is the pair, for a frame in its box; error/retry/corner tiles come from `error_assets()`.
- Gray output: fixed white‑point + gamma LUT `apply_curve()` (`WHITE_PT=246`,
  `GRAY_GAMMA=1.4`). MUST stay content‑independent — a mean‑based contrast maps the same
  birdhouse to different values per screen and makes the whole thing diff/flash.
- Output: 4bpp gray in native 1872×1404 (rot90 like the server), PackBits‑packed into
  `firmware/src/ff_screens.h` (~1.4 MB), + `contact_sheet.png` preview.

**Firmware** — `src/main.cpp`:
- `showScreen(idx)`: entry screens (SPLASH/SETUP/WELCOME) do a full `displayFrame` (gray). Every
  other screen diffs vs the previous baked body, bands the changed native COLUMNS, and
  does a **windowed IT8951 update** per box (`tconLoadImage` + `tconDisplayArea`). The
  waveform is chosen per window by content: binary boxes (bird, wren, pills — baked
  that way on purpose) take **DU** (no flash); windows with real grays take **GC16**.
  With the current bake, every boot transition is DU — nothing flashes until the
  plate's own full refresh.
- `loaderTask` (FreeRTOS, core 1) sweeps the loading mark: it pushes the baked
  `ff_loader[]` tiles as ~200ms DU partials every `FF_LOADER_STEP_MS` while
  `g_loaderAnim.on` — through Wi‑Fi connect, server connect, and the download, which
  all block the main task. `g_panelMutex` (recursive) serializes every panel touch
  (`showScreen`/`displayFrame`/toasts vs the task); a full refresh disarms the mark.
- Coordinates are **mirrored** (`mx = FF_NATIVE_W - nx - nw`): the panel flips X, which is
  invisible at full width but not for a window.
- The 3 screen buffers (`g_scrBuf/g_scrPrev/g_scrWin`, ~1.3 MB each) are file‑scope and
  **freed in `fetchAndRender()`** before the plate loads — see the critical gotcha below.

## Critical gotchas (do not relearn these)
1. **1‑bit path can't render the panel's full width** — the bottom quarter comes up black.
   Everything full‑panel goes through the 16‑gray path (`displayFrame` / bird plates). See
   memory `panel-1bit-cant-render-full-width`.
2. **Plate silently fails if PSRAM is fragmented.** `tconHostAreaPackedPixelWrite` mallocs
   a ~1.31 MB mirror buffer for the full write; if the largest free block is under that it
   `return`s without loading and the panel keeps the old screen. Keep boot buffers freed
   before any full plate load — and never grow the boot-time PSRAM budget: retaining the
   frame copy (`g_lastFrame`) at the splash paint once pushed the SETUP screen's full
   write past the cliff and the portal instructions never reached the glass. Retention is
   fetch-path-only for this reason; `displayFrame` logs `psram largest free` so the
   failure is no longer silent.
3. **Panel needs pioarduino Arduino‑ESP32 v3** to cold‑init, and a **real power‑on**
   (soft/RTS resets don't cold‑init). See memory `panel-needs-pioarduino-v3`.
4. **"Panel dead" is usually the USB cable** (power‑only / flaky) — no amber boot LED,
   flapping port. See memory `panel-dead-check-usb-cable`.
5. Native‑USB flashing: if the port vanishes, hold BOOT, tap RESET, release BOOT for a
   stable download port. Reading serial with DTR/RTS toggling can bounce it to download.

## Remaining work
- The power model is now served by the config page (**Power**: always awake /
  deep sleep, W-736) and stored on the device; nothing to flip in `ff_config.h`.
  The wall still runs always awake (~4–5 days per charge); deep sleep is untested on
  the bench (ext1 button wake, sleep current).

## Build / flash / test
```
server/.venv/bin/python firmware/tools/screens/bake_screens.py --preview   # re-bake + preview
cd firmware && pio run -e xiao_ee03 -t upload --upload-port /dev/cu.usbmodem*  # build + flash
```
Read serial without bouncing to download mode: open the port with dtr/rts held inactive,
pulse RTS once to reset. `screen N` / `win …` / `frame …` / `panel updated` trace the boot.

## Files
- `bake_screens.py` — the whole bake (art + server typography → ff_screens.h).
- `boot_art.py` — draws + cuts the art (see **Art** above).
- `art/` — `plate_base.png`, `plate_fly.png`, `plate_perch.png`, `plate_second.png`, `plate_layout.json`
  (the cut art the bake composites 1:1); `art/raw/` the colour draws + prompt sidecars.
  The birdhouse versions (pen-and-ink, then Audubon-manner) and the first bare-bough cut are in git history.
- `fonts/` — vendored Inter Medium (pill text; OFL, see fonts/OFL.txt).
- `src/ff_screens.h` — generated; don't hand‑edit.
- `src/main.cpp` — `showScreen`, `loaderTask`, `freeScreenBuffers`, `displayFrame`,
  boot flow in `setup()`.
