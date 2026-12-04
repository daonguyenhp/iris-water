# T-102 — Public datasets for out-of-basin water

Researched 2026-12-04 from public dataset pages and repository READMEs. Scope: flood,
water-level gauge, wet-floor, and puddle imagery useful for detecting water on WWTP
walkways. No dataset was downloaded.

## Screening rule

- **KEEP**: license is explicit and the camera/domain or annotation can help this task.
- **KEEP-SUPPLEMENTAL**: usable license, but domain shift or label dilution prevents it
  from being a primary evaluation set.
- **DROP**: license is not explicit on the source page, or the viewpoint/domain is too
  far from a fixed walkway camera. An "open source dataset" citation is not treated as
  a license.

## Candidates

| Source | Dataset and URL | License | Size / labels | Domain fit for out-of-basin walkway water | Decision |
|---|---|---|---|---|---|
| Kaggle | [Dataset of Stagnant Water and Wet Surface](https://www.kaggle.com/datasets/meraxes10/stagnantwaterdata) ([canonical record](https://data.mendeley.com/datasets/y6zyrnxbfm/4)) | CC BY 4.0 (canonical paper/record) | 1,976 RGB images, 256×256; YOLO annotations for `water` and `wet surface`; indoor/outdoor, top/side views | **High**: real puddles/wet surfaces, including muddy, dark, shiny, and reflective water. Mobile viewpoints differ from a fixed CCTV camera, but the visual target is direct. | **KEEP — primary shortlist.** Best real-image puddle/wet-floor seed; preserve attribution and split by capture sequence/location if metadata permits. |
| GitHub / USGS | [FloodCam](https://github.com/kalpshah18/FloodCam) | USGS images/data are US Government works, public domain; repository documents provenance | ~8,450 downloadable frames (~2 GB) from 5 used cameras; ~9,850 gauge-label rows over 6 cameras; 68-frame sample committed | **High for level gauge**, medium for walkway water: real fixed cameras, day/night/rain/glare, staff plates, synchronized official gauge height. Scenes are streams/overland-flow sites rather than WWTP basins. | **KEEP — primary gauge shortlist.** Strongest source for testing fixed-camera level measurement and calibration health; not a puddle benchmark. |
| Kaggle | [Ensuring Reliable Water Level Measurement](https://www.kaggle.com/datasets/caetanoranieri/ensuring-reliable-water-level-measurement) | **Not stated** on Kaggle page | 28 images plus synchronized pressure-transducer/ruler labels; 84.77 MB; front and diagonal views of a barcode panel in a laboratory tank | **High geometry fit**: direct calibrated level regression with two viewpoints, but tiny and laboratory-only. | **DROP pending license clarification.** Reconsider as a calibration smoke-test set if the authors publish explicit reuse terms. |
| Kaggle | [RiverSense: Images & Water-Level Annotation](https://www.kaggle.com/datasets/otavio12/riversense-so-carlos-images-and-water-level) | Unknown (explicitly shown by Kaggle) | 312 fixed-camera images at 180–200 s intervals; day/night during heavy rain; visual level marks | **Medium-high**: fixed camera and rising water with a reference, but one river scene and temporally correlated frames. | **DROP.** Rights are unknown; also unsuitable as an independent random image split. |
| Roboflow Universe | [Water Puddles](https://universe.roboflow.com/projet-industrie/water-puddles-du0za) | **Not stated** on project page | 708 source images shown; instance segmentation, one `flaque` class. Version 3 has 1,207 generated samples after augmentation | **High**: explicitly concrete/stone-floor puddles with masks, very close to walkway water. | **DROP pending license clarification.** Excellent technical fit, but “Open Source Dataset” in the citation is not a specific grant of rights; do not count augmented samples as independent originals. |
| Roboflow Universe | [Puddle Segmentation](https://universe.roboflow.com/waseda-university-ddofx/puddle-segmentation-9pyqr) | **Not stated** on project page | ~1.4k images; instance masks; one `Puddle` class; 6 versions | **High** target fit, but provenance, capture conditions, and source-image count are undocumented. | **DROP.** No explicit license or provenance on the page. |
| Roboflow Universe | [Wet Floor Detection - V1](https://universe.roboflow.com/priyanshu-jha-rnpw3/wet-floor-detection-v1-qdnta) | **Not stated** on project page | 214 images; one puddle class; object detection; 2 versions | **High** semantic fit but small, box labels are weaker than masks for floor coverage, and the page has no dataset description. | **DROP.** Missing license and provenance. |
| Roboflow Universe | [Guardrail And Flod](https://universe.roboflow.com/guardrail-and-flood/guardrail-and-flod) | Public Domain (displayed by Roboflow) | 574 images total across 43 mixed toll-road/guardrail classes, including puddle/flood-related imported classes; exact water subset not stated | **Medium-low**: real road puddles may provide hard outdoor examples, but water labels are diluted among many unrelated classes and imported-version class names. | **KEEP-SUPPLEMENTAL.** License is clear; inspect class counts/provenance before any later selective download. Do not use the full set as a headline benchmark. |
| GitHub | [Mila Simulated Floods](https://github.com/cc-ai/mila-simulated-floods) | CC BY 4.0 | 19,800 simulated viewpoints per high/low release; 1200×900 before/after RGB, flood masks, depth, semantic masks, camera JSON and water level | **Medium**: 1.5 m ground-level views include roads/sidewalks and exact masks, but Unity appearance and broad inundation differ from real industrial puddles. | **KEEP-SUPPLEMENTAL.** Useful for pretraining/geometry experiments and synthetic negatives, never for final real-world accuracy claims. |
| GitHub | [FloodNet](https://github.com/BinaLab/FloodNet-Supervised_v1.0) | CDLA-Permissive 1.0 | 2,343 high-resolution Hurricane Harvey UAS images; semantic classes include flooded/non-flooded roads and water | **Low**: useful water masks, but aerial post-disaster imagery is far from fixed low-angle walkway CCTV. | **DROP for MVP.** License is usable, but viewpoint and flood scale create excessive domain shift. |
| Kaggle | [Louisiana Flood 2016](https://www.kaggle.com/datasets/rahultp97/louisiana-flood-2016) | CC0 / Public Domain | Version 4: 98.31 MB; before/after/during-flood satellite tiles with normal/flooded labels | **Very low**: overhead satellite classification cannot teach local puddle boundaries or gauge level. | **DROP.** Clear license, wrong spatial scale and viewpoint. |

## Recommended order

1. **Stagnant Water and Wet Surface** — first real puddle/wet-floor candidate.
2. **FloodCam / USGS** — first real fixed-camera gauge candidate.
3. **Mila Simulated Floods** — licensed mask/depth supplement only.
4. **Guardrail And Flod** — inspect water-class counts and provenance before deciding
   whether its small relevant subset is worth using.

Before any later download, re-check the live license record, preserve attribution files,
and verify that train/validation/test splits do not leak augmented copies or adjacent
frames. Roboflow candidates without a displayed license remain excluded even if the UI
allows export.
