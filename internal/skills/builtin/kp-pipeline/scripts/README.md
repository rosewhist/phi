# kp-pipeline — 课件 → 知识点结构化描述（本地、可复跑，只出 Markdown）

输入：讲稿 PPTX（可多份）+ 知识点清单；输出两份可分别产出的 Markdown：

1. **知识点—材料—页码对应表**（`知识点-PPT页码对应表.md`）——只用材料就能出；
2. **结构化描述**（`第3章_知识点结构化描述.md`）+ 附件图片、公式清单、校验报告。

## 一、命令入口：`run.py`

```bash
cd kp-pipeline

python run.py mapping      # 只要页码映射表（不写描述、不导图；几分钟）
python run.py desc        # 第 3 章的结构化描述（含图/表/公式、附件、公式清单、报告）
python run.py chapter 4    # 第 4 章的结构化描述 —— 可多章并行（一章一个子 agent）
python run.py all          # 映射表 + 所有已登记章节的描述
```

- 两条链互不覆盖：映射链中间产物在 `out/_work/mapping/`，描述链按章分 `out/_work/ch<N>/`
- 每章一个内容文件（`content_chN.py`）+ 一个归挂文件（`attach_chN.py`），
  由 `chapters.py` 登记；**描述一章一个子 agent，见 `CHAPTER_BRIEF.md`**

## 二、教材（扫描件 PDF）

教材一般是**扫描件**（整页图片、没有文本层），所以走 `extract_book.py`：

```bash
python extract_book.py 教材.pdf --out out/_work/book            # 全本
python extract_book.py 教材.pdf --pages 90-110 --out out/_work/book   # 只抽要用的页（快）
python extract_book.py 教材.pdf --no-ocr                        # 只看有没有文本层
python slide_outline.py out/_work/book/slides.json               # 逐页大纲（判页码用）
```

每页先看有没有文本层：有就 `PyMuPDF` 直接取字（快、零误差）；没有（扫描页）就按 200 dpi
渲染成 PNG，交给**本地 PP-OCRv5 中文包**识别（`out/_work/book/book-ocr.json` 存档）。

已用自造的「扫描件 PDF」（1 页文本层 + 2 页整页位图）实测：扫描页 OCR 出的中文与原文一致，
输出格式与 PPT 抽取的 `slides.json` 相同，`slide_outline.py` 直接可读。

页码用 **PDF 页序号**（与 `mapping.py` 一致）；想记书上的印刷页码可加 `--label`
（`slides.json` 里多一个 `label` 字段）。`mapping.py` 里记教材用 `kind: 'book'`，
映射表会写 `教材 P96-P98`。

## 三、按章触发（子 agent）

一章一个子 agent，互不干扰。骨架用脚本生成、内容由子 agent 按任务书填：

```bash
python new_chapter.py --chapter 4 --list-decks 4                # 先看第 4 章有哪些课件
python new_chapter.py --chapter 4 --seq 61-82 --decks 4.2.1 4.2.2 4.3.1 4.3.2
#   → content_ch4.py / attach_ch4.py 骨架 + 在 chapters.py 里登记
# 子 agent 按 CHAPTER_BRIEF.md 填这两个文件（任务书里写明了输入、产出、硬规范、自检、汇报格式）
python run.py chapter 4                                        # 出件 + 校验
```

`CHAPTER_BRIEF.md` 的要点：只写课件里有的、不编造；页码不要自己定（`mapping.py` 是唯一数据源）；
图/表走 `attach_chN.py`（`ref=(课件编号, 页码, 序号)`，`attr` 必须与 `a` 块文本完全一致）；
公式写 `$...$` 过 KaTeX；最后必须跑 `run.py chapter N` 看到「复核结果: 通过」。

## 四、两条链各做什么

### 映射链 `run.py mapping`

| 步骤 | 命令 | 说明 |
| --- | --- | --- |
| ① 抽逐页文字 | `extract.py … --no-images --out out/_work/mapping` | 只抽正文/表格/备注，不导图、不转 EMF |
| ② 逐页大纲 | `slide_outline.py out/_work/mapping/slides.json` | **打印「页号 + 该页标题」一览**，用来判页码（依据列就抄这里） |
| ③ 落页码 | 编辑 `mapping.py` | 知识点 ↔ 材料 ↔ 页码 ↔ 依据，唯一数据源 |
| ④ 出表 | `build_mapping.py` | → `out/知识点-PPT页码对应表.md` |
| ⑤ 校验 | `verify_outputs.py --mapping` | 只校验映射表（行数/页码格式/依据非空/图列表一致）|

