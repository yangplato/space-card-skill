# 184㎡ 主卧套房 · 右墙侧摆大床与双床头柜动态锁尺

- **空间类型**：`master_bedroom`（净开间 `3560 mm` × 进深 `4860 mm` × 层高 `2800 mm`）
- **相机标定模式**：`camera`
- **脱敏策略**：零装企/楼盘/设计师字样、零价格字段、全量图片已剥离 EXIF/XMP 元数据

## 快速运行

```bash
uv run ../../scripts/inspect_inputs.py --scene scene.json
uv run ../../scripts/relocate_and_guide_3d.py --scene scene.json --out-dir ./work
uv run ../../scripts/render_staging.py --scene scene.json --work-dir ./work --provider handoff --use-prerendered
uv run ../../scripts/qa_check.py --scene scene.json --work-dir ./work
uv run ../../scripts/build_toggle_viewer.py --scene scene.json --work-dir ./work --out ./preview.html
```
