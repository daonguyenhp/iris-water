# UX — Overflow Calibration Flow Designer

> **Task:** T-502 · **Surface:** dedicated route (multi-step ≥10s; no modal stack) · **Pattern:** Form wizard  
> **API:** `POST /api/vision/overflow/calibration` (body = SPEC Calibration JSON 1.0)  
> **Skills applied:** defaults, forms, labels, verbs, keyboard, surfaces

## Goal

Operator places geometry on a live/reference frame so the monitor can map waterline → `level_pct`. Fail-safe: incomplete or invalid geometry must never produce a silent “normal” calibration.

## Surface & chrome

| Choice | Rationale |
|---|---|
| Route `/overflow/calibrate?camera_id=…` | Multi-step, ≥10s → page, not slide-over/modal (`surfaces`) |
| Wizard chrome: steps 1–6 + progress | Destination of “Next step” is visible → `Continue` allowed only as step advance |
| Live canvas (full frame) + side panel | Geometry on image; fields/labels in panel |
| Primary footer | Always-enabled **Save calibration** on final step; earlier steps: **Next step** / **Go back** |

## Step flow (ordered)

Coordinates are normalized `[x, y] ∈ [0,1]` relative to `image_size`. Y grows downward (image space): overflow is above warn, warn above low.

| # | Step id | User action | Draft field(s) | CTA (verb-first) |
|---|---|---|---|---|
| 1 | `overflow_line` | Place 2 endpoints for overflow threshold line | `overflow_line: [[x1,y1],[x2,y2]]` | **Place overflow line** → **Next step** |
| 2 | `warn_line` | Place warn line (must sit between overflow & low by mean-y) | `warn_line` | **Place warn line** → **Next step** |
| 3 | `low_line` | Place low line | `low_line` | **Place low line** → **Next step** |
| 4 | `measurement_strips` | Draw ≥1 vertical strip ROI (polygon); set id / top_pct / bottom_pct | `measurement_strips[]` | **Add strip** · **Next step** |
| 5 | `floor_roi` | Optional polygon for wet-floor; or **Skip floor ROI** | `floor_roi` or `null` | **Draw floor ROI** / **Skip floor ROI** → **Next step** |
| 6 | `confirm` | Review overlay + meta; capture/confirm reference | full payload | **Save calibration** |

### Step details

**1–3 Lines.** Drag two handles on the canvas, or tap-tap (touch) / click-click. Horizontal bias suggested but not forced. Visible label above panel readout: “Overflow line”, “Warn line”, “Low line” (never placeholder-as-label). Helper: “Endpoints in image space; line spans the basin edge.”

**4 Strips.** At least one strip required (`missing_measurement_strips` otherwise). Default strip: rectangle along the staff/gauge region inferred from line mid-x (see Smart defaults). Fields: **Strip id**, **Top %**, **Bottom %** — visible labels; placeholders only for format (`strip-1`, `100`, `0`). Blur-first validation: `0 ≤ bottom_pct ≤ top_pct ≤ 100`.

**5 Floor ROI.** Optional. Default `null`. If drawn, ≥3 vertices polygon. CTA **Skip floor ROI** sets `floor_roi: null` and advances.

**6 Confirm.** Read-only summary of all geometry overlaid on the frame + editable meta:
- **Camera id** (visible label; required)
- **Image size** — auto from loaded frame (`width`/`height`); not blank
- **Reference image** — current freeze frame or upload; maps to `reference.image_path` (server may persist path after upload)
- `schema_version` fixed `"1.0"` (not user-editable)
- `reference.orb_descriptors_path` optional / regenerable — omit from UI unless advanced toggle

**Save calibration** always clickable (`forms`). On click with incomplete/invalid geometry: scroll/focus first error step; inline fix-led message (e.g. “Move warn line between overflow and low”). Never disable the button.

## Undo / draft

| Action | Behavior |
|---|---|
| **Undo last edit** | Ctrl/Cmd+Z or toolbar; pops last geometry mutation (point move, vertex add, strip add/delete, skip floor) |
| **Redo** | Ctrl/Cmd+Shift+Z |
| **Go back** | Previous wizard step; draft kept |
| **Discard draft** | Banner action; clears local draft; restores last saved server calib if any |
| Step-change + debounced input | Persist draft `draft:overflow-calib:{camera_id}` (sessionStorage + localStorage backup) per `defaults` |
| Successful POST | Clear draft |
| Restore banner | “Draft restored · Last edited {relative} · Discard draft” |

Destructive replace of an existing live calibration: confirm dialog naming entity — **Replace calibration for '{camera_id}'?** with buttons **Replace calibration** (destructive) and **Cancel** (default focus). Escape dismisses without save.

## Smart defaults

Rank: last saved calib for this `camera_id` > last draft > heuristic > blank (blank only if unknowable).