`slide_outline.py` 也可单独用：`python slide_outline.py <slides.json> [--deck 3.3.2]`。

### 描述链 `run.py desc`

| 步骤 | 命令 |
| --- | --- |
| ① 抽文字 + 导图 | `extract.py …` |
| ② 图片文字识别 | `node ../OCR-buddy/tools/ocr/ocr.mjs text out/_work/images/*.png --lang zh` |
| ③ 合并 + 分类 | `attach_ocr.py` |
| ④ 写内容（AI）| `content_ch3.py`（正文）、`attach_ch3.py`（图/表归挂）|
| ⑤ 出件 | `make_blocks.py` → `render_md.py`（内嵌图、纯 Markdown 居中）→ `build_mapping.py` |
| ⑥ 校验 + 报告 | `verify-latex.mjs` → `build_reports.py` → `verify_outputs.py` |

## 五、`mapping.py`：页码的唯一数据源

页码/材料来源**只写在 `mapping.py`**，两个消费者都读它，所以不会漂移：

```
mapping.py  ──┬─ build_mapping.py → out/知识点-PPT页码对应表.md
              └─ render_md.py     → 主文档每个知识点的「> 出处：…」
```

一条记录：

```python
{'seq': 52, 'name': 'PLC循环移位指令', 'desc': True, 'items': [
    {'file': '3.3.1 循环移位指令.pptx', 'kind': 'ppt', 'pages': 'P2-P10',
     'basis': '1.循环移位指令（循环右移ROR、循环左移ROL及参数）；2.举例说明；2.数据类型影响'}]},
{'seq': 61, 'name': '硬件', 'items': [], 'note': '未提供PPT'},        # 未定位也照列
{'seq': 62, 'name': 'PLC仿真', 'items': [{'file': '教材.pdf', 'kind': 'book',
    'pages': 'P96-P98', 'basis': '…'}]},                              # 教材也能记
```

- `items` 可多条（跨多份材料时不合并范围，按材料分别写页码）
- `kind`: `ppt`（映射表写 `P2-P10`）/ `book`（写 `教材 P96-P98`）
- `basis`: **依据**，映射表单独一列
- `desc`: 本批是否已产出结构化描述（True 才会要求 `content_ch3.py` 里有对应 h 块）
- 范围可以做整门课（`seq` 1—82）；本批先填 52—60

## 六、脚本分工

| 文件 | 作用 |
| --- | --- |
| `run.py` | 命令入口：`mapping` / `desc` / `chapter <N>` / `all` |
| `chapters.py` | 章节注册表（一章 = 内容文件 + 归挂文件 + 课件 + 输出名）；`KP_CHAPTER` 选章 |
| `extract_book.py` | 教材 PDF → 逐页文字（有文本层直取，扫描页渲染 + 本地 OCR）|
| `new_chapter.py` | 给新的一章生成 `content_chN.py` / `attach_chN.py` 骨架并登记 |
| `CHAPTER_BRIEF.md` | 给子 agent 的章任务书（输入/产出/硬规范/自检/汇报）|
| `mapping.py` | **知识点 ↔ 材料 ↔ 页码 ↔ 依据 的唯一数据源** |
| `build_mapping.py` | 由 `mapping.py` 生成映射表（含「依据 / 图 / 表」列）|
| `slide_outline.py` | 逐页「页号 + 标题」一览，判页码用 |
| `extract.py` | PPTX → 逐页正文/表格/备注/图片（`--no-images` 只抽文字）|
| `convert-emf.ps1` | EMF/WMF 预览图 → PNG（接线图是嵌入对象）|
| `attach_ocr.py` | 图片 OCR 文字挂到页面块 + 粗分类 |
| `content_ch3.py` | 知识点正文（第 52—60 项），公式写 `$LaTeX$` |
| `attach_ch3.py` | 图/表 → 知识点属性的归挂表 |
| `make_blocks.py` | 生成 blocks.json |
| `render_md.py` | 渲染主 Markdown（公式转纯文本、图内嵌、纯 Markdown 居中）|
| `build_probes.py` | 生成探针（图片上限自检、选中效果对照）到 `out/_work/probes/` |
| `build_reports.py` | 校验报告（机器校验 + 文件来源 + 挂载清单 + 纠错）|
| `verify_outputs.py` | 交付前对账；`--mapping` 只校验映射表 |
| `list_figures.py` | 辅助：列出每张图片的页码/类型/上下文（归挂时看）|

