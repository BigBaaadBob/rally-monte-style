# Support file (version 1)

A support file is a rally file (`docs/RALLY-FILE.md`) plus what is needed to diagnose a bad read without the device. It is read by people and by Claude. The app never loads the extra parts back: Load opens only the embedded rally and ignores the other entries. Behaviour is in DESIGN.md (Storage, Rally files); this file lists the entries and fields.

## Entries

- `rally.json` and `signs/…`: exactly what Save writes (`kind: "saved"`). The rally as it was at save.
- `support.json`: the diagnostics below.
- `pages/<id>.jpg`: page copies, as stored (JPEG 0.85, at most 2,000 px), never re-encoded. They are the copies the rally's bands or `imgCheck` refer to, and those the read log refers to (an old read's copy may be one no row uses any more).
- The file name comes from the app's existing file-name rule (the one the CSV and Save names use): `<date> <name> support` with each run of characters other than a letter, digit, `_`, `.`, or `-` replaced by `_`, then `.rally`, so `<date>_<name>_support.rally`. Entries are stored.

## `support.json`

UTF-8 JSON. `format` is `"rally-monte-style-support"` and `version` is an integer (1), separate from the rally file's version. Positions are fractions (0–1) unless a name says otherwise.

- `savedAt`: ISO time of the save. `build`: the app version string (`UTC timestamp-gitsha`). `userAgent`. `screen`: `{w, h, orientation}` at save (the device screen in CSS pixels; `orientation` is `screen.orientation.type`). `viewport`: `{w, h}`, the browser viewport at save (`innerWidth`, `innerHeight`). `dpr`: `devicePixelRatio` at save. `settings`: `{model, fmt, theme}`.
- `bands`: one record per row, in rally order, as stored at save: `{ri, band: {page, top, bottom, left, right, src, check, pageCheck}}` for a row with a band, `{ri, imgCheck: <page id>}` for a row read from a page but left with no band, or `{ri}` for neither. A row never has both.
- `pages`: each page copy id the rally or the log refers to: `{file, status, bytes}`. `status` is `included` (the file is in `pages/`), `omitted: size` (left out to keep the file under 50 MB; its log diagnostics are kept), or `not on device`.
- `log`: the read log, oldest first.

## The read log

One entry per Read or Re-read action, holding all of the action's pages, including pages that failed. The last 20 entries per rally are kept. An entry is written at read time by the build that ran the read.

Entry: `{at, build, model, screen: {w, h, orientation}, viewport: {w, h}, dpr, pages: [...]}`. `at` is an ISO time. `screen`, `viewport`, and `dpr` are as in the header, when the read ran.

Page record (`pages[i]`):

