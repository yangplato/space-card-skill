# SPACE CARD Skill（空间标尺 AI · 三维毫米锁尺实景换装 Skill）

**[English Illustrated Guide](./README.en.md)** · **[SKILL.md 主入口](./SKILL.md)** · **[scene.json 输入规范](./references/input-spec.md)** · **[生图底座配置](./references/providers.md)**

**SPACE CARD（空间标尺 AI）** 是一套面向泛家居、整装与室内设计的跨平台 AI Agent Skill，支持 **Antigravity (`agy`) / Gemini CLI**、**ChatGPT（网页端/桌面端） / OpenAI Codex**、**WorkBuddy** 与 **Claude Code**。

它解决传统 AI 软装生图最大的痛点：**不画买不到的网图假模型、不缩水尺寸、不乱改硬装朝向**——把真实在售家具白底图（按原厂 `宽 × 深 × 高` 毫米尺寸）1:1 放进房间效果图或空房照里，并一键生成离线可看的**按钮式「无家具 / 有家具」同机位切换网页（`preview.html`）**。

![最终交付的离线单页 preview.html 按钮秒切效果](./assets/readme/04_viewer_toggle_showcase.jpg)

---

## 一、三步上手：普通用户怎么用？（零代码 · 零 API Key）

### 第 1 步：把 Skill 装进你的 AI 客户端（1 分钟）

- **方式 A · 本地 AI 客户端（Antigravity `agy` / Claude Code / Codex / WorkBuddy）**
  打开终端运行以下 3 行命令，脚本会自动把 `space-card` 软链安装到本机所有已装客户端的 `skills` 目录：
  ```bash
  git clone https://github.com/yangplato/space-card-skill.git
  cd space-card-skill
  ./install.sh
  ```
  *(Windows PowerShell 用户运行 `.\install.ps1`；如需独立复制而非软链可加 `--copy`。)*

- **方式 B · ChatGPT 网页端 / 桌面客户端（Plus / Team / Pro，无本地终端）**
  1. 在 GitHub 页面右上角点击 **`Code` → `Download ZIP`** 下载本仓库压缩包；
  2. 打开 ChatGPT（或新建一个 ChatGPT Project），确保开启**代码解释器（Code Interpreter）**与**图片生成（Image Generation）**，直接把 ZIP 包上传到对话框，ChatGPT 即可在云端 Python 沙箱内读取 `SKILL.md` 并调用内置画图工具运行全套三维锁尺脚本。

---

### 第 2 步：准备好这 3 样素材

你**不需要**自己写任何 JSON 配置，也**不需要**提前把旧家具抠成空房，只需准备一个文件夹放入以下 3 样素材：

![你只需准备这 3 样素材](./assets/readme/01_what_you_prepare.jpg)

> **常见问题速答：**
> - **没有户型平面图怎么办？** 完全没问题，直接在对话里打字告诉 AI 房间的 `净开间 × 进深 × 层高`（单位毫米 `mm`，例如 `4090 × 6930 × 2940 mm`）即可。
> - **手头只有带旧家具的效果图或实拍图，没有空房图怎么办？** 直接传原图！Skill 会自动**先锁定原图家具的靠墙面与朝向，再无损擦除旧家具生成同机位空房图**。
> - **产品图有什么避坑要求？** 尽量提供干净的单件白底图 + 该单件对应的 `宽 × 深 × 高 (mm)`。如果单品图里混了目录色卡小图或“单床尺寸却拍进了左右床头柜”，内置体检脚本会自动预警并给出净身提示词。

---

### 第 3 步：把图片拖进对话框，复制下面一句话发给 AI

在 **Antigravity (`agy`)**、**ChatGPT 客户端** 或 **WorkBuddy** 中，**无需申请或配置任何外部 API Key**，直接把图片拖进聊天框并发一句话：

