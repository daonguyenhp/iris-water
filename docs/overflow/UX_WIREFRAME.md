# Overflow UX Wireframe (T-501)

> Design-only. No HTML/CSS/JS in this task. Implementation must mirror foam/debris panel patterns and use `overflow-` id/class prefixes exclusively.

## Locked page pattern

**Pattern 4 — Dashboard / Overview** (panel section inside existing `tab-view-overview`).

Rationale: the operator’s one job on Overview is a fixed glance at basin health, then act elsewhere. Overflow is a read-mostly telemetry + SOP panel beside foam/debris — not a new route, not Settings as a page, not Analytics with filters.

- **Host:** Overview left/right columns (`soft-card` / `sop-pane` vocabulary already used by foam).
- **Not:** Pattern 5 Settings page (thresholds live in a compact settings *block* inside the panel), Pattern 9 Analytics (no date-range drill), Pattern 1 List (events are a supporting feed, not the page).

## Visual constraints (skills)

- Match existing WWTP enterprise chrome: `soft-card`, bullet/ruler strip, matrix cells, bilingual `<span class="vi">` / `<span class="en">`.
- Anti-slop: no glass blur, no cartoon empty mascot, no rainbow CTA, no decorative pill clusters.
- Empty state stays *inside* the panel frame (skeleton preserved).

## Block inventory (`overflow-` prefix)

| Block | Prefix examples | Role |
|---|---|---|
| Status card | `#overflow-status-card`, `#overflow-state-chip` | Latest status + level_pct + confidence |
| Gauge | `#overflow-gauge`, `#overflow-ruler-fill` | Vertical/horizontal level vs warn/overflow setpoints |
| Trend | `#overflow-trend`, `#overflow-rate-txt` | Short rate spark / pp·min reading |
| Calibration | `#overflow-calib-panel`, `#btn-overflow-draw-lines` | Draw/edit waterline strips; health |
| Events | `#overflow-events-list`, `#overflow-empty-events` | Recent `water_level` events (supporting) |
| Settings | `#overflow-settings`, `#overflow-monitor-enabled` | Enable monitor, log events, thresholds (compact) |

## Mermaid wireframe

```mermaid
flowchart TB
  subgraph OV["Overview · Dashboard panel section"]
    direction TB
    HEAD["overflow-panel-title<br/>VI: Mực nước / Tràn bể · EN: Water level / Overflow"]

    subgraph EMPTY["First-use empty · inside panel frame"]
      EH["overflow-empty-hint"]
      ET["Headline VI: Chưa có vạch mực nước<br/>EN: No water-level marks yet"]
      ES["One sentence: calibrate once per camera so level % is meaningful"]
      CTA["Primary CTA<br/>VI: Vẽ vạch mực nước để bắt đầu<br/>EN: Draw water-level marks to start"]
      EH --> ET --> ES --> CTA
    end

    subgraph LIVE["Populated layout"]
      direction LR
      subgraph LEFT["Primary glance"]
        SC["overflow-status-card<br/>state-chip · level_pct · confidence · latency"]
        GG["overflow-gauge<br/>ruler + warn/overflow setpoints"]
        TR["overflow-trend<br/>rate pp/min · mini spark optional"]
        SC --> GG --> TR
      end
      subgraph RIGHT["Support + config"]
        CAL["overflow-calib-panel<br/>draw / edit lines · calib health"]
        EV["overflow-events-list<br/>recent water_level · evidence thumb"]
        SET["overflow-settings<br/>monitor on · log on · thresholds"]
        CAL --> EV --> SET
      end
    end

    HEAD --> EMPTY
    HEAD --> LIVE
  end

  CTA -.->|"after save calib"| LIVE
```

## Empty state (first-use)

Keep the Overview shell and overflow panel chrome. Inside `#overflow-status-card` / gauge region:

1. **Headline (VI):** Chưa có vạch mực nước  
   **Headline (EN):** No water-level marks yet
2. **Support:** One sentence — calibration makes % and alarms trustworthy for this camera.
3. **Primary CTA (locked copy):**  
   - **VI:** `Vẽ vạch mực nước để bắt đầu`  
   - **EN:** `Draw water-level marks to start`
4. No cartoon illustration; optional monochrome line icon only.

Fault empties (`calibration_lost`, `unknown`) reuse the same frame with status chip + recovery CTA (re-draw / re-check reference) — never show “normal”.

## Bilingual note (VI / EN)

All operator-facing strings ship dual nodes like foam:

```html
<span class="vi">…</span><span class="en">…</span>
```

Locale toggle already on the shell; overflow must not invent a second i18n path. Numeric telemetry (`level_pct`, `rate`, latency ms) stays locale-neutral with `tabular-nums`. Status enum labels map VI/EN pairs (e.g. `warn` → Chú ý / Warn; `alarm_overflow` → Báo động tràn / Overflow alarm; `unknown` → Không xác định / Unknown).

## Placement hint (for later implementers)

Prefer a dedicated `section.soft-card` (or matrix cell + SOP sibling) with ids under `overflow-*`, adjacent to foam bullet strip / debris matrix — do not overwrite foam/debris ids. Read-only glance first; calib draw and settings toggles are the only writes from this panel.
