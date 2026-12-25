# SPACE CARD Skill（空间标尺 AI · 跨平台三维锁尺实景换装 Skill）

[English README](./README.md) · [SKILL.md](./SKILL.md) · [输入规范](./references/input-spec.md) · [生图底座配置](./references/providers.md)

![SPACE CARD 四步三维毫米锁尺实景管线](./assets/hero_pipeline.jpg)

**SPACE CARD（空间标尺 AI）** 是一套面向泛家居、整装与室内设计场景的开源跨平台 AI Agent Skill，原生兼容 **Antigravity (`agy`) / Gemini CLI**、**ChatGPT / OpenAI Codex**、**WorkBuddy** 与 **Claude Code**。

只需给 Agent 提供 **「户型平面图（或房间宽×深×层高毫米数） + 原效果图/空房图 + 真实在售家具白底图（含长宽高 mm）」**，即可按真实三维透视比例完成**单套家具锁尺替换**或 **A/B 多套包新增**，并一键生成零依赖的按钮式 **「无家具 / 有家具」同机位切换预览页（`preview.html`）**。

---

## 为什么做 SPACE CARD？（解决传统 AI 软装三大翻车点）

普通“AI 室内换家具”提示词往往画出买不到的网图假模型，且极易发生**物理尺寸缩水**（3.4 米大沙发缩成双人位）、**空间朝向翻转**（竖厅沿窗侧摆被转成横摆挡住过道、主卧大床堵死衣柜或飘窗）、**餐椅数量失控**（1.3 米餐桌塞出 6 把椅子）。

SPACE CARD 将经过上千张商业空间验证的几何锁尺管线封装为纯 Python 轻量内核（仅依赖 `Pillow`，零重型 C++ 编译依赖）：

1. **「先锁原图锚点，后擦除旧家具」联合重定位**
   针对带旧家具的原效果图，严禁先盲擦成空房再瞎猜摆位。内置地面 4 点单应性矩阵分解与针孔相机反解器（`Homography → Pinhole pos/target/fov`），先从原效果图 + 平面图锁死房间毫米净尺寸与主家具靠墙面/朝向（`+X / -X / -Y / yaw_deg`），再无损擦除活动家具生成 `01_empty_room.jpg`。
2. **后台 8 顶点毫米 3D 占位盒 + `300×300 mm` 地面标尺格，前台 0 线框残留**
   按每件单品的真实毫米外径（含床头柜 `床宽/2 + 柜宽/2 + 60 mm` 动态对称外推、餐桌椅 `+450 mm` 落座余量、底面正前向箭头）绘制后台彩色三维线框引导图，生图时并行传入「纯净空房母版 + 3D 线框图 + 真品图」，配合首尾双重朝向锁与后置像素线框残留检测，确保成片 100% 纯净自然。
3. **默认零 API Key 走客户端内置生图（`host_builtin`）+ 四大无头 API 可插拔底座**
   - **有内置画图工具的客户端（零 API Key 开箱即用）**：在 **Antigravity (`agy`)**、**ChatGPT 客户端/网页端（Plus/Team/Pro）**、**WorkBuddy** 中无需申请或配置任何 API Key——脚本自动将多件单品合成为与 3D 框同色编号的 `03_sku_composite_sheet.jpg`（总参考图恒 `≤ 3` 张，突破客户端单次附图上限），由当前 Agent 自动调用自身内置生图工具（如 Nano Banana `image-generator` 或内置 `gpt-image-1`）一次直出落盘。
   - **纯代码终端 / 批量跑批脚本（按需选配 API Key）**：原生支持 `gemini`（`GEMINI_API_KEY`）、`seedream`（国内免 VPN 火山方舟豆包 `ARK_API_KEY`）、`openai`（`OPENAI_API_KEY`）与 `openai_compatible` 通用多模态网关。
4. **纯按钮式「无家具 / 有家具（A/B套包）」同机位切换预览器（不做分屏滑块）**
   生成单文件离线可看的 `preview.html`，点击顶部按钮或按数字键 `0 / 1 / 2` 直接在原地秒切 **`[无家具空房]`**、**`[有家具 · A套包]`**、**`[有家具 · B套包]`**（单套时自动显示 `[无家具]` / `[有家具]`），下方联动展示真品型号与毫米尺寸清单（默认零价格脱敏）。

---

## 1 分钟安装（macOS / Linux / Windows）

### macOS / Linux
```bash
git clone https://github.com/yangplato/space-card-skill.git
cd space-card-skill
./install.sh
```
一键自动软链安装至四大宿主目录（传 `./install.sh --copy` 可改为独立目录复制）：
- **Antigravity / Gemini CLI**：`~/.agents/skills/space-card`
- **OpenAI Codex / GPT**：`~/.codex/skills/space-card`
- **WorkBuddy**：`~/.workbuddy/skills/space-card`
- **Claude Code**：`~/.claude/skills/space-card`

### Windows (PowerShell)
```powershell
git clone https://github.com/yangplato/space-card-skill.git
cd space-card-skill
.\install.ps1
```

---

## 安装后怎么用？（自然语言一句话开箱示例）

装好后无需手写命令，直接在 **Antigravity / ChatGPT / WorkBuddy** 对话框里拖入图片并发一句话即可（**无需配置任何 API Key**）：