#### 场景 1：把原效果图/实拍图里的旧家具换成指定真品（单套替换）
```text
请调用 space-card skill：
1. 房间尺寸：客餐厅净开间 4090mm × 进深 6930mm × 层高 2940mm（附上户型图 floorplan.jpg 与原效果图 old_room.jpg）；
2. 要替换进去的 3 件真品白底图：
   - 主沙发：顾家 KZ.1070B（2690 × 920 × 900 mm，sofa.jpg）
   - 茶几：德尚 E2-Y5（900 × 600 × 355 mm，table.jpg）
   - 一桌四椅：德尚 C2-6621（1300 × 800 × 750 mm，dining.jpg）
请按真实毫米尺寸擦除旧家具并锁尺换上这 3 件新品，完成后生成无家具/有家具按钮切换预览页 preview.html。
```

#### 场景 2：往空房里放 A / B 两套家具方案做对比（多套包新增）
```text
请调用 space-card skill：
这是一张主卧精装空房图（开间 3560mm × 进深 4860mm × 层高 2800mm），请把以下两套主卧方案按真实毫米尺寸锁尺放进去：
- A套包：A家软床 AM1026（1810×2100×1100 mm）+ 配套床头柜 N01（500×400×480 mm，左右各1）
- B套包：顾家真皮床 B1096（1970×2220×1060 mm）+ 配套床头柜 N02（500×420×480 mm，左右各1）
请用客户端内置生图完成渲染，并生成带 [无家具空房 / A套包 / B套包] 按钮切换的 preview.html。
```

---

## 二、发完这句话后，AI 在后台替你做了什么？（核心原理图解）

### 1. 先锁原图锚点 → 无损擦除旧家具 → 投射毫米级 8 顶点 3D 包围盒
传统工作流如果“先把房间盲擦成空房、再让生图模型自由发挥摆家具”，十有八九会把竖厅沿窗侧摆的沙发转成横摆挡住过道，或把主卧大床摆到飘窗/衣柜门前。SPACE CARD 强制先在原图上锁定主家具靠墙面与朝向（支持三维针孔相机、地面 4 点单应性反解与 UV 百分比锚点三种标定），再擦空房并按新品毫米外径绘制彩色 3D 线框盒（含床头柜 `床宽/2 + 柜宽/2 + 60 mm` 动态外推、餐桌椅 `+450 mm` 落座余量）：

![先锁原图锚点 -> 无损擦空房 -> 投射毫米级 3D 包围盒](./assets/readme/02_anchor_erase_and_3d_lock.jpg)

### 2. 三图合一对色拼板：零 API Key 直驱客户端内置生图工具
很多客户端内置生图工具（如 Antigravity 的 `image-generator`）单次最多只允许附带 **3 张参考图**。当未配置外部 API Key 时，`host_builtin` 模式会自动把多件单品合成为一张与 3D 线框同色编号的 **`03_sku_composite_sheet.jpg` 产品拼板**（绿框 `PANEL 1` / 蓝框 `PANEL 2` / 橙框 `PANEL 3`），使输入恒定压缩为 **3 张图**，由 Agent 自动调内置画图工具一次直出，并通过 `qa_check.py` 校验 **0 线框残留、0 地面白块残留**：

![零 API Key 三图合一直驱客户端内置生图](./assets/readme/03_zero_key_builtin_3img.jpg)

---

## 三、手头暂时没素材？10 秒体验内置 3 套深度脱敏案例包

仓库 [`examples/`](./examples/) 目录随附了 3 套覆盖不同空间结构的真实脱敏案例（**每个文件夹内均已附带现成 `preview.html`，克隆仓库后直接双击即可在浏览器里点击按钮体验切换**）：

![内置 3 套深度脱敏演示包](./assets/readme/05_three_topologies.jpg)

你也可以直接在 AI 客户端里输入一句话让它重跑任意一套案例：
> “请读取 `space-card` skill，帮我把内置的 `examples/case_01_105_vertical_living` 案例完整跑一遍三维线框预检与预览页生成。”

---

## 四、进阶指南：命令行跑批与五大生图底座切换（开发者向）

如果你需要在无头服务器、纯代码终端（如未挂载内置画图工具的纯终端 `codex` / `claude` CLI）或百张批量流水线中运行，可通过环境变量或 `--provider` 切换 5 种生图模式：

