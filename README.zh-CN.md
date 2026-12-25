# SPACE CARD Skill（空间标尺 AI · 跨平台三维锁尺实景换装 Skill）

[English README](./README.md) · [SKILL.md](./SKILL.md) · [输入规范](./references/input-spec.md) · [生图底座配置](./references/providers.md)

---

**SPACE CARD（空间标尺 AI）** 是一套面向泛家居、整装与室内设计场景的开源跨平台 AI Agent Skill（原生兼容 **Gemini CLI / Antigravity**、**OpenAI Codex / GPT**、**WorkBuddy** 与 **Claude Code**）。

只需上传 **「户型平面图（或开间×进深毫米尺寸） + 原效果图/空房图 + 真实在售产品白底图（含长宽高 mm）」**，即可按真实三维透视比例完成**单套家具锁尺替换**或 **A/B 多套包新增**，并一键生成零依赖的按钮式 **「无家具 / 有家具」同机位切换预览页（`preview.html`）**。

## 核心技术特性

1. **平面 + 原效果图联合重定位（「先锁锚点，后擦旧家具」）**
   针对带旧家具的原效果图，严禁先盲擦成空房再瞎猜摆位。内置地面 4 点单应性反解与针孔相机射线求交器（Homography → Pinhole `pos, target, fov_h_deg`），先从原效果图 + 平面图锁死房间毫米尺度与主家具靠墙面/朝向（`+X / -X / -Y / yaw_deg`），再无损擦除活动家具生成 `01_empty_room.jpg`，彻底杜绝“竖厅侧摆变横摆挡道、主卧大床堵飘窗/衣柜”等空间翻转通病。
2. **后台 8 顶点毫米 3D 占位盒 + `300×300 mm` 物理标尺格，前台 0 线框残留**
   根据每款真品的真实毫米外径（含床头柜 `床宽/2 + 柜宽/2 + 60 mm` 动态外推、餐桌椅 `+450 mm` 落座余量）在后台引导图叠绘彩色 8 顶点三维线框盒，生图时同时喂入「纯净空房母版 + 3D 线框引导图 + 真品白底图」并配合首尾双重 `CRITICAL ORIENTATION LOCK` 与后置像素残留质检，确保成片 100% 纯净自然。
3. **零 API Key 客户端内置生图 + 四大外部 API 可插拔底座**
   - **`host_builtin`（默认零 API Key 模式 · 兼容 `handoff` 别名）**：专为 **Antigravity (`agy`)**、**ChatGPT / GPT 客户端**、**WorkBuddy** 等自带生图工具的客户端设计——**完全不需要申请或配置任何 API Key**！Python 脚本本地算完三维透视与 `02_3d_guide` 毫米线框图后，自动输出 `handoff_manifest.json` 驱动宿主 Agent 直接调用自身内置生图工具（如 Antigravity 内置 `image-generator` / Nano Banana、GPT 客户端内置 `gpt-image-1`）出图落盘并衔接质检与网页预览，全程全自动闭环；
   - **`gemini`**（无头终端批处理推荐）：Google Gemini Interactions API（`GEMINI_API_KEY` / `gemini-nano-banana-3`）；
   - **`seedream`**（国内免 VPN 批处理主力）：火山方舟豆包 `Seedream` 多图参考接口（`ARK_API_KEY`）；
   - **`openai`**：OpenAI Images Edits（`OPENAI_API_KEY` / `gpt-image-1`）；
   - **`openai_compatible`**：自定义 `IMAGE_API_BASE_URL` + `IMAGE_API_KEY` + `IMAGE_MODEL`。
4. **按钮式「无家具 / 有家具（A/B套包）」直接切换预览器（不做拉杆滑块）**
   `scripts/build_toggle_viewer.py` 生成单文件离线可看的 `preview.html`，点击顶部按钮直接在同机位原位秒切 **`[无家具空房]`**、**`[有家具 · A套包]`**、**`[有家具 · B套包]`**，下方附纯净品牌、型号与毫米尺寸配置清单（默认零价格脱敏）。

---

## 一键安装（macOS / Linux / Windows）

### macOS / Linux
```bash
git clone https://github.com/yangplato/space-card-skill.git
cd space-card-skill
./install.sh
```
脚本会自动检测并软链安装至四大宿主目录（也可传 `./install.sh --copy` 执行独立文件复制）：
- **Gemini CLI / Antigravity**：`~/.agents/skills/space-card`
- **GPT / OpenAI Codex**：`~/.codex/skills/space-card`
- **WorkBuddy**：`~/.workbuddy/skills/space-card`
- **Claude Code**：`~/.claude/skills/space-card`

### Windows (PowerShell)
```powershell
git clone https://github.com/yangplato/space-card-skill.git
cd space-card-skill
.\install.ps1
```

---

## 1 分钟体验内置 3 套深度脱敏案例包

仓库 [`examples/`](./examples/) 内置了 3 套覆盖不同空间拓扑且已完成深度脱敏与 EXIF 清零的真实标杆案例：
- `examples/case_01_105_vertical_living/`：`105㎡` 竖厅客餐厅（沿右侧落地窗侧摆沙发面朝左电视墙 + 后方餐厅 1 桌 4 椅 + A/B 双套包）
- `examples/case_02_128_wide_hall/`：`128㎡` 大横厅客餐厅（人字拼木地板居中悬浮沙发面朝镜头 + 后方书柜餐厅 + A/B 双套包）
- `examples/case_03_184_suite_bedroom/`：`184㎡` 主卧套房（右侧法式石膏线墙贴墙侧摆大床 + 双床头柜随床宽动态锁尺 + A/B 双套包）

```bash
# 1. 输入体检与单品白底防翻车预检
uv run scripts/inspect_inputs.py --scene examples/case_01_105_vertical_living/scene.json

# 2. 联合三维相机重定位、8顶点毫米线框与 [原图 vs 3D框] 双联预检图生成
uv run scripts/relocate_and_guide_3d.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --out-dir /tmp/space_card_demo/work

# 3. 多套包锁尺生图（无 API Key 时传 --provider handoff 生成完整免 Key 引导包）
uv run scripts/render_staging.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --provider handoff

# 4. 后置像素线框残留与可选多模态朝向质检
uv run scripts/qa_check.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work

# 5. 生成按钮式「无家具 / 有家具（A/B套包）」切换预览器
uv run scripts/build_toggle_viewer.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --out /tmp/space_card_demo/preview.html
```

## 开源协议

基于 [MIT License](./LICENSE) 开源发布。由 **SPACE CARD / 空间标尺 AI** 团队沉淀出品。
