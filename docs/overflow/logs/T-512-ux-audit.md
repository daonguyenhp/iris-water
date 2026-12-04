# UX audit — T-512 (overflow-* only)

Scope: `frontend/index.html` / `styles.css` / `app.js` overflow- blocks + `docs/overflow/UX_WIREFRAME.md`  
Profile: missing — catalog defaults (WCAG 2.1 AA, utilitarian)  
Install root: user agents skills (`ux-audit`, `web-design-guidelines`, `anti-slop`, `no-ai-slop`, `labels`, `verbs`, `empty-states`)  
Pattern: Dashboard / Overview panel (wireframe locked)

## Hard gate

| # | Result | Evidence |
|---|--------|----------|
| 1 Anti-aesthetic | pass | No glass blur / rainbow CTA / cartoon empty in overflow- |
| 2 Modal vs slide-over | pass | Calib = page-surface route; replace confirm is named destructive dialog |
| 3 Inline rename 0-shift | n/a | No single-field rename |
| 4 Destructive confirm | pass | Replace calibration dialog names entity + verb |
| 5 Verb-first copy | pass (after check) | CTAs verb-led; wizard `Next step` allowed; no OK/Submit/Proceed |
| 6 Blur validation | n/a | Thresholds read-only; strip fields use change handlers |
| 7 Motion / reduced-motion | unproven | `transition: height` on fill — residual, not fixed this pass |
| 8 Page pattern | pass | Pattern 4 panel in Overview |
| 9 Overflow-x @375 | pass (fixed) | Labels were `left:100%` outside clipped track → horizontal leak / invisible; now inside track + panel `overflow-x:hidden` |
| 10 Visual finish | unproven | No browser screenshots this turn |

## Targeted findings → fixes

| Area | Severity | Finding | Fix |
|------|----------|---------|-----|
| overflow-x / gauge | serious | Mark `%` labels outside `.overflow-ruler-track` while track `overflow:hidden` → clipped or page overflow | Labels positioned inside track (`right:2px`); ellipsis; dropped duplicate MQ |
| contrast | serious | Status chip used token hue on tinted `*-bg` (warn ~fail AA) | Darker ink on chip (`#047857` / `#92400e` / `#b91c1c`); unknown → `text-primary` |
| contrast | serious | Block heads / empty / mark labels used `--text-muted` | Heads → `--text-secondary`; mark labels → `--text-primary`; empty title primary / support secondary |
| contrast | serious | `.overflow-btn-destructive` lacked explicit white text | `color:#fff` |
| empty state | serious | Events empty = one muted sentence, no headline | Title + value sentence; frame preserved |
| labels | serious | Wizard strip/camera fields EN-only; file input missing `name` | VI/EN `<label>`; `name`/`autocomplete`/`inputmode` on dynamic inputs; still input `name` |
| verbs | ok | Empty CTA + calib buttons already verb-first per wireframe | No change |
| first-use empty | ok | Matches UX_WIREFRAME headline / support / Draw CTA | No change |

## Domain skills (overflow scope)

| Skill | Score | Note |
|-------|-------|------|
| anti-slop / no-ai-slop | pass | No glass/rainbow/cartoon; Inter in global font stack is pre-existing shell (out of scope) |
| labels | pass (fixed) | Visible bound labels on overflow inputs |
| verbs | pass | Verb-first CTAs |
| empty-states | pass* | First-use OK; events empty now titled + explained (*no separate CTA — supporting feed; primary CTA remains calib) |
| web-design-guidelines | pass (partial) | Labels/name/contrast/overflow addressed; reduced-motion residual |
| colour-palette / typography / viewports | unproven | No screenshots |

## Fixes applied

- `frontend/styles.css` — chip AA ink, mark labels inside track, block-head/empty contrast, destructive text
- `frontend/index.html` — structured `#overflow-empty-events`; still input `name`
- `frontend/app.js` — bilingual strip/camera labels + input attrs

## Unproven / residual

- Gate 10 + colour 60-30-10: no 375/1280 screenshots
- `prefers-reduced-motion` for ruler `height` transition
- Events empty has no dedicated CTA (supporting feed; avoids duplicate calib CTA)
- Global shell Inter / non-overflow chrome untouched by design

## Verify

- `node --check frontend/app.js` — PASS