## 七、`out/` 目录里的文件（谁是交付物、谁是原料）

```
out/
├── 第3章_知识点结构化描述.md       交付①：结构化描述（图片内嵌；表格单元格居中 :---:，约 0.48 MB）
├── 知识点-PPT页码对应表.md          交付②：知识点 ↔ 材料 ↔ 页码 ↔ 依据 ↔ 图/表
│                                  （**可单独产出**，不依赖描述：python run.py mapping）
├── 附件/图<知识点>-<序号>.png       图片原件 74 张（按图号改名）；主文档已内嵌，留原件备用
├── 公式清单.md                      40 条公式：纯文本 ↔ LaTeX（KaTeX 校验）
├── 校验报告.md                      机器校验 + 文件来源 + 图表挂载清单 + 纠错
└── _work/                          中间产物（不交付）
    ├── images/                     PPT 抽出的原图池 84 个文件（81 PNG + 3 EMF），含 6 张未用装饰插画
    ├── slides.json / deck.json / image-ocr.json / blocks_ch3.json / figure-candidates.json
    ├── mapping/slides.json         映射链的逐页文字（--no-images，不带图）
    └── probes/                     探针小样：图片上限自检.md、选中效果对照测试.md
```

外链图片版 md **已按要求取消**，只交付内嵌版；`附件/` 仍生成（需要单独传图/换图时用）。
`verify_outputs.py` 会检查：外链版文件不存在、正文不出现 `附件/` 相对链接。
探针（`build_probes.py` 生成）放 `_work/probes/`，不进交付区。

## 八、选中效果：结论是用 C 版（纯 Markdown，不用 HTML）

实测结论：平台编辑器里 **原始 HTML 块（`<div align="center">`）会让拖选时屏幕跟着鼠标跑**；
超长 base64 行不是原因（B 版正文全是短行也照样有问题）。所以现在**文档里没有任何 HTML 标签**：
表格用 `:---:` 让单元格内容居中，图片与表格块本身左对齐（块级居中只能靠 HTML，无 Markdown 语法）。
`python build_probes.py` 会把三版小样写到 `out/_work/probes/选中效果对照测试.md` 供复现：

| 版本 | 写法 | 影响 |
| --- | --- | --- |
| A 现状 | `![](data:image/webp;base64,…)` + div 居中 | 正文里出现 2.4 千字符长行 |
| B 引用式 | 正文 `![说明][图52-1]`，payload 放文末 `[图52-1]: data:…` | 正文全是短行；需编辑器支持 CommonMark 引用式图片 |
| C 无 HTML | 图片不套 `div`（表格仍是 `:---:` 居中） | 去掉原始 HTML 行；图片不再居中 |

`render_md.py` 里 `REF_IMAGES = False` 就是 B 版的开关：确认平台支持后改成 `True` 重跑
`render_md.py` 即可（已验证：引用式下 98 张图 + 5 张表都能正常渲染，正文图片行只有 44 字符）。

## 九、内嵌图片为什么会被压/切块（平台单行上限）

平台 Markdown 编辑器对**单行长度**有上限：实测 8697 字符的图片行能渲染，10640 字符的会整行
退化成文字 —— 这就是「部分图片显示不出来」的根因。所以 `render_md.py` 按预算
（`MAX_B64_CHARS = 7400`）逐张压图：

1. 原尺寸**无损 WebP** → 放不下就**调色板量化**（32 → 16 → 8 色，抖动关闭）；
2. 仍放不下（大面积接线图、段码表）→ **切成 2×2 块**，每块保持原分辨率单独内嵌，
   图注标出「大图分 4 块，按 1→4 顺序拼看」。缩尺寸会把 I0.0 / CPU 1215C 这类标注糊掉，切块不丢信息；
3. 报告里的统计：`内嵌图 98 段：最长一行 7478 字符；量化 80 段，切块大图 8 张`。

