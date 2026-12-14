# EXP-04 | One header for three services

Explorer · 2026-12-14 · Kvasir v2.25 `e2a755f` with brief `733f337` · Second prototype `4c9cdde` on `exp/exp-04-prism`

## Second pass | Recommended for review

Use `4c9cdde`. The first pass is `153d00b`. Both runs used the same saved source fixtures and reduced motion. The values below are the bottom of the first model and effort in CSS pixels from the top of the viewport, rounded to the nearest pixel. The bounds match in both themes.

| Viewport | Organisation, first → second | Personal, first → second |
|---|---|---|
| 1920 × 1080 | 525 → 516 | 548 → 539 |
| 1280 × 800 | 565 → 537 | 588 → 560 |
| 390 × 844 | 774 → 681 | 780 → 696 |

The second pass uses three segmented radio groups on the same tracks as the three role cards. The middle track shows subscriptions in Personal. The labels use sentence case and the numeric values use tabular spacing. The checked segment has a short rule and a heavier label. The desktop illustration uses a faceted lens, a graduated rim and three rays that match the role markers. It remains hidden on phones. The archived chip and last reading stay in Sources. Failed and stale live sources and an assumed credit rate stay above the verdict.

X1 run `20261214-164845-1b6d25` passed the test and screen suites. See `~/.tmp/x1-run/kvasir/20261214-164845-1b6d25/out/screens/` for the same file names as in the first run. The local gallery `/tmp/kvasir-exp04-comparison.html` embeds all 24 initial screenshots. All 36 gallery selections passed a Chromium check. The phone pair is also in `/tmp/kvasir-exp04-phones.png`.

The local pytest run passed 278 tests with two warnings and the same optional Bifrost skip described below. The new browser assertions check the archive location and missing-source warnings on cold start. Extra live warnings can still move the first pick. Verify with current data at integration.

## Decision

Use the full page width for controls. Put identity and art in a shallow band above them. This gives desktop readers one line of decisions from left to right. Phone readers get the same order down the page. The source note and the verdict remain visible without opening a settings panel.

I considered three layouts.

- A two-column hero with a larger illustration would fill the void but retain the height of three stacked switches.
- A single toolbar beside the name would put the verdict highest. Long plan names and the explanatory note would compete for space at 1280 px.
- **Prototype.** Separate navigation, identity and decisions. Let the note span the whole grid. Keep native radios, the same IDs and the same selection logic. Use the middle column for either the tier switch or the list of subscriptions. The latter is plain text because pausing a plan belongs in Subscriptions.

The deck uses `repeat(3, minmax(0, 1fr))` with a 1rem column gap. At 23rem or less, split the credit and dollar values across lines. At 72rem the audience spans the row above the two other groups. At 48rem the groups stack. Keep two audience choices and three choices per other switch across the available width. Leave long notes free to wrap. Never clip a source warning to meet a height target.

## BlinkNeuron header and chrome

I checked the local index.html and src/styles/main.css files in Bifrost and Edda. Both already have myth buttons. Bifrost uses a hidden hint and script. Edda uses interestfor and popovertarget. The common contract below specifies the result so each can keep a working implementation.

| Element | Shared rule |
|---|---|
| Frame | `width: min(97.5rem, calc(100% - clamp(2rem, 5vw, 5rem)))` with auto inline margins. Set the top inset to 0.9rem and reduce it to 0.65rem at 48rem. |
| Masthead | Use the static sibling table in xreal/brand-blinkneuron.md. Keep blinkneuron · Kvasir · Bifrost · Edda in that order. Hide separators from assistive technology. Wrap the row. Use 0.95rem type, -0.03em tracking, 500 for links and 700 for aria-current. Place the 34 × 28 px theme button at the opposite edge. Keep local navigation in a separate row when space runs out. Apply bn.theme before paint and use system preference until a choice is saved. |
| Identity | Use `--bn-display: clamp(2rem, 4vw, 3.25rem)`, weight 700, line height 1.05 and -0.035em tracking for the service title only. Keep the question mark and version outside h1. Use 0.95rem/1.5 for the tagline, with 0.35rem above. Reduce it to 0.85rem at 48rem. Kvasir uses 1.45rem above and 1.7rem below the band. Let longer content set the height elsewhere. |
| Myth | Place a 1.65rem circular button beside the title with the accessible name “Why Kvasir?”, “Why Bifrost?” or “Why Edda?”. Link it to the tooltip with aria-describedby. Open on focus, hover and tap. Allow the pointer to enter the tooltip. Dismiss on Escape or loss of focus. Keep a visible focus ring. Use `min(46ch, calc(100vw - 3rem))` aligned with the title. Give the myth and its relation to the service in plain text. |
| What's new | Use a labelled native dialog. Set `--bn-news: min(36rem, calc(100vw - 2rem))`, max height min(80vh, 760px), 14px radius, 1px edge and 2px cyan top rule. Use a flex column. Put a small version line and h2 on the left and Close on the right. Set header padding to 1.1rem 1.2rem 0.6rem. Scroll only the body. Align Full changelog and Got it to the right above 1.1rem bottom padding with a 1px separator. Support Escape and restore focus. Disable entry motion when requested. |
| Art | Use a transparent illustration at the trailing edge. Preserve text contrast and keep artwork out of the accessibility tree and pointer handling. Hide at 60rem and in forced colors. Keep text and controls usable with no artwork. No automatic motion. |

