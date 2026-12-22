# EXP-05 | Answer first

2026-12-22 · Kvasir v2.39 `f8e1aa2` · Prototype on `exp/exp-05-answer-first` · Approved, shipped as v2.40

Private preview with live data: `https://lab.prawdzik.eu/dev/kvasir/exp-05/`. Build it with
`tools/build-preview publish/exp-05`.

## Proposal

1. **One sentence answers the page.** `answerText` groups the roles by exact variant and names the
   effort on every model. The three roles stay.
2. **What changed is under the answer.** `lastSwitch` reads the verdict log at the selected tier
   and patience. It replaces the fold in Budget.
3. **One variant in both loop roles is one card.** On the live board this is 7 of 9 plans. The card
   keeps both role names, both task lists and both scores.
4. **The reasons and the property sheet fold.** The cards open and close together. Caveats stay
   visible.
5. **The selected point is read beside the chart.** It is a side column from 72 rem, a block below
   the chart on a tablet and a sheet on a phone. The column is always there, so a click never
   resizes the chart.
6. **One look per kind of control.** Selection is neutral. Cyan, violet and sky keep their meaning.
   Variant lines have three colours of their own. In All models violet marks a time over the limit.
7. **Sources and the optional product counts move to the footer.**

## Measured with live data

Top of the chart, in CSS pixels from the top of the page, default view.

| Viewport | v2.38 | Prototype |
|---|---|---|
| 1440 × 900 | 1875 | 1324 |
| 390 × 844 | 4154 | 2459 |

## Known at the merge

- The phone contract changed: the first screen must hold the answer, not the first card.
- The product-counts question is less visible in the footer. Fewer visitors will answer it.
- The first version of `lastSwitch` read one record, so it left out a role that moved earlier on the
  same day. It now compares the whole day.
