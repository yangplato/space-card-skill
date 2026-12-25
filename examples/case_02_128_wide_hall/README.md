# 128㎡ 大横厅客餐厅 · 悬浮沙发四点单应锁尺

- **空间类型**：`living_dining`（净开间 `4450 mm` × 进深 `6900 mm` × 层高 `2900 mm`）
- **相机标定模式**：`ground_homography_4pt`
- **脱敏策略**：零装企/楼盘/设计师字样、零价格字段、全量图片已剥离 EXIF/XMP 元数据

## 快速运行

```bash
uv run ../../scripts/inspect_inputs.py --scene scene.json
uv run ../../scripts/relocate_and_guide_3d.py --scene scene.json --out-dir ./work
uv run ../../scripts/render_staging.py --scene scene.json --work-dir ./work --provider handoff --use-prerendered
uv run ../../scripts/qa_check.py --scene scene.json --work-dir ./work
uv run ../../scripts/build_toggle_viewer.py --scene scene.json --work-dir ./work --out ./preview.html
```
