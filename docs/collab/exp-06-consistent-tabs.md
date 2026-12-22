# EXP-06 | Consistent tabs

2026-12-22 · Kvasir v2.40 `d955db5` · Prototype on `exp/exp-06-consistent-tabs` · Not deployed

Private preview with live data: `https://lab.prawdzik.eu/dev/kvasir/exp-06/`. Build it with
`tools/build-preview publish/exp-06`.

## Owner's points

1. A model named in Budget or Coding agents had no link to its card. Now the name is the link in
   every table. The role cards show "Model card" again: v2.40 had it inside the fold.
2. Method was eight paragraphs without a heading. Now it is six rules, each in a sentence, with the
   whole rule in a fold and the key numbers in a strip.
3. The colour key was out of date. It left out sky blue and amber, and the roles that violet and
   cyan mark. It now has all the colours that the page uses.
4. Text above the tables had different widths, from 640 to 800 px, and text under them ran the full
   1353 px. All tabs now use the same two columns above and titled notes below.

## Found on the way

- In the light theme cyan text had a contrast of 2.3 to 2.7, and amber 3.5. Text now has its own
  shades, at least 4.5 in both themes.
- The model name and effort had two spellings. There is one now.
- At Any pace, Budget said that a variant "longer than any per task" cannot take a loop role.
- On a phone the model column of All models covered most of the table.

## Before a merge

- Add the 2.41 changelog entry and set the asset version.
