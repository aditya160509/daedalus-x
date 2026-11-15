# FORGE rule recount: India NF 2025-26 (2026-11-15)

The rulebook `rulebooks/stem-racing-india-nf-2025-26.yaml` was checked clause by clause against the
text of the Technical Regulations PDF (58 pages, sha256 in the YAML header) and the Competition
Regulations PDF. The PDFs stay git-ignored under `data/reference/rules/india_nf_2025_26/`.

## Method

Text was extracted per page with PyMuPDF. Every clause heading from Article T3 to Article T10 was
listed with its page, its `[CLASS | Penalty]` bracket and the bracket of its parent clause, then
compared with each YAML entry by id, class and penalty. The proportional list in T2.5.2 and the
rectification list in C4.5 were compared as sets.

## Result

| Check | Regulation text | YAML | Match |
|---|---|---|---|
| Entries | 77 penalised leaf clauses in T3 to T10 | 80 | yes, see below |
| Classes | General, Safety, Performance per clause | 38 / 11 / 31 | yes, all 78 clause entries |
| Proportional penalties (T2.5.2) | T3.4, T3.5, T3.6, T3.7, T5.2, T5.6, T7.2, T7.3, T7.4, T7.5, T7.11, T8.6.1-3, T9.5.1-4 | 21 entries marked `PP` | yes |
| Rectifiable at half penalty (C4.5) | T3.2, T4.4.4, T4.4.5, T5.1, T5.3, T5.4, T5.5, T5.6, T6.1, T6.2, T6.3, T7.13 | 12 entries with `rectify: true` | yes |

How 77 clauses become 80 entries:

- T7.5 (wheel diameter) is one clause but is entered twice, `T7.5-F` and `T7.5-R`, because CAD gives
  one rolling radius per axle. That makes 78.
- The two "important regulations" notes under T2.7.1 (main body length 205.0 mm and minimum
  thickness 3.5 mm) are entered as `T2.7.1-L` and `T2.7.1-T`. The text states no penalty for them.
  That makes 80.

Clauses folded into their parent on purpose:

- T3.2.1 and T3.2.2 describe when safe construction is inspected; the penalty sits on T3.2.
- T3.9.1 and T3.9.2 describe submitted and introduced spare components; the entry is T3.9 at
  5 points per component.

The earlier plan note said "79 entries". The file has held 80 since T9.4.1 was split out; nothing
was missing.

## Added in this pass

- `count` on the wheel and axle rules: 2 for a front or rear wheel entry (T7.4.1, T7.4.2, T7.5-F,
  T7.5-R), 4 for a whole-car wheel rule (T7.6, T7.7, T7.8, T7.10, T7.13), 1 for the per-axle gap
  rules (T7.2.1, T7.2.2).
- `one_wheel_general: true` on T7.4 and T7.5. The text says that if only one wheel on an axle is
  outside the limit, the points penalty stands but the rule is reclassified as General.

## Points that still need the organisers

- T2.5.1 says penalties apply "once, per infringement, per car". FORGE charges a CAD failure on both
  cars because both share one geometry (T3.1.4).
- "Each" and "per component" penalties (T3.2, T3.9, T7.12, T8.2) have no fixed count. FORGE charges
  one and labels the total as a minimum.
- C4.4 starts specification judging from 100 points. The text does not say whether deductions stop
  at zero; FORGE floors the points kept at zero and says so.
- T5.6 is a Performance rule in the Technical Regulations and is also on the C4.5 rectification
  list. FORGE keeps both: Performance class, half penalty if fixed.
- T2.7.2 names gauges and vernier calipers but states no accuracy. The guard band is a declared
  estimate (default 0.1 mm), not a regulation value.
