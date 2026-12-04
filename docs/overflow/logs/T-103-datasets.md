# T-103 — WWTP background-image research

Date: 2026-12-04 (UTC+7)

## Scope and method

Goal: find lawful, real wastewater-treatment tank / aeration-basin imagery for
algorithm-test backgrounds, with useful variation in viewpoint, illumination,
surface aeration and foam. This task only inventories and links material: no
images were downloaded, altered, scraped behind a login, or used to synthesize
foam/debris.

## Already-local assets

### Overflow worktree

| Path | Observed content | Fitness / caveat |
|---|---|---|
| `datasets/foam/samples/be_1.png` | 600×400 real outdoor rectangular aeration basin, oblique/high viewpoint, strong white foam patches and visible rails | Best immediately usable local background. Blue frame appears baked into the image; provenance/license is not recorded locally, so keep internal until cleared. |
| `datasets/foam/samples/synthetic_foam.jpg` | 640×480 flat green synthetic scene with three white ellipses | Unit-test fixture only; not a real WWTP background and must not be represented as one. |
| `data/videos/Video Project 2.mp4` | Existing configured sample video | Referenced by `configs/camera.yaml` and the UI. Content, dimensions and duration were not verified in this task because `ffprobe` is unavailable; review frames and provenance before treating it as WWTP data. |

The worktree also contains `app_icon.png` and three frontend icon/logo PNGs;
these are UI assets, not algorithm backgrounds.

### Primary repo: `Project-monitoring-model`

The primary repo contains the same named sample video and two foam samples
listed above, plus these runtime outputs:

| Path | Observed content | Fitness / caveat |
|---|---|---|
| `data/foam/overlays/live_latest_foam.jpg` | 1024×576 indoor webcam/person frame with model text and debris boxes | Not a WWTP background; generated overlay and likely personal data. Exclude from datasets. |
| `data/debris/overlays/live_latest_debris.jpg` | 320×240 gray test/runtime frame with ROI, box and status text | Not demonstrably a WWTP tank; generated overlay. Exclude from background corpus. |

No other image/video extensions (`jpg`, `jpeg`, `png`, `webp`, `bmp`, `gif`,
`tif`, `tiff`, `mp4`, `avi`, `mov`, `mkv`, `webm`) were found under the two
requested roots. The worktree and primary repo copies may be duplicates; hashes
were not computed.

## External candidates

Prefer the original-file link on each Wikimedia file page, and retain the page,
author, license, download date, and unmodified filename in a manifest.

1. **Berlin Ruhleben conventional activated-sludge line** — real outdoor
   rectangular basins; useful wide/high-angle context and repeated lanes.
   3264×2448, Susanne Ott, **CC0 1.0**.
   [File page](https://commons.wikimedia.org/wiki/File:Kl%C3%A4rwerkRuhleben_Belebungsbecken.jpg)
2. **Aerated wastewater pool, Bantar Gebang, Jakarta** — real aerated pool in a
   different climate/site; useful for turbulent surface and another viewpoint.
   3072×2304, 22Kartika, dual-license choices shown on the file page including
   attribution/share-alike terms; record the exact selected license at download.
   [File page](https://commons.wikimedia.org/wiki/File:Aerated_pool_for_waste_water_treatment.JPG)
3. **Dresden Kaditz aeration tank** — real WWTP basin, useful alternate plant
   geometry/viewpoint. 4000×3000, SuSanA Secretariat, **CC BY 2.0** (license
   verified by Wikimedia's Flickr reviewer).
   [File page](https://commons.wikimedia.org/wiki/File:Belebungsbecken_-_aeration_tank_(12359229313).jpg)
4. **Activated-sludge aeration tank near Adelaide** — close view of fine-bubble
   aeration; useful for aerated/white-texture negatives versus true stable foam.
   339×255, Marcos von Sperling, attribution/share-alike license on the file
   page; low resolution limits production use.
   [File page](https://commons.wikimedia.org/wiki/File:Aeration_tank_of_activated_sludge_sewage_treatment_plant_near_Adelaide.jpg)
5. **Newtown Creek secondary-treatment aeration tanks (NARA/EPA)** — outdoor,
   multi-tank historical scene and different camera angle. 3000×2040,
   Alexander Hope / U.S. EPA, **public domain**.
   [Commons category entry](https://commons.wikimedia.org/wiki/Category:Aeration)
6. **Back River WWTP “Aerating Sewage” (NARA/EPA)** — portrait-oriented
   outdoor process view, useful viewpoint variation. 2020×3000, U.S. federal
   record, **public domain**.
   [Commons category entry](https://commons.wikimedia.org/wiki/Category:Aeration)
7. **Surface aerator at work** — real mechanical aeration with spray/white
   turbulence; useful hard negative for foam segmentation. 3888×2592, Trlabarge,
   **CC BY-SA 3.0**.
   [File page](https://commons.wikimedia.org/wiki/File:Surface_Aerator.jpg)

For broader manual selection, Wikimedia Commons lists 70 files in
[Wastewater treatment plants](https://commons.wikimedia.org/wiki/Category:Wastewater_treatment_plants)
and wastewater-relevant entries in
[Aeration](https://commons.wikimedia.org/wiki/Category:Aeration). Verify each
file's own license; category membership does not imply one common license.

## Dataset leads not approved for ingestion

- The paper [A Multi-View Image Feature Fusion Network Applied in Analysis of
  Aeration Velocity for WWTP](https://doi.org/10.3390/w14030345) describes
  5,000 top-view plus 5,000 side-view laboratory aeration images across ten flow
  rates, but the publication does not establish a public image download/license.
- Roboflow Universe's
  [Wastewater structure detection](https://universe.roboflow.com/agua/wastewater-structure-detection)
  previews about 1.4k images, but no license is stated on the discovered page.
  Do not ingest without written license terms.
- `peijinwang/Sewage-Treatment-Plant-Dataset` uses Google Earth remote-sensing
  imagery and is not suitable as close tank-surface background material; the
  discovered repository also says the dataset “will be available.”

## Recommended test-background set

Start with candidates 1–7 plus cleared local `be_1.png`. During manual download,
tag each original (without editing it) for `viewpoint` (`top`, `oblique`,
`side`), `light` (`direct_sun`, `shade`, `overcast`, `unknown`), `surface`
(`calm`, `bubbles`, `stable_foam`, `spray`) and `license`. The web metadata does
not reliably prove sun versus shade or foam severity, so visual QA is required
before claiming balanced coverage. Keep originals immutable and derive test
crops separately with attribution metadata.