- `page`: the page's position (1-based) in the rally's photo list.
- `sent`: `{w, h, bytes}`, the image sent to the reader (pixels, JPEG bytes).
- `decode`: `{path, scale, turns, w, h}`. `path` names how the photo was decoded (the browser's own decode with the EXIF turn applied, then a canvas downscale to at most 2,000 px); `scale` is that downscale; `turns` is the pre-pass quarter turns applied before sending; `w`, `h` are the downscaled size before the turn.
- `rotation`: the reader's page `rotation` (clockwise degrees to upright).
- `reply`: the reader's rows as returned, every string, number, and boolean field of each (`row`, raw `y`, `ri`, `om`, `czt`, `cp`, `instr`, `info`, and any note). `null` when the read failed.
- `error`: `null`, or `{cause, status, message}`. `cause` is `no-key`, `network`, `key-rejected` (HTTP 401), `refused` (402 or 403), `api` (any other status), `cut-off` (the reply hit the token limit), or `other`. `status` is the HTTP status or `null`. `message` is the text the app showed.
- `copy`: `{id, w, h}`, the page copy this read stored (`id` names `pages/<id>.jpg`), or `null` (no rows, or it could not be stored). `copyStatus` (added when the file is written) is `included`, `omitted: size`, `not on device`, or `null`.
- `rows`: one record per row the reader returned: `{row, ri, src, reason, band, boxes}`. `src` is the band's source in that read (`rules`, `y`, `fallback`, `row`; `null` with no band). `reason` is one of the codes below (`null` only when the row has no band). `band` says whether a band was made. `boxes` are the sign boxes found for the row (fractions of the page copy; empty with no tags or none found).
- `analysis`: the page's band finding, below. `null` when it did not run.

### `reason` codes

One for each case of a band's `src` in DESIGN.md (Reading pages → Page images), including the two it lists as cases "the list does not name":

| `reason` | `src` | Case |
|---|---|---|
| `row-agrees` | `rules` | The band from `row`, with `y` agreeing. |
| `y-no-band` | `rules` | `y` fell in no row's band (flagged); the band is from `row`. |
| `row-kept` | `rules` | `y` fell in another band than `row` on a sound page; `row` decided (flagged). |
| `shared` | `rules` | Two or more rows' `y` fall in the same band (all flagged); the row agreed. |
| `y-decides` | `y` | `y` fell in another band than `row` on a page in doubt; `y` decided (flagged). |
| `fallback` | `fallback` | Too few rules, or neither `row` nor `y` names a band: centred on `y` (flagged). |
| `row-only` | `row` | `y` missing or invalid: built from `row` alone (not flagged). |
| `row-sideways` | `row` | The page was sideways (`rotation` 90 or 270): built from `row` alone (flagged). |
| `y-no-row` | `rules` | `y` fell in a row band but `row` is missing or invalid: the band is from `y`; not flagged by this case. |
| `row-no-band` | `rules` | `row` is valid but names no band (past the rules found) and `y` fell in a row band: the band is from `y`; flagged. |

### `analysis`

- `pass1`, `pass2`: band finding runs on the page as sent (pass 1, after the reader's turn), then again on the perspective-corrected table (pass 2). `pass2` is `"not run"` when no frame was found or no correction was made, never 0. Each pass has:
  - `raw`: `{cols, rows}`, the rules found before `gridOf` kept any (`rulesOf`).
  - `rejEdge`: `{H, V}`, positions of strokes the line test rejected (a rule must be darker than the paper on both sides, which rejects page edges, background, and shadow edges); `rejStreak`: positions (x) of column rule candidates rejected for low contrast (scanner streaks).
  - `grid`: `{cols, rows, out}`, the rules `gridOf` kept: column rules, row rules, and the box lines outside the table's body (`Hout`). The row rule count in CLAUDE.md's Rule counts is `rows` plus `out`. `ok` says whether a frame was found.
  - `diag`: `gridOf`'s `pitch1`, `pitch` (row pitch, pixels), `notSnapped` (`top` and/or `bottom` limits no column rule majority set), `votes` (`{top, bottom}`: `{votes, next, of}`, the interior column rules covering the limit, the next-best candidate's count, and how many interior rules voted), `reruns` (`{trigger, changed}`), and `margins`: `cols[].short` (each column rule's shortfall at its top and bottom end, in row pitches), `rows[]` (`width`: the row rule's width fraction minus 0.80; `gaps`: its gap at each Instruction cell rule, in column widths; `cross`: the margin of the crossing test), and `out` (each box line's `y` and `width`).
  - `hout`: the y position of each box line (`grid.out` of them).
- `corrected`: whether the perspective correction ran. `useRules`: whether rules were used (a frame with at least three row rules). `head`: the headings band index used; `headFound`: the one `gridOf` found (they differ when the page cross-check moved it, with `pageCheck` true).
- `sound`: whether the page was sound (DESIGN rule 9). `disagree`: `[{row, y}]`, rows whose `y` fell outside their `row`'s band.
- `instruction`: `{left, right}`, the Instruction cell's left and right column rules (x at the window's mid height); `null` with fewer than three column rules.
- `reasons`: the `reason` of each row, in the order the reader returned them.

Positions in `analysis` are fractions of the window the pass looked at: pass 1 the image as sent after the reader's turn, pass 2 the corrected table with its margin.

## Never included

The API key, request headers, and anything from localStorage other than the open rally and the three settings. The log keeps only the fields above.
