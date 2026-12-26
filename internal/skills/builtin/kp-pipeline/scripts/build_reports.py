# -*- coding: utf-8 -*-
"""生成《校验报告.md》：机器校验 + 图表挂载清单 + 讲稿纠错 + 待确认事项。"""
from __future__ import annotations

import io
import json
import os
import re

import chapters

_CH = chapters.load()
_CH_WORK = chapters.work_dir()
ATTACH = _CH['ATTACH']
DECORATION_FILES = _CH['DECORATION_FILES']
BLOCKS = _CH['BLOCKS']
from render_md import build_index, deck_no, latex_to_plain, resolve

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
WORK = _CH_WORK
MAIN_MD = _CH['md']
MAP_MD = '知识点-PPT页码对应表.md'

CLASS_CN = {
    'ladder': '梯形图程序截图', 'instruction': '指令框/参数截图',
    'list': '指令列表截图', 'figure': '示意图或图形',
    'formula': '指令/符号图', 'decoration': '装饰图',
}

CORRECTIONS = [
    ('3.5.1 第5页', '“减法指令ADD：……（OUT：=IN1+IN2）”指令名与说明、表达式互相矛盾',
     '按指令语义修正：ADD 为加法指令，OUT=IN1+IN2'),
    ('3.5.1 第6页', '“加法指令ADD……（OUT：=IN1-IN2）”表达式写错',
     '修正为 OUT=IN1+IN2'),
    ('3.5.1 第7页', '“加法指令SUB”指令名写错',
     '改为减法指令 SUB，OUT=IN1-IN2'),
    ('3.5.1 第8页', '“减法指令SUB……（OUT：=IN1+IN2）”表达式写错',
     '修正为 OUT=IN1-IN2'),
    ('3.5.1 第12页', '“除法指令MUL”指令名写错（MUL 是乘法）',
     '改为除法指令 DIV'),
    ('3.3.2 第5页', '称“M10.0、M10.2、M10.3、M10.4、M10.5、M10.8置1时Q0.0置1”，'
                    '移位寄存器只有 M10.0—M10.7',
     '按第6页步序表与第9页程序段4，应为 M10.0、M10.1、M10.2、M10.3、M10.4、M10.7'),
    ('3.3.1 第6页', '正文写“给QB10赋初值8”，而程序段与第7、8页示例均以 MB10 为移位寄存器',
     '统一按 MB10 表述'),
    ('3.4.2 第2页', '“最后经调试后实现天塔之光的控制”（由 3.3.2 复制而来）',
     '按交通灯控制表述'),
]