The 36rem dialog replaces 42.5rem in Kvasir and gives the 32rem Bifrost and 34rem Edda dialogs more room for release notes. The tokens above are shared values. No runtime stylesheet, script or request crosses repositories.

## Art direction

The [original prism](assets/kvasir-hero-prism-dark.jpg) reads clearly at 1344 × 756. In a 124px band its central hexagon would shrink to about 43px. A full-width crop would cut the outer nodes. The prototype draws a 102-unit hexagon in an 840 × 152 inline SVG, with the original three paths, calibration marks and translucent facets. The long incoming lines fade into the page. The three output nodes follow the existing role colors. There is no separate image request, baked background or animation. The light theme uses the same geometry with its own tokens.

**Optional second pass for Nano Banana**

> Make two registered 1520 × 248 wide illustrations. Keep the lens centered at (1008, 124) with a 160px high faceted hexagon, a faint circular instrument scale and short grid marks. Converge three fine neutral rays from the left at (956, 124). Send violet, cyan and sky rays to (1432, 40), (1500, 124) and (1432, 208). Keep every endpoint visible. Fade the left edge smoothly. No text, numbers, logos, stars, shadows or frame. For dark use flat #0b0e14 ink, cool silver strokes and restrained highlights. For light use flat #fbfbfd paper, graphite strokes, transparent pale blue glass and deep violet, teal and blue endpoints. Keep exactly the same framing. Avoid white glow on paper.

Only replace the vector if both twins look better at 1280 and 1920. Target at most 40 KiB per compressed twin. Request only the active face, at low priority, above 60rem. Check explicit theme overrides against the opposite system preference.

## Paste into the sibling sessions

**Bifrost**

> Align the home masthead with EXP-04. Keep the static sibling links and bn.theme. Use space-between and wrap. Set .hero h1 to font-size:clamp(2rem,4vw,3.25rem), line-height:1.05, letter-spacing:-.035em and weight 700. Use .95rem/1.5 for the tagline with .35rem above. Keep the existing artwork in its own flexible band and hide it at 60rem and in forced colors. Keep the 1.65rem myth button, aria-describedby, hover, focus, tap and Escape. Set .news-dialog to width:min(36rem,calc(100vw - 2rem)), max-height:min(80vh,760px), border-radius:14px and a 2px cyan top rule. Keep Close at top right, scroll the body and align footer actions right.

**Edda**

> Align the archive masthead with EXP-04. Keep the static links and bn.theme, with the theme switch at the far edge. Set .archive-heading h1 to font-size:clamp(2rem,4vw,3.25rem), line-height:1.05, letter-spacing:-.035em and weight 700. Set the tagline to .95rem/1.5 with .35rem above. Keep the compact archive height. Retain the 1.65rem myth button and check focus, hover, tap and Escape without interestfor support. Set .news-dialog to width:min(36rem,calc(100vw - 2rem)), max-height:min(80vh,760px), border-radius:14px and a 2px cyan top rule. Use h2 for the dialog title, Close at top right, a scrolling body and right-aligned footer actions.

## First pass | Verification and handoff

The local `.venv/bin/pytest -q -rs` run passed 278 tests with two warnings. One optional check skipped because Bifrost v0.18 removed harness-compare.json. I separately checked the Copilot anchor and all mapped IDs against the 17 records with kind harness in its current src/data/harnesses.json, following src/data/index.ts. Update the optional test in a separate change.

`tools/x1-run` passed both suites on X1-255 with reduced motion. The expanded browser check covers both initial views, document overflow, keyboard dismissal of the myth and forced-color art suppression. These are fixture results. Extra warnings or longer live names can still move a pick down. Check the live data before release.

| Viewport | Organisation first pick bottom | Personal first pick bottom |
|---|---:|---:|
| 1920 × 1080 | 525 px | 548 px |
| 1280 × 800 | 565 px | 588 px |
| 390 × 844 | 774 px | 780 px |

Both themes gave the same bounds. No horizontal overflow occurred in the 12 initial views. The saved source fixture has no eligible subagent. Keep the existing empty state.

- Local review gallery with embedded screenshots — `/tmp/kvasir-exp04-review.html`.
- X1 results — `~/.tmp/x1-run/kvasir/20261214-162838-5b57b4/out/`. See screens.log for bounds and screens/ for PNG files.
- Initial views — `{verdict-first,personal-first}-{dark,light}-{1920x1080,1280x800,390x844}.png`. Run tools/x1-run again to regenerate them.
- No deployment or version change. Add the user-facing changelog and refresh asset version references at integration.
