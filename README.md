# SPACE CARD Skill（空间标尺 AI）

**[English Guide](./README.en.md)** · **[SKILL.md](./SKILL.md)** · **[输入规范](./references/input-spec.md)** · **[生图底座配置](./references/providers.md)**

面向泛家居、整装与室内设计的跨平台 AI Agent Skill，支持 **Antigravity (`agy`) / Gemini CLI**、**ChatGPT（网页端/桌面端） / OpenAI Codex**、**WorkBuddy** 与 **Claude Code**。

把真实在售家具白底图按原厂 `宽 × 深 × 高 (mm)` 物理比例放进空间效果图或空房照，保持墙地硬装、窗户与自然光不变，输出离线可看的按钮式 **「空房 / A 套包 / B 套包」同机位切换预览页（`preview.html`）**。

![同一机位：空房 / A 套包 / B 套包三态切换](./assets/readme/hero_toggle.webp)
<sub>128㎡ 横厅实测（4450 × 6900 × 2900 mm）：同一机位切换空房底图、A 套包暖白胡桃整搭与 B 套包可可棕真皮整搭。</sub>

---

## 一、三步上手（零代码 · 零 API Key）

### 第 1 步：安装到你的 AI 客户端

- **本地 AI 客户端（Antigravity `agy` / Claude Code / Codex / WorkBuddy）**
  ```bash
  git clone https://github.com/yangplato/space-card-skill.git
  cd space-card-skill
  ./install.sh
  ```
  *(Windows PowerShell 运行 `.\install.ps1`；传 `--copy` 可改为独立目录复制。)*

- **ChatGPT 网页端 / 桌面客户端（Plus / Team / Pro，无本地终端）**
  点击 GitHub 右上角 **`Code` → `Download ZIP`**，在开启**代码解释器（Code Interpreter）**与**图片生成（Image Generation）**的 ChatGPT 对话或 Project 中上传该 ZIP 包即可直接调用。

---

### 第 2 步：准备 3 样输入素材

无需手写 JSON，也无需预先把旧家具抠成空房：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/readme/inputs_dark.png">
  <img src="./assets/readme/inputs.png" alt="三类输入素材：户型或毫米净尺寸、空间照片、真品白底图与长宽高">
</picture>

1. **户型图或房间净尺寸（`mm`）**：上传户型平面图，或直接在对话里写明房间 `开间 × 进深 × 层高`（如 `4090 × 6930 × 2940 mm`）。
2. **空间照片（带旧家具或空房均可）**：传现有带旧家具的效果图/实拍图（模式 A：擦旧换新），或传纯净精装空房照（模式 B：空房新增套包）。
3. **在售真品白底图 + 长宽高（`mm`）**：单件纯白底产品图及外径毫米数（内置体检脚本会自动预警拼图色卡、床带床头柜等易导致比例失真的输入）。

---

### 第 3 步：拖入图片，复制一句话发给 AI

在 **Antigravity (`agy`)**、**ChatGPT 客户端** 或 **WorkBuddy** 中无需配置任何 API Key，直接拖入图片发送：

- **模板 A · 原效果图换新真品（单套替换）**
  ```text
  请调用 space-card skill：
  房间净尺寸 4090 × 6930 × 2940 mm（附 floorplan.jpg 与原图 old_room.jpg）。
  请把旧家具按真实毫米尺寸替换为以下 3 件真品，并生成按钮切换预览页 preview.html：
  - 主沙发：顾家 KZ.1070B（2690 × 920 × 900 mm，sofa.jpg）
  - 茶几：德尚 E2-Y5（900 × 600 × 355 mm，table.jpg）
  - 一桌四椅：德尚 C2-6621（1300 × 800 × 750 mm，dining.jpg）
  ```

- **模板 B · 空房新增 A / B 两套方案对比**
  ```text
  请调用 space-card skill：
  这是主卧精装空房图（3560 × 4860 × 2800 mm），请按毫米尺寸生成 A/B 两套方案并输出 preview.html：
  - A 套包：软床 AM1026（1810×2100×1100 mm）+ 床头柜 N01×2（500×400×480 mm）
  - B 套包：真皮床 B1096（1970×2220×1060 mm）+ 床头柜 N02×2（500×420×480 mm）
  ```

---

## 二、后台三维毫米锁尺原理

如果先把房间盲擦成空房再让生图模型自由发挥，往往会把竖厅沿窗侧摆沙发转成横摆挡道，或把 3 米大沙发缩成双人位。SPACE CARD 采用**「先锁定原家具的地面占位与朝向 → 擦除旧家具 → 投射毫米级 8 顶点 3D 包围盒」**的确定性几何管线：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/readme/pipeline_dark.png">
  <img src="./assets/readme/pipeline.png" alt="四步几何管线与 relocate_and_guide_3d.py 真实投影的三色毫米 3D 包围盒（绿框沙发、蓝框茶几、琥珀框餐桌）尺寸对应关系">
</picture>

