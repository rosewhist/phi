---
name: kp-pipeline
description: 把课程资料（PPTX / 扫描件 PDF 教材）按「知识点清单」整理成结构化知识点描述（Markdown）与知识点—材料页码对应表（Markdown）。当用户给出课件/教材 + 知识点清单，要求抽取知识点、按挂载规范重组、做知识点与页码映射、批量出章节描述、或说「跑第 N 章」「只要映射表」时使用。全流程在本机跑（本地 OCR、公式 KaTeX 校验），描述按章交给子 agent。
---

# 知识点流水线（kp-pipeline）

把**课程材料**（PPTX / 扫描版 PDF 教材）+ **知识点清单** 变成两份可交付的 Markdown：

1. `知识点-PPT页码对应表.md` —— 知识点 ↔ 材料 ↔ 页码 ↔ 依据 ↔ 图/表（**可单独产出**）
2. `第N章_知识点结构化描述.md` —— 正文 + 挂在属性下的图/表（内嵌图片，粘贴即见）

脚本就在本 skill 目录里（`skills://kp-pipeline/scripts/…`，磁盘上是
`~/.phi/skills/kp-pipeline/scripts/`）。下面命令都在 **scripts** 目录下跑：

```bash
cd ~/.phi/skills/kp-pipeline/scripts
```

## 怎么触发

用户在 TUI 里可以直接用菜单/命令触发，不必手敲脚本：

| 入口 | 作用 |
| --- | --- |
| `/kp` | 走整套流程：先 doctor，再映射表、再逐章描述 |
| `/kp doctor` | 只查环境（Python 依赖 / node / 本地 OCR CLI / 课件目录） |
| `/kp mapping` | 只出知识点—材料—页码映射表 |
| `/kp chapter 4` | 第 4 章的结构化描述（内容交给子 agent） |
| `/kp all` | 映射表 + 所有已登记章节 |
| Ctrl+K → `kp-pipeline` | 上面几项的子菜单（"run one chapter…" 会把 `/kp chapter ` 填进输入框等章节号） |

这些命令只是把上面的脚本按顺序跑起来，并用「attach skill」让本文件先被读到；
真正干活的方式和下面写的一样。

## 先查环境（每次开工前跑一次）

```bash
cd ~/.phi/skills/kp-pipeline/scripts && python run.py doctor
```

它查四样：Python 依赖（Pillow / PyMuPDF / python-pptx / markdown-it-py）、node、
OCR CLI（`KP_OCR_ROOT` 指向 OCR Buddy 项目根，或当前目录旁有 `OCR-buddy/`）、课件目录（`KP_DECKS`）。
**缺项照着输出里的提示补**，别硬跑：`kpconfig.py` 会给出缺失原因和解决办法。

## 命令一览

```bash
python run.py doctor          # 查环境
python run.py mapping         # 只要页码映射表（不写描述、不导图）
python run.py chapter 4       # 第 4 章的结构化描述（可多章并行，一章一个子 agent）
python run.py desc            # 第 3 章（= chapter 3）
python run.py all             # 映射表 + 所有已登记章节
```

环境变量：`KP_DECKS`（课件目录）、`KP_OCR_ROOT`（OCR Buddy 项目根）、`KP_NODE`、
`KP_CHAPTER`（选章，脚本自己设）。

## 标准流程

### A. 知识点 ↔ 页码映射（可先量产）

1. `python extract.py <课件…> --out out/_work/mapping --no-images` —— 只抽逐页文字
   （教材是扫描件就用 `python extract_book.py 教材.pdf --out out/_work/mapping --pages 90-110`，
   无文本层的页会自动渲染 + 本地 OCR）
2. `python slide_outline.py out/_work/mapping/slides.json` —— 打印「页号 + 该页标题 + 几图几表」
3. 按大纲在 **`mapping.py`** 里填页码（唯一数据源，见下）
4. `python build_mapping.py` → `out/知识点-PPT页码对应表.md`
5. `python verify_outputs.py --mapping`

### B. 某章的结构化描述（一章一个子 agent）

1. `python new_chapter.py --chapter 4 --list-decks 4` 看本章有哪些课件
2. `python new_chapter.py --chapter 4 --seq 61-82 --decks 4.2.1 4.2.2` 生成骨架并登记
3. **派子 agent 填内容**：`agent_spawn(role='worker')`，把 `skills://kp-pipeline/scripts/CHAPTER_BRIEF.md`
   交给它 —— 任务书里写清了输入、产出（`content_chN.py` / `attach_chN.py`）、硬规范、自检与汇报格式
4. 子 agent 回报后：`python run.py chapter 4`，必须看到「复核结果: 通过」

多章可以并行（各章写自己的 `content_chN.py` / `attach_chN.py`，中间产物在 `out/_work/ch<N>/`）。

## `mapping.py` 是页码的唯一数据源

```python
{'seq': 52, 'name': 'PLC循环移位指令', 'desc': True, 'items': [
    {'file': '3.3.1 循环移位指令.pptx', 'kind': 'ppt', 'pages': 'P2-P10',
     'basis': '1.循环移位指令（ROR/ROL 及参数）；2.举例说明'}]},
{'seq': 62, 'name': 'PLC仿真', 'items': [{'file': '教材.pdf', 'kind': 'book',
    'pages': 'P96-P98', 'basis': '…'}]},
{'seq': 61, 'name': '硬件', 'items': [], 'note': '未提供PPT'},      # 未定位也照列
```

- 映射表与主文档的「> 出处：…」都从它生成，**不会不一致**（`verify_outputs.py` 会比对）
- `desc: True` 表示这章已经写了描述；`False` 时映射照样能出，图/表列显示 `—`
- 教材用 `kind: 'book'`，映射表写 `教材 P96-P98`

## 硬规范（会被校验）

- **只写材料里有的**，不编造、不外推；图里文字必须核对原图（OCR 只作提示）
- 公式写 `$LaTeX$`（只写材料里真出现的），渲染时转成纯文本数学；LaTeX 原文进《公式清单.md》并过 KaTeX
- 分点：`1.内容；` `2.内容。`（非末条中文分号、末条中文句号）
- 图/表**不写进正文**，走 `attach_chN.py`（`ref=(课件编号, 页码, 序号)`，`attr` 必须与 `a` 块文本完全一致）
- 描述只在 Markdown 里交付：图片内嵌 data URI、表格单元格 `:---:` 居中、**不用任何原始 HTML**

## 已知边界

- 外围接线图在 PPT 里是嵌入 OLE 对象，导出的是对象预览图（`convert-emf.ps1` 转 PNG）
- 扫描教材的页码用 **PDF 页序号**（与 `mapping.py` 一致）；要记书上印刷页码可加 `--label`
- 平台 Markdown 编辑器对单行长度有上限（实测 8697 字符可用、10640 字符会退化成文字），
  所以 `render_md.py` 把每张内嵌图压到 `MAX_B64_CHARS`（默认 7400）以内：无损 → 调色板量化 → 切块

详细说明见 `skills://kp-pipeline/scripts/README.md`，子 agent 任务书见 `skills://kp-pipeline/scripts/CHAPTER_BRIEF.md`。