| `--provider` 模式 | 适用场景 | 是否需要 API Key | 环境变量 / 凭证 |
| :--- | :--- | :--- | :--- |
| **`host_builtin`**（无 Key 时 `auto` 默认） | **Antigravity (`agy`)、ChatGPT 客户端、WorkBuddy 交互生图** | **不需要（零 Key）** | 自动生成 `≤ 3` 图包驱动客户端自身内置画图工具一次直出 |
| **`gemini`** | 高精度 2K 无头终端批处理（含 `decision-1` 朝向视觉复检） | 需要 | `GEMINI_API_KEY`（或本机已登录 `gemini-api` CLI） |
| **`seedream`** | 国内免 VPN 直连批量生图（火山方舟豆包 `Seedream 4.0`） | 需要 | `ARK_API_KEY`（可选 `SEEDREAM_MODEL`） |
| **`openai`** | OpenAI 官方多图编辑接口批处理（`gpt-image-1`） | 需要 | `OPENAI_API_KEY` |
| **`openai_compatible`** | OpenRouter / 通义百炼 / 自定义兼容网关 | 需要 | `IMAGE_API_BASE_URL` + `IMAGE_API_KEY` + `IMAGE_MODEL` |

### 终端五步标准命令（支持 `uv run` 零配环境直跑）

```bash
# Step 1: 输入契约校验、单品白底防翻车预检 + 生成 10% UV 坐标标尺辅助网格
uv run scripts/inspect_inputs.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --emit-uv-grid /tmp/space_card_demo/00_uv_grid.jpg

# Step 2: 相机三维重定位、空房底图准备 + 8 顶点毫米 3D 线框与双联预检图
uv run scripts/relocate_and_guide_3d.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --out-dir /tmp/space_card_demo/work

# Step 3: 锁尺生图（--provider auto：有 Key 自动调 API，无 Key 自动生成 3 图内置生图包）
uv run scripts/render_staging.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --provider auto

# Step 4: 后置像素线框残留检测（加 --vision-check 可启用多模态朝向与 1 桌 4 椅复核）
uv run scripts/qa_check.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work

# Step 5: 生成离线单文件按钮式「无家具 / 有家具」切换预览页（加 --embed-base64 可内嵌单文件分享）
uv run scripts/build_toggle_viewer.py \
  --scene examples/case_01_105_vertical_living/scene.json \
  --work-dir /tmp/space_card_demo/work \
  --out /tmp/space_card_demo/preview.html
```

*(未安装 `uv` 时，执行 `pip install -r requirements.txt` 后将 `uv run` 替换为 `python3` 即可。详细 `scene.json` 字段规范见 [`references/input-spec.md`](./references/input-spec.md)，各 API 配置详见 [`references/providers.md`](./references/providers.md)。)*

---

## 五、仓库目录结构

```text
space-card-skill/
├── SKILL.md                      # Agent Skill 主入口与五步闭环工作流指令
├── install.sh / install.ps1      # Antigravity / Gemini / Codex / WorkBuddy / Claude 一键安装
├── requirements.txt              # 极简纯 Python 依赖（仅需 Pillow，可选 numpy）
├── config.example.json           # 外部生图 API 可选配置模板
├── assets/readme/                # 步骤化图文教程配图
├── references/
│   ├── input-spec.md             # scene.json 完整字段规范、三种三维相机标定法与单品净身模板
│   └── providers.md              # 零 Key 客户端内置生图与四大无头 API 配置手册
├── scripts/
│   ├── inspect_inputs.py         # Step 1: 输入体检、单品防翻车检测与 10% UV 坐标标尺网格
│   ├── relocate_and_guide_3d.py  # Step 2: 单应性/针孔相机反解、擦空房与 8 顶点毫米 3D 线框
│   ├── render_staging.py         # Step 3: 单套替换 / AB 多套包锁尺生图与 SHA-256 签名缓存
│   ├── qa_check.py               # Step 4: 像素线框残留检测与可选多模态朝向/椅数复核
│   ├── build_toggle_viewer.py    # Step 5: 纯按钮式「无家具/有家具」离线 HTML 预览器生成
│   └── providers/                # host_builtin / gemini / seedream / openai / compatible 底座
└── examples/                     # 3 套深度脱敏开箱演示包（105㎡ 竖厅 / 128㎡ 横厅 / 184㎡ 主卧）
```

## 开源协议

基于 [MIT License](./LICENSE) 开源发布。由 **Achieve Studio** 出品。
