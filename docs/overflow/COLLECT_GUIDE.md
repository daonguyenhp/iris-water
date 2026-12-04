# Water-Level Clip Collection Guide / Hướng dẫn quay mức nước

## 1. Prepare / Chuẩn bị
- Use a model basin or real tank where the water level can be changed safely and measured.
- Fix a ruler or high-contrast level marks vertically inside/next to the tank. Show centimetre values; keep the zero point fixed and record where it is.
- Clean the lens and ruler. Keep people, pumps, and cables from blocking the measured waterline.
- Do not enter, lean over, or alter an operating tank unless the site procedure allows it.

## 2. Camera setup / Đặt camera
- Mount the camera rigidly; do not hand-hold, zoom, or move it during a clip.
- Prefer a near-side view with the optical axis approximately perpendicular to the ruler/tank wall. A slight downward angle is acceptable, but avoid a steep top-down view.
- Keep the ruler/marks, waterline, and enough fixed tank edges visible in every frame. The waterline should cross the central image area, not only an edge.
- Record the camera/tank ID and resolution. If the camera position changes, treat later clips as a new setup.

## 3. Record each clip / Quay từng clip
1. Start with a steady level for 3–5 seconds.
2. Raise or lower the level at a controlled rate while the ruler remains readable.
3. Include at least two known levels and pause 3–5 seconds at each one.
4. Record the true ruler level and matching video time in the log sheet below. Use several checkpoints, not only start/end.
5. Keep clips short enough to label reliably (about 20–90 seconds); retain original frame rate and resolution.

Capture both rising and falling water. Include normal, warning, and near-overflow levels where safe. Do not create a real overflow only for data collection.

## 4. Conditions / Điều kiện ánh sáng
- Collect separate clips in direct sun, shade/overcast, and glare/reflection when available.
- For glare, keep the ruler readable; do not deliberately point the camera into the sun.
- If safe and possible, add rain/wet-lens and night/artificial-light clips. Label these conditions; never simulate rain around unsafe electrical equipment.
- Record unusual conditions such as ripples, pump vibration, condensation, partial ruler occlusion, or abrupt exposure changes. Do not label an unreadable level as ground truth.

Suggested condition codes: `sun`, `shade`, `glare`, `rain`, `night`, optionally with direction such as `sun_rise` or `night_fall`.

## 5. File naming / Đặt tên
Use exactly:

`level_<cm>_<cond>.mp4`

- `<cm>` is the verified level at the main checkpoint, measured from the documented zero point. Use a decimal point if needed, e.g. `level_42.5_shade.mp4`.
- `<cond>` is lowercase ASCII with underscores only, e.g. `level_80_glare_rise.mp4`.
- If names would collide, add a take suffix inside `<cond>`, e.g. `level_80_glare_rise_take02.mp4`.
- Do not encode an estimated or model-predicted level in the filename.

## 6. Ground-truth log / Phiếu mức thật theo thời gian
Create one CSV row per checkpoint. Video time is elapsed time from the first frame.

```csv
file,camera_id,tank_id,time_s,true_level_cm,direction,condition,reader,notes
level_42.5_shade.mp4,cam01,basin01,0.0,38.0,rising,shade,AN,steady start
level_42.5_shade.mp4,cam01,basin01,12.4,42.5,rising,shade,AN,main checkpoint
level_42.5_shade.mp4,cam01,basin01,25.0,48.0,rising,shade,AN,steady end
```

Read the ruler at eye level when possible. If interpolation is needed, document the ruler spacing and uncertainty in `notes`. Mark unobservable intervals as `unknown`; never infer them as normal.

## 7. Dual independent annotation (R18)
- Two annotators must independently read the original clip and produce separate level-vs-time sheets without seeing each other's answers.
- Preserve both sheets (for example, suffix `_annA.csv` and `_annB.csv`) and annotator IDs.
- Compare only after both are complete. A third reviewer resolves disagreements using the visible ruler/marks; record the chosen value, reason, and uncertainty in an adjudicated sheet.
- Do not silently average disagreements or let model output influence ground truth.

## 8. Before handoff / Kiểm tra
- Confirm the video opens, orientation is correct, ruler and waterline are visible, and timestamps map to logged checkpoints.
- Keep originals unchanged; derive compressed or annotated copies separately.
- Store clips and log sheets together, with camera/tank setup notes and consent/site approval where required.