| Field | Default |
|---|---|
| `schema_version` | `"1.0"` |
| `camera_id` | Query param or last-used monitor camera |
| `image_size` | Natural size of the calibration frame |
| `overflow_line` | Horizontal line at y≈0.25, x 0.10→0.90 (SPEC example) if no prior |
| `warn_line` | Parallel at y≈0.38 (or mean of overflow/low when both exist) |
| `low_line` | Parallel at y≈0.82 |
| First strip ROI | Vertical band near line mid-x, y from overflow→low; `id: "strip-1"`, `top_pct: 100`, `bottom_pct: 0` |
| `floor_roi` | `null` (skip) |
| `reference.image_path` | Path/handle of freeze frame used during confirm |
| `orb_descriptors_path` | Omit; server regenerates |

Show inferred defaults as visible geometry on the canvas, not hidden pre-fill.

## Keyboard + touch

### Keyboard (`keyboard`)

- Tab / Shift+Tab: step chrome → canvas tools → panel fields → footer CTAs; visible `:focus-visible` ring (2px offset).
- Enter on canvas tool: commit current point / finish line (2 pts) or close polygon (strips/floor when ≥3 verts + Enter).
- Escape: cancel in-progress point placement; on confirm dialog, dismiss without replace.
- Arrow keys (when a handle focused): nudge 1 px-norm (~0.001); Shift+Arrow = coarser nudge.
- Delete / Backspace: remove selected vertex or selected strip.
- Ctrl/Cmd+Z / Shift+Z: undo / redo.
- No hover-only actions: every canvas tool has a toolbar button equivalent.

### Touch

- Tap to place points; drag handles to move.
- Pinch-zoom + pan on canvas (tool chrome stays docked).
- Hit targets ≥44×44 CSS px for handles and footer CTAs.
- Long-press handle → **Delete point** (also available via keyboard Delete when selected).

## Validation (client mirrors store)

Align with `parse_calibration` / SPEC — surface errors on blur or on **Save calibration**, clear on focus/first correction:

| Condition | Error code / copy lead |
|---|---|
| Missing/invalid line (≠2 pts in [0,1]) | Fix: “Place both endpoints on the frame.” |
| Zero vertical span overflow↔low | `invalid_geometry_zero_span` — “Separate overflow and low lines.” |
| Warn mean-y not between overflow and low | “Move warn line between overflow and low.” |
| No strips | `missing_measurement_strips` — “Add at least one measurement strip.” |
| Strip pct order | “Use 0 ≤ bottom % ≤ top % ≤ 100.” |
| Missing `camera_id` / `image_size` / reference image | Fix-led inline on confirm fields |
| Unsupported schema | Block save; show system message (should not occur in UI) |

Never map a validation failure to a “normal” / success state.

## POST body map → `POST /api/vision/overflow/calibration`

Wizard draft serializes 1:1 to SPEC Calibration JSON:

```json
{
  "schema_version": "1.0",
  "camera_id": "<from confirm>",
  "image_size": {"width": <frame>, "height": <frame>},
  "overflow_line": [[x,y],[x,y]],
  "warn_line": [[x,y],[x,y]],
  "low_line": [[x,y],[x,y]],
  "measurement_strips": [
    {"id": "strip-1", "roi": [[x,y],...], "top_pct": 100, "bottom_pct": 0}
  ],
  "floor_roi": null,
  "reference": {
    "image_path": "<server path after upload/freeze>",
    "orb_descriptors_path": null
  }
}
```

| UI step | JSON keys |
|---|---|
| 1 Overflow | `overflow_line` |
| 2 Warn | `warn_line` |
| 3 Low | `low_line` |
| 4 Strips | `measurement_strips` |
| 5 Floor | `floor_roi` (`null` if skipped) |
| 6 Confirm | `camera_id`, `image_size`, `reference`, `schema_version` + review all |

**Success (200):** `{ ok: true, calibration: {...} }` → clear draft; toast/inline “Saved calibration for {camera_id}”; navigate back to overflow monitor status.

**Failure (4xx):** `{ detail: { error, message } }` → keep draft; focus mapped step; show `message` (fix-led). Do not claim monitor is calibrated.

Related reads: `GET /api/vision/overflow/calibration?camera_id=` to seed edit mode; `GET /api/vision/overflow/overlay` after save for visual check.

## Microcopy checklist (verbs / labels)

- Buttons: **Next step**, **Go back**, **Add strip**, **Skip floor ROI**, **Undo last edit**, **Save calibration**, **Replace calibration**, **Discard draft**, **Cancel**
- Banned: OK, Submit, Proceed (except wizard **Next step** / **Continue** only if step name visible in chrome)
- Every numeric/text control has a visible associated label; placeholders are format-only

## Out of scope (this doc)

Implementation, ComfyUI/n8n, MQTT, product workflow editor. UI build is a later task; this file is the interaction contract only.