- **用法 A · 原效果图/实拍图换新真品（单套替换）**
  > “这是客厅原效果图（净开间 `4090` × 进深 `6930` × 层高 `2940 mm`）、户型图和准备买的 3 件真品白底图：顾家沙发 `2690×920×900 mm`、德尚茶几 `900×600×355 mm`、一桌四椅 `1300×800×750 mm`。请用 `space-card` 按真实毫米尺寸替换旧家具，并生成无家具/有家具按钮切换预览页。”

- **用法 B · 精装空房新增 A/B 多套包对比**
  > “这是一张主卧精装空房照（开间 `3560` × 进深 `4860 mm`）和两套备选软床+床头柜白底图，请用 `space-card` 生成 A 套包和 B 套包三维锁尺实景，并输出带空房/A套包/B套包按钮切换的 `preview.html`。”

---

## 生图模式一览（零 Key 客户端直驱 vs 无头 API 批处理）

| `--provider` 参数 | 适用环境 | 是否需要 API Key | 运行机制 |
| :--- | :--- | :--- | :--- |
| **`host_builtin`**（无 Key 时 `auto` 默认） | **Antigravity (`agy`)、ChatGPT 客户端、WorkBuddy** | **不需要（零 Key）** | Python 算尺生成 3 图包（空房+3D框+彩色编号单品拼板），宿主 Agent 自动调客户端内置生图工具一次直出 |
| **`gemini`** | 无头终端批处理 / 高精度 2K 直出 | `GEMINI_API_KEY`（或 `gemini-api` CLI） | 调用 Google Gemini Interactions 多图接口（`gemini-nano-banana-3`） |
| **`seedream`** | 国内免 VPN 直连批处理 | `ARK_API_KEY` | 调用火山方舟豆包 `Seedream 4.0` 多图参考生图接口 |
| **`openai`** | OpenAI 官方接口批处理 | `OPENAI_API_KEY` | 调用 OpenAI `/v1/images/edits`（`gpt-image-1`） |
| **`openai_compatible`** | OpenRouter / 通义百炼 / 自定义网关 | `IMAGE_API_BASE_URL` + `IMAGE_API_KEY` | 支持 `chat_multimodal` 与 `images_edits` 双协议 |

---

## 命令行快速体验内置 3 套深度脱敏演示包

仓库 [`examples/`](./examples/) 随附 3 套已完成深度脱敏与 EXIF 清零的真实空间案例（每个目录下均附可直接双击打开的 `preview.html`）：
- [`examples/case_01_105_vertical_living/`](./examples/case_01_105_vertical_living/)：`105㎡` 竖厅客餐厅（沿右侧落地窗侧摆沙发面朝左电视墙 + 后方餐厅 1 桌 4 椅 + A/B 双套包）
- [`examples/case_02_128_wide_hall/`](./examples/case_02_128_wide_hall/)：`128㎡` 大横厅客餐厅（地面 4 点单应性反解三维相机 + 居中悬浮沙发 + A/B 双套包）
- [`examples/case_03_184_suite_bedroom/`](./examples/case_03_184_suite_bedroom/)：`184㎡` 主卧套房（右侧墙贴墙侧摆大床 + 双床头柜随床宽动态外推 + A/B 双套包）

```bash
# 1. 输入体检、单品白底防翻车预检与可选 10% UV 坐标标尺网格生成
uv run scripts/inspect_inputs.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --emit-uv-grid /tmp/space_card_demo/00_uv_grid.jpg

# 2. 三维相机重定位、8顶点毫米线框与 [原图 vs 3D框] 双联预检图生成
uv run scripts/relocate_and_guide_3d.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --out-dir /tmp/space_card_demo/work

# 3. 锁尺生图（--provider auto：配了 Key 自动调 API，未配 Key 自动生成 3 图内置生图包）
uv run scripts/render_staging.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --provider auto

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

*(未安装 `uv` 时，执行 `pip install -r requirements.txt` 后将 `uv run` 替换为 `python3` 即可。)*

## 目录结构

```text
space-card-skill/
├── SKILL.md                      # Agent Skill 主入口与五步标准工作流
├── install.sh / install.ps1      # Gemini / Codex / WorkBuddy / Claude 一键安装脚本
├── requirements.txt              # 极简纯 Python 依赖（Pillow，可选 numpy）
├── config.example.json           # 外部生图 API 可选配置模板
├── references/
│   ├── input-spec.md             # scene.json 完整规范、三种三维相机标定法与单品净身模板
│   └── providers.md              # 零 Key 内置生图与四大外部 API 配置指南
├── scripts/
│   ├── inspect_inputs.py         # Step 1: 输入契约校验、单品防翻车预检与 10% UV 坐标网格
│   ├── relocate_and_guide_3d.py  # Step 2: 单应性/针孔相机反解、擦空房与 8 顶点毫米 3D 线框
│   ├── render_staging.py         # Step 3: 单套/AB套包多模式锁尺渲染与 SHA-256 缓存
│   ├── qa_check.py               # Step 4: 像素线框残留检测与可选多模态朝向/椅数复核
│   ├── build_toggle_viewer.py    # Step 5: 按钮式「无家具/有家具」离线 HTML 预览器生成
│   └── providers/                # host_builtin / gemini / seedream / openai / compatible 底座
└── examples/                     # 3 套深度脱敏开箱演示包（105㎡ 竖厅 / 128㎡ 横厅 / 184㎡ 主卧）
```

## 开源协议

基于 [MIT License](./LICENSE) 开源发布。由 **SPACE CARD / 空间标尺 AI** 团队出品。