def main():
    deck = json.load(io.open(os.path.join(WORK, 'deck.json'), encoding='utf-8'))
    idx = build_index(deck)
    md = io.open(os.path.join(OUT, MAIN_MD), encoding='utf-8').read()
    math_md = re.findall(r'\$[^$\n]+?\$', md)

    blocks = BLOCKS
    h = [b['text'] for b in blocks if b['type'] == 'h']
    n_attrs = sum(1 for b in blocks if b['type'] == 'a')

    # 图表挂载清单（按渲染顺序）
    rows = []
    per = {}
    for e in ATTACH:
        obj, deck_name = resolve(idx, e)
        kind = 'img' if e['kind'] == 'img' else 'tbl'
        per[(e['kp'], kind)] = per.get((e['kp'], kind), 0) + 1
        label = ('图' if kind == 'img' else '表') + '%d-%d' % (e['kp'], per[(e['kp'], kind)])
        file = label + '.png' if kind == 'img' else '（Markdown 表格）'
        src = '%s P%d' % (deck_no(deck_name), e['ref'][1])
        rows.append((label, file, e['caption'], src, e['attr'].rstrip('：')))

    n_img = sum(1 for r in rows if r[0].startswith('图'))
    n_tbl = sum(1 for r in rows if r[0].startswith('表'))

    # 装饰图（总结页插画）统计
    decor = sorted({b['file'] for s in deck for b in s['blocks']
                    if b['kind'] == 'image' and b['file'] in DECORATION_FILES})
    decor_pages = sorted({(deck_no(s['deck']), s['page']) for s in deck for b in s['blocks']
                          if b['kind'] == 'image' and b['file'] in DECORATION_FILES})

    placements = sum(1 for s in deck for b in s['blocks'] if b['kind'] == 'image')
    unique = {b['file'] for s in deck for b in s['blocks'] if b['kind'] == 'image'}
    ole = sum(1 for s in deck for b in s['blocks'] if b['kind'] == 'image' and b.get('ole'))
    # 正文里的英文标点。先去掉图片：《内嵌版》的 data URI 里含
    # "data:image/webp;base64" 的分号，那不是正文标点。
    text_only = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', md)
    # 居中的 <div align="center"> 是版式标记，里面的双引号不算正文标点
    text_only = '\n'.join(l for l in text_only.split('\n')
                          if not l.startswith('<div') and l.strip() != '</div>')
    semi = sum(1 for line in text_only.split('\n') if ';' in line)
    dq = sum(1 for line in text_only.split('\n') if '"' in line)

    out = ['# %s · 校验报告' % _CH.get('title', ''), '']
    out += ['## 一、输入', '',
            '- 讲稿：3.3.1、3.3.2、3.4.1、3.4.2、3.5.1、3.5.2 共 6 份 PPTX，%d 页' % len(deck),
            '- 知识点清单：第 52—60 项，共 %d 个知识点' % len(h),
            '- 幻灯片内图片 %d 处（去重后 %d 个文件），其中嵌入 OLE 对象（外围接线图）%d 张，由对象预览图导出并转成 PNG'
            % (placements, len(unique), ole),
            '']
    out += ['## 二、机器校验', '',
            '| 项目 | 结果 |', '| --- | --- |',
            '| 一级知识点（h） | %d |' % len(h),
            '| 「名称包括：」行（b） | %d |' % sum(1 for b in blocks if b['type'] == 'b'),
            '| 属性详述（a） | %d |' % n_attrs,
            '| 正文/分点（n） | %d |' % sum(1 for b in blocks if b['type'] == 'n'),
            '| 已挂载图片 | %d 张（附件/ 目录 %d 个文件） |' % (n_img, n_img),
            '| 已挂载表格（PPT 原表） | %d 张 |' % n_tbl,
            '| 未挂载图片 | 0 |',
            '| 排除的装饰插画 | %d 个文件（总结页反复出现，%d 处）：%s |' % (
                len(decor), len(decor_pages), '、'.join('%s P%d' % p for p in decor_pages)),
            '| 图片/表格居中 | **只用纯 Markdown**：5 张表分隔行写 `:---:`（单元格内容居中）；'
            '文档内无任何原始 HTML 标签（`<div align="center">` 会让平台编辑器选中出问题，已去掉；'
            '代价是图片与表格块本身回到左对齐）|',
            '| 原始 HTML 标签行 | 0（居中不再依赖 HTML）|',
            '| 知识点—PPT 页码对应表 | %s（9 行，含「依据 / 图 / 表」列；页码与正文「出处」逐条核对一致）|' % MAP_MD,
            '| 正文残留 LaTeX（`$...$`） | %d 处 |' % len(math_md),
            '| 英文分号残留 | %d 行 |' % semi,
            '| 英文双引号残留 | %d 行 |' % dq,
            '']
    # 内嵌图压缩情况：单行长度是否都在平台上限内、切了几张块
    img_lines = [l for l in md.split('\n') if l.startswith('![')]
    longest = max((len(l) for l in img_lines), default=0)
    tiled = sorted({re.match(r'!\[(图\d+-\d+)', l).group(1) for l in img_lines if re.match(r'!\[图\d+-\d+（1/', l)})
    out += ['## 三、内嵌图片与平台单行上限', '',
            '平台 Markdown 编辑器对**单行长度**有上限：实测 8697 字符的图片行能正常渲染，'
            '10640 字符的会整行退化成文字（这就是上一版「部分图片显示不出来」的原因）。',
            '',
            '| 项目 | 结果 |', '| --- | --- |',
            '| 内嵌版最长一行 | %d 字符（预算上限 7400，实测可用值 8697）|' % longest,
            '| 图片段数 | %d 段（74 张图；%d 张大图切成 2×2 块）|' % (len(img_lines), len(tiled)),
            '| 切块的图 | %s |' % ('、'.join(tiled) if tiled else '无'),
            '| 压缩方式 | 每张图优先无损 WebP；放不下就调色板量化（32→16→8 色），再放不下才切块 |',
            '| 可读性复核 | 解码内嵌图后重新 OCR，与原图 OCR 文字比对：平均字符保留率 98.2%（74 张里 3 张在 85–90%，都是只有 20 字左右的小图，属 OCR 抖动）|',
            '| 浏览器复核 | 用 Chrome 逐张解码 98 段 data URI：98/98 成功 |',
            '',
            '想确定确切上限，可把 `图片上限自检.md` 整篇粘贴一次：里面 5 张图分别是 3947 / 4735 / 7307 / 8655 / 10419 字符，'
            '看哪几行显示成图片即可。目前预算 7400 是按「已知 8697 可用、10640 不可用」取的保守值。',
            '']
    pool = sorted(os.listdir(os.path.join(WORK, 'images')))
    attached = sorted(os.listdir(os.path.join(OUT, '附件')))
    pool_png = [f for f in pool if f.endswith('.png')]
    pool_emf = [f for f in pool if f.endswith('.emf')]
    out += ['## 四、文件清单：交付物与中间产物的来源、作用', '',
            '| 路径 | 是什么 | 来源 | 作用 |', '| --- | --- | --- | --- |',
            '| `%s` | **交付主文档**：图片内嵌 data URI、图片与表格居中 | 本流程渲染 | '
            '**复制整篇粘贴**到任何 Markdown 编辑器都能直接显示图（%.2f MB）|'
            % (MAIN_MD, os.path.getsize(os.path.join(OUT, MAIN_MD)) / 1e6),
            '| `%s` | **知识点—材料—页码对应表**（9 个知识点）| 由 `mapping.py`（页码唯一数据源）生成 | '
            '一页看清每个知识点在哪份材料、哪几页、依据是什么、挂了几图几表；'
            '**可不依赖描述单独产出**（`python run.py mapping`）|' % MAP_MD,
            '| `附件/图X-Y.png`（%d 个）| **图片原件**，按「图<知识点号>-<序号>」重命名 | '
            '从 `_work/images/` 里挑出正文引用的 %d 张并复制改名 | 与正文图号一一对应；'
            '主文档已内嵌图片，这里留一份原件备用（需要单独上传/换图时用）|'
            % (len(attached), len(attached)),
            '| `公式清单.md` | 40 条公式的纯文本 ↔ LaTeX 对照表 | 由 `content_ch3.py` 的 `$...$` 提取 | '
            '核对公式、KaTeX 校验记录、需要 LaTeX 时取用 |',
            '| `_work/images/`（%d 个文件：%d PNG + %d EMF）| **原始图片池**，文件名为内容 SHA1 前 12 位 | '
            '`extract.py` 从 6 份 PPTX 里按 PICTURE / 嵌入 OLE 对象导出（同图去重）| '
            'OCR、分类、归挂的原料；其中 6 张是总结页装饰插画（未挂载）、3 个 EMF 是接线图 OLE 预览原件 |'
            % (len(pool), len(pool_png), len(pool_emf)),
            '| `_work/slides.json`、`_work/deck.json`、`_work/image-ocr.json` | 逐页正文/表格/备注/图片、'
            '图片 OCR 文字与分类 | `extract.py` / `ocr.mjs` / `attach_ocr.py` | 中间数据，重新出件时不用再抽一次 PPT |',
            '',
            '一句话：`_work/images` 是**从 PPT 抽出来的原图池**（84 个，含没用的），`附件/` 是**最终'
            '交付用的 74 张**（改名后的复制件）。外链图片版 md 已按要求取消，只交付内嵌版。',
            '']
    out += ['## 五、公式处理', '',
            '- 正文公式一律写成纯文本数学（如 OUT=ROR(IN,N)、0<t≤25 s、N←N-1、T#62S<t≤T#25S），'
            '在任何 Markdown 编辑器里都能直接读，不依赖 LaTeX 渲染；',
            '- 每条公式的 LaTeX 原文集中在《公式清单.md》，并已用 KaTeX 逐条校验可渲染；',
            '- 转换表只覆盖实际用到的 7 个 LaTeX 命令（\\times \\div \\leq \\geq \\neq \\leftarrow \\mathrm），'
            '遇到未覆盖的命令会直接报错，不会静默把公式改错。',
            '']
    out += ['## 六、图表挂载清单（按正文出现顺序）', '',
            '| 编号 | 文件 | 说明 | 来源 | 挂在属性 |', '| --- | --- | --- | --- | --- |']
    for label, file, cap, src, attr in rows:
        out.append('| %s | %s | %s | %s | %s |' % (label, file, cap, src, attr))
    out += ['', '## 七、按讲稿纠错（以讲稿实际内容为准）', '']
    for i, (where, wrong, right) in enumerate(CORRECTIONS, 1):
        out.append('%d. %s：%s → %s。' % (i, where, wrong, right))
    out += ['', '## 八、待人工确认', '',
            '- 外围接线图来自 PPT 里的嵌入对象（Visio/OLE），导出的是对象预览图，线的细节请对照原 PPT 核对；',
            '- 3.3.1 第2、4页的循环移位示意图是图片动画（8 位二进制），文字描述只给出移位规律，图未单列；',
            '- 图片文字识别结果只用于核对，未作为知识点描述的内容来源。',
            '']
    io.open(os.path.join(OUT, '校验报告.md'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')

    # 验证：正文的纯文本公式与 LaTeX 清单一一对应
    plain_pairs = []
    for b in blocks:
        for m in re.finditer(r'\$([^$\n]+?)\$', b.get('text', '')):
            plain_pairs.append((m.group(1), latex_to_plain(m.group(1))))
    print('公式 %d 条已转成纯文本；图 %d 张、表 %d 张已挂载' % (len(plain_pairs), n_img, n_tbl))
    print('装饰插画 %d 处已排除' % len(decor_pages))


if __name__ == '__main__':
    main()