可读性有实测兜底：把内嵌图解码后重新 OCR，与**原图** OCR 文字比字符保留率（平均 98.2%）；
再用 Chrome 逐张解码 98 段 data URI（98/98 成功）。`verify_outputs.py` 也会卡最长行 ≤ 7600。

`out/_work/probes/图片上限自检.md`（`python build_probes.py`）：5 张图分别是
3947 / 4735 / 7307 / 8655 / 10419 字符，粘贴一次就能定出确切上限。

## 十、交付决定

1. **公式在正文里是纯文本数学**（`OUT=ROR(IN,N)`、`0<t≤25 s`、`N←N−1`），
   因为平台的 Markdown 编辑器不渲染 LaTeX；**LaTeX 原文完整保留在《公式清单.md》**，
   逐条通过 KaTeX 校验。转换表只覆盖实际用到的命令，遇到没覆盖的命令直接报错。
2. **图与表挂在对应知识点下**：`attach_ch3.py` 里每张图/每张表都写明挂到哪个知识点、
   哪个属性、什么说明；渲染时把 PPT 原表转成 Markdown 表、把图片复制成
   `附件/图<知识点号>-<序号>.png`，正文用相对路径引用。找不到对应页/序号会直接报错。
3. **只出 Markdown**：docx / pdf / xlsx 全部不再生成（原 `build_doc/build_pdf/build_index` 已移除）。
4. **编号分点是真列表**：写成 `1. 内容；`（点后**必须有空格**，否则解析器不认成列表，
   几项会连成一段），每项以中文分号收尾、末项用句号；缺标点由 `numbered_item()` 补。
5. **加粗写成 `**名称**：`（冒号在加粗外）**：`**名称：**` 这种「闭合 `**` 前紧跟全角标点」
   的写法在部分解析器里不加粗，把冒号移到外面后处处生效。
6. **「包括」行自成一段**（前后留空行）：紧跟总结段会被 Markdown 合并进同一段，
   加粗行就看不出是一行独立结构。

7. **图片内嵌且单行受预算约束**：每张图压到「单行 ≤ 7400 字符」（见第四节），
   整份 md 约 0.49 MB —— 粘贴进编辑器即可显示，且不会被单行上限截断。
8. **居中只用纯 Markdown，不写原始 HTML**：表格分隔行用 `:---:`（列内容居中，任何解析器都支持）。
   曾用 `<div align="center">` 包图片/表格来做块级居中，但实测平台编辑器里这些 HTML 块会让
   **选中/光标发疯（拖选时屏幕跟着鼠标跑）**，已按 C 版结论去掉。代价：图片与表格块本身
   回到左对齐（块级居中没有 Markdown 语法），表格单元格内容仍然居中。

以上 4—8 条由 `verify_outputs.py` 实检（CommonMark 解析 `<ol><li>`/`<strong>` 数、每组末条句号
其余分号、每张图都是 `data:image/webp;base64,`、**文档里没有任何原始 HTML 标签**、
表格分隔行为 `:---:`、页码对应表与正文一致、无外链版文件），不通过不交付。

## 十一、印刷体公式图（后续章节可能遇到）

本批 6 份讲稿没有印刷体公式图（数学内容都在正文文字与指令框截图里），所以正文公式
全部来自文字转写。如果后续某章确实有公式截图，用同一个工具跑：

```bash
node ../OCR-buddy/tools/ocr/ocr.mjs auto out/images/*.png --lang zh --out out/image-ocr.json
# auto：先按普通文字识别，读不出内容而检测框齐全时判为公式 → pix2text-mfr → LaTeX，
# 并用 KaTeX 校验；校验不过（latexOk=false）就只记图、不写 LaTeX。
```

输出已规整空格（`rac{a}{b}` 而不是 `rac { a } { b }`），可直接粘进 Markdown/LaTeX。

## 十二、已知边界

- 外围接线图是 PPT 里的嵌入对象（OLE/Visio），导出的是对象预览图并放大 1.6 倍，
  线号细节需对照原 PPT 核对；
- 图片文字识别只用于核对，不作为知识点描述来源；
- 总结页反复出现的同一幅插画（540×720）判定为装饰图，不挂载（见 `attach_ch3.DECORATION_FILES`）。