- **先锁原图锚点再擦空房**：通过三维针孔相机、地面 4 点单应性矩阵分解或 UV 百分比锚点，先锁定原家具的地面占位与朝向（见上排 `02`）及空间透视，随后擦除活动家具生成同机位 `01_empty_room.jpg`（`03`）。
- **毫米线框与单品一一对色**：按原厂外径（含床头柜 `床宽/2 + 柜宽/2 + 60 mm` 动态外推、餐桌椅 `+450 mm` 落座余量）由 `relocate_and_guide_3d.py` 在后台引导图真实投影三维包围盒（见下排实拍图：绿框 `2690` 对应沿窗主沙发、蓝框 `900 × 600 × 355 mm` 对应扁平矮茶几、琥珀框 `1300` 对应后区吊灯下一桌四椅），并行喂入空房母版与真品图，成片经 `qa_check.py` 像素校验确保零辅助线残留。
- **零 API Key 三图直驱内置画图工具**：当环境未配外部 API Key 时，`host_builtin` 模式自动将多件单品合并为同色编号拼板，使总输入恒 `≤ 3` 张图（适配客户端单次 3 图附件上限），由宿主 Agent 自动调用自身内置生图工具一次出图。

<details>
<summary>展开查看：零 API Key 模式自动生成的三合一单品拼板样例（03_sku_composite_sheet.jpg）</summary>
<br>
<img src="./assets/readme/sku_sheet.jpg" alt="自动合成的三合一彩色编号单品板">
</details>

---

## 三、内置 3 套脱敏案例包（克隆即可双击预览）

[`examples/`](./examples/) 随附 3 套已完成脱敏与 EXIF 清零的真实案例，每个目录均含现成 `preview.html`：

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/readme/cases_dark.png">
  <img src="./assets/readme/cases.png" alt="三套内置空间案例：128㎡ 大横厅、105㎡ 竖厅、184㎡ 主卧套房">
</picture>

| 案例编号 | 面积与房型 | 净尺寸（宽 × 深 × 高） | 相机标定方式 | 空间拓扑验证点 | 目录入口 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **CASE 01** | `128㎡` 大横厅 | `4450 × 6900 × 2900 mm` | `ground_homography_4pt`（4 点单应反解） | 居中悬浮沙发面向镜头 + 后方书柜餐区 A/B 套包 | [`case_02_128_wide_hall`](./examples/case_02_128_wide_hall/) |
| **CASE 02** | `105㎡` 竖厅 | `4090 × 6930 × 2940 mm` | `camera`（三维针孔参数） | 沿右窗纵向侧摆沙发面向左电视墙 + 后方 1 桌 4 椅 | [`case_01_105_vertical_living`](./examples/case_01_105_vertical_living/) |
| **CASE 03** | `184㎡` 主卧套房 | `3560 × 4860 × 2800 mm` | `camera`（右墙贴墙 `-X` 锚定） | 右墙贴墙侧摆大床 + 双床头柜随床宽动态对称外推 | [`case_03_184_suite_bedroom`](./examples/case_03_184_suite_bedroom/) |

---

## 四、命令行跑批与五模式生图底座（开发者向）

| `--provider` | 适用环境 | 是否需要 API Key | 凭证 / 说明 |
| :--- | :--- | :--- | :--- |
| **`host_builtin`**（无 Key 默认） | **Antigravity (`agy`)、ChatGPT 客户端、WorkBuddy** | **不需要（零 Key）** | 自动生成 `≤ 3` 图包驱动客户端自身内置生图工具直出 |
| **`gemini`** | 无头终端批处理 / 2K 直出 + `decision-1` 朝向复核 | 需要 | `GEMINI_API_KEY`（或已登录 `gemini-api` CLI） |
| **`seedream`** | 国内免 VPN 直连批处理（火山方舟豆包 `Seedream 4.0`） | 需要 | `ARK_API_KEY`（可选 `SEEDREAM_MODEL`） |
| **`openai`** | OpenAI `/v1/images/edits`（`gpt-image-1`） | 需要 | `OPENAI_API_KEY` |
| **`openai_compatible`** | OpenRouter / 通义百炼 / 自定义兼容网关 | 需要 | `IMAGE_API_BASE_URL` + `IMAGE_API_KEY` + `IMAGE_MODEL` |

```bash
# 1. 输入体检与 10% UV 坐标辅助标尺生成
uv run scripts/inspect_inputs.py --scene examples/case_01_105_vertical_living/scene.json --emit-uv-grid /tmp/demo/00_uv_grid.jpg

# 2. 相机反解、空房准备与毫米 3D 线框双联预检
uv run scripts/relocate_and_guide_3d.py --scene examples/case_01_105_vertical_living/scene.json --out-dir /tmp/demo/work

# 3. 锁尺生图（有 Key 自动调 API，无 Key 自动生成 3 图内置生图包）
uv run scripts/render_staging.py --scene examples/case_01_105_vertical_living/scene.json --work-dir /tmp/demo/work --provider auto

# 4. 像素线框残留与可选多模态朝向质检
uv run scripts/qa_check.py --scene examples/case_01_105_vertical_living/scene.json --work-dir /tmp/demo/work

# 5. 生成离线按钮式「无家具 / 有家具」切换预览页
uv run scripts/build_toggle_viewer.py --scene examples/case_01_105_vertical_living/scene.json --work-dir /tmp/demo/work --out /tmp/demo/preview.html
```

## 开源协议

基于 [MIT License](./LICENSE) 开源发布。由 **Achieve Studio** 出品。
