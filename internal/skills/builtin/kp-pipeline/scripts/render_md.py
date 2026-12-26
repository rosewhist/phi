# -*- coding: utf-8 -*-
"""把 blocks + 图表归挂表 渲染成一份可粘贴的 Markdown（唯一交付格式）。

  1. 逐条解析本章归挂表（attach_chN.py）的 ref（找不到就报错，不静默漏图）；
  2. 公式在正文里转成纯文本数学（编辑器不渲染 LaTeX 也能看），
     LaTeX 原文仍完整保留在 公式清单.md 里；
  3. 图片复制到 附件/ 目录，文件名带知识点序号和说明，Markdown 里用相对路径引用。
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil

from PIL import Image

import chapters

_CH = chapters.load()
ATTACH = _CH['ATTACH']
DECORATION_FILES = _CH['DECORATION_FILES']
BLOCKS = _CH['BLOCKS']
from mapping import MAPPING as MAPPING_ROWS, ref_text, short_name

MAPPING_BY_SEQ = {m['seq']: m for m in MAPPING_ROWS}

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
WORK = chapters.work_dir()                 # 中间产物：out/_work/ch<N>（slides/deck/image-ocr + 原始图片池）
ATTACH_DIR = os.path.join(OUT, '附件')      # 交付图片（按图号重命名）

# 交付的 Markdown：图片内嵌为 data URI → 复制/粘贴到任何 Markdown 编辑器都能直接显示。
# （外链图片版已按要求取消；附件/ 仍生成，供需要在平台上手工传图时使用）
MAIN_MD = _CH['md']           # 每章一个输出文件（见 chapters.py）


# 居中只用 **纯 Markdown**：表格分隔行写 `:---:`（列内容居中，任何解析器都支持）。
# 不再用 `<div align="center">` 包图片/表格 —— 实测平台的编辑器里，这些原始 HTML 块
# 会让选中/光标行为出问题（拖选时屏幕跟着鼠标跑）。代价是图片与表格块本身回到左对齐
# （块级居中只能靠 HTML，没有 Markdown 语法），表格单元格内容仍然居中。

# 内嵌图片的压缩统计：每张图的 (图号, 缩放比例 / 色数 / 字节数)
EMBED_STATS: list[tuple[str, dict]] = []

# 图片写法开关（默认关）：True = 引用式，正文只写 ![说明][图52-1]、data URI 统一放文末定义。
# 好处是正文全是短行，在编辑器里选中/移动光标不被 7 千字符的 base64 行干扰；
# 代价是要求编辑器支持 CommonMark 的引用式图片（markdown-it / Typora / VSCode 都支持）。
# 待平台确认支持后再打开（对照样例见 out/选中效果对照测试.md 的 B 版）。
REF_IMAGES = False
REF_DEFS: list[str] = []



# 平台的 Markdown 编辑器对**单行长度**有上限：实测 8697 字符的图片行能渲染，
# 10640 字符的会整行退化成文字。所以每张内嵌图的 data URI 必须塞进预算内
# （取 7800 字符，留出余量），否则就是「部分图片显示不出来」。
# base64 长度 ≈ 4/3 × 字节数 → 图片文件预算 ≈ 5800 字节。
MAX_B64_CHARS = 7400


def _webp_bytes(im: Image.Image, colors: int | None) -> bytes:
    """按 colors=None 做无损 WebP，否则先做调色板量化（抖动关闭）再无損存。

    截图是平涂色 + 硬边文字，调色板量化能把体积压到 1/4 而 OCR 仍能认出
    97% 以上的字符（用 OCR 对比过原图），比有损 WebP 更保文字锐度。
    """
    buf = io.BytesIO()
    if colors is None:
        im.save(buf, format='WEBP', lossless=True, method=6)
    else:
        im.quantize(colors=colors, method=Image.MEDIANCUT, dither=Image.NONE) \
          .save(buf, format='WEBP', lossless=True, method=6)
    return buf.getvalue()


def embed_images(path: str) -> list[tuple[str, dict]]:
    """PNG → 尽量保真的 WebP → 受单行长度上限约束的 data URI（可能多于 1 张）。

    优先级（都在预算 7800 字符内）：
      ① 原尺寸无损 → 32 色 → 16 色 → 8 色
      ② 仍放不下（大面积示意图）：**切成 2×2 块**，每块保持原分辨率单独内嵌。
         缩尺寸会把接线图上的 I0.0 / CPU 1215C 这类标注糊掉，切块不丢信息；
         实在还有超预算的块，再逐级放大切分格数。
    """
    with Image.open(path) as src:
        im = src.convert('RGB')
    budget = MAX_B64_CHARS * 3 // 4          # base64 字符数换回字节预算

    # ① 原尺寸，逐级降色
    for colors in (None, 32, 16, 8):
        data = _webp_bytes(im, colors)
        if len(data) <= budget:
            return [(_uri(data), {'scale': 1.0, 'colors': colors or '无损', 'bytes': len(data)})]

    # ② 切成 rows×cols 块，每块原分辨率、8 色（必要时 16 色优先）
    for rows, cols in ((2, 2), (3, 2), (3, 3), (4, 4)):
        tiles = []
        ok_all = True
        for r in range(rows):
            for c in range(cols):
                box = (c * im.width // cols, r * im.height // rows,
                       (c + 1) * im.width // cols, (r + 1) * im.height // rows)
                tile = im.crop(box)
                picked = None
                for colors in (16, 8):
                    data = _webp_bytes(tile, colors)
                    if len(data) <= budget:
                        picked = (data, colors)
                        break
                if picked is None:      # 这一块还是太大 → 换更细的切分
                    ok_all = False
                    break
                data, colors = picked
                tiles.append((_uri(data), {'scale': 1.0, 'colors': colors,
                                           'bytes': len(data), 'tile': (r + 1, c + 1),
                                           'grid': (rows, cols)}))
            if not ok_all:
                break
        if ok_all:
            return tiles

    # ③ 兜底：8 色 0.5 缩小（正常走不到，收尾校验会报出来）
    small = im.resize((max(1, round(im.width * 0.5)), max(1, round(im.height * 0.5))), Image.LANCZOS)
    data = _webp_bytes(small, 8)
    return [(_uri(data), {'scale': 0.5, 'colors': 8, 'bytes': len(data), 'overflow': True})]


def _uri(data: bytes) -> str:
    return 'data:image/webp;base64,' + base64.b64encode(data).decode('ascii')

# ── LaTeX → 纯文本数学 ───────────────────────────────────────────────────────
# 只映射 content_chN.py 实际用到的命令；遇到未覆盖的命令直接报错，
# 免得公式被悄悄改错。
SYMBOLS = {
    '\\times': '×', '\\div': '÷', '\\leq': '≤', '\\geq': '≥', '\\neq': '≠',
    '\\leftarrow': '←', '\\rightarrow': '→', '\\approx': '≈', '\\pm': '±',
    '\\sqrt': '√', '\\pi': 'π', '\\alpha': 'α', '\\beta': 'β', '\\Sigma': 'Σ',
    '\\sum': 'Σ', '\\int': '∫', '\\cdot': '·', '\\infty': '∞',
}


# 命令表按长度倒序拼成一个正则：\neq 必须优先于 \n 匹配，且不能把后面的
# 字母吞进来（IN1\neqIN2 里 \neq 后面紧跟的就是 IN2）。
_CMD_RE = re.compile('|'.join(re.escape(k) for k in sorted(SYMBOLS, key=len, reverse=True)))


def latex_to_plain(latex: str) -> str:
    s = latex
    # \mathrm{X} → X（可嵌套）
    for _ in range(3):
        new = re.sub(r'\\mathrm\s*\{([^{}]*)\}', r'\1', s)
        if new == s:
            break
        s = new
    # 显式空格 \ 与 \, \; \! 等
    s = s.replace('\\ ', ' ').replace('\\,', ' ').replace('\\;', ' ').replace('\\!', '')
    # LaTeX 转义字符：\# \% \& \_ \{ \} → 原字符（T#62S 这类记法）
    for a, b in (('\\#', '#'), ('\\%', '%'), ('\\&', '&'), ('\\_', '_'),
                 ('\\{', '{'), ('\\}', '}')):
        s = s.replace(a, b)
    s = _CMD_RE.sub(lambda m: SYMBOLS[m.group(0)], s)
    leftover = re.findall(r'\\[A-Za-z]+', s)
    if leftover:
        raise ValueError('未覆盖的 LaTeX 命令: %s (来自 %r)' % (leftover, latex))
    if '\\' in s:
        raise ValueError('残留反斜杠: %r' % latex)
    s = s.replace('{', '').replace('}', '')
    return re.sub(r'\s+', ' ', s).strip()


MATH_RE = re.compile(r'\$([^$\n]+?)\$')


def plain_math(text: str) -> str:
    return MATH_RE.sub(lambda m: latex_to_plain(m.group(1)), text)


# ── 解析 ref ────────────────────────────────────────────────────────────────
def deck_no(name: str) -> str:
    """讲稿编号：文件名前缀里的 3.3.1 / 3.4.1 等（有的文件名编号后没有空格）。"""
    m = re.match(r'(\d+(?:\.\d+)*)', name)
    return m.group(1) if m else name


def build_index(deck):
    """(deck编号, page) → {'img': [block,…], 'tbl': [block,…]}（img 只算非装饰）。"""
    idx = {}
    for s in deck:
        key = (deck_no(s['deck']), s['page'])
        imgs = [b for b in s['blocks'] if b['kind'] == 'image' and b['class'] != 'decoration']
        tbls = [b for b in s['blocks'] if b['kind'] == 'table']
        idx[key] = {'img': imgs, 'tbl': tbls, 'deck': s['deck'],
                    'title': [b['text'] for b in s['blocks'] if b['kind'] == 'text']}
    return idx


def resolve(idx, entry):
    deck_no, page, n = entry['ref']
    slot = idx.get((deck_no, page))
    if not slot:
        raise KeyError('找不到页面 %s P%s（%s）' % (deck_no, page, entry['caption']))
    pool = slot['img'] if entry['kind'] == 'img' else slot['tbl']
    i = n - 1 if entry['kind'] == 'img' else n
    if not (0 <= i < len(pool)):
        raise KeyError('页面 %s P%s 只剩 %d 个%s，取不到第 %s 个（%s）' % (
            deck_no, page, len(pool), '图片' if entry['kind'] == 'img' else '表格', n, entry['caption']))
    return pool[i], slot['deck']


# ── 加粗写法 ────────────────────────────────────────────────────────────────
# `**任务描述：**` 这种「闭合 ** 前面紧跟全角标点」的写法，部分 Markdown 解析器
# 不认（冒号被当作标点，闭合定界符不再是右向），于是整行不加粗。把冒号放到
# 加粗外面（`**任务描述**：`）后，闭合 ** 前面是汉字，任何解析器都能识别。
COLON = '：'


def bold_heading(text: str) -> str:
    """把「名称：」渲染成 `**名称**：`（冒号不进加粗）。"""
    t = text.strip()
    if t.endswith(COLON):
        return '**' + t[: -len(COLON)] + '**' + COLON
    if t.endswith(':'):
        return '**' + t[:-1] + '**' + COLON
    return '**' + t + '**'


def numbered_item(text: str, last: bool) -> str:
    """分点 → Markdown 有序列表项。

    必须写成 `1. 内容`（点后有空格），否则解析器不认为这是列表，几项会连成
    一段；每项以中文分号收尾，末项用句号（缺了就在渲染时补上）。
    """
    t = plain_math(text).strip()
    m = re.match(r'^(\d+)\.\s*(.*)$', t)
    if not m:
        return t
    num, body = m.group(1), m.group(2).rstrip()
    if not body.endswith(('；', '。')):
        body += '。' if last else '；'
    return '%s. %s' % (num, body)


def md_table(rows):
    """PPT 表格 → Markdown 表格（合并单元格的空单元格补空串，去掉纯空行表头）。

    分隔行用 `:---:`：Markdown 标准语法里把每列内容居中（任何解析器都支持），
    再在外面套一层居中的 div，表格块本身也居中。
    """
    body = [['' if c is None else str(c).strip() for c in r] for r in rows]
    width = max(len(r) for r in body)
    body = [r + [''] * (width - len(r)) for r in body]
    head, rest = body[0], body[1:]
    if not any(h.strip() for h in head):
        # PPT 首行是合并单元格（留空）→ 用第一行数据当表头
        head, rest = rest[0], rest[1:]
    def esc(c):
        return c.replace('|', '｜').replace('\n', ' ').strip()
    out = ['| ' + ' | '.join(esc(c) for c in head) + ' |',
           '| ' + ' | '.join(':---:' for _ in head) + ' |']
    for r in rest:
        if not any(c.strip() for c in r):
            continue
        out.append('| ' + ' | '.join(esc(c) for c in r) + ' |')
    return '\n'.join(out)


class Writer:
    """按 Markdown 规则留空行：标题/加粗/段落/列表前后各一个空行，
    列表项之间不空行；「包括」行紧跟总结段（用户既定规范）。"""

    def __init__(self):
        self.out = []
        self.kind = None

    def _blank(self):
        if self.out and self.out[-1] != '':
            self.out.append('')

    def block(self, kind, text):
        """段落型块：前后空行（h / a / para / 图 / 表）。"""
        self._blank()
        self.out.append(text)
        self.kind = kind

    def after_para(self, text):
        """紧跟上一段、不留空行的加粗行（b：名称包括：）。"""
        self.out.append(text)
        self.kind = 'bold_nogap'

    def item(self, text):
        """列表项：列表开始前空一行，项与项之间不空行。"""
        if self.kind != 'list':
            self._blank()
        self.out.append(text)
        self.kind = 'list'

    def text(self):
        return '\n'.join(self.out).rstrip() + '\n'


def render(deck, idx):
    """渲染交付用的 Markdown：图片内嵌，图片与表格都居中。"""

    # 归挂表按 (kp, attr) 分组，保持声明顺序
    by_attr = {}
    for e in ATTACH:
        by_attr.setdefault((e['kp'], e['attr']), []).append(e)

    w = Writer()
    fig_no = 0
    tbl_no = 0
    per_kp = {}  # (kp, 'img'|'tbl') → 编号（图53-1 这类，与附件文件名一致）
    # 抬头按章生成：课程名/章名来自 chapters.py 与 mapping.py，不写死第 3 章
    seqs = [m['seq'] for m in MAPPING_ROWS
            if _CH.get('seq') and _CH['seq'][0] <= m['seq'] <= _CH['seq'][1]]
    src_files = []
    for m in MAPPING_ROWS:
        if not seqs or not (_CH['seq'][0] <= m['seq'] <= _CH['seq'][1]):
            continue
        for it in m.get('items', []):
            code = short_name(it['file']) or it['file']
            if it.get('kind') != 'book' and code not in src_files:
                src_files.append(code)
    w.out += ['# %s · 知识点结构化描述' % _CH.get('title', ''), '']
    if src_files:
        w.out.append('> 内容来源：%s 共 %d 份讲稿。' % ('、'.join(src_files), len(src_files)))
    if seqs:
        w.out.append('> 知识点序号沿用《知识点清单》（第 %d—%d 项）。' % (min(seqs), max(seqs)))
    w.out += ['> 正文公式用纯文本数学（编辑器不渲染 LaTeX 也能读），LaTeX 原文见《公式清单.md》。',
              '> 图与表已挂在对应知识点下，图片与表格内嵌在文档里（复制粘贴即可显示）。',
              '']
    w.kind = 'h'

    used_attrs = set()
    kp_no = None
    cur_attr = None
    emitted = []

    def render_attach(kp, attr):
        nonlocal fig_no, tbl_no
        for e in by_attr.get((kp, attr), []):
            used_attrs.add((kp, attr))
            obj, deck_name = resolve(idx, e)
            src = '%s P%d' % (deck_no(deck_name), e['ref'][1])
            if e['kind'] == 'img':
                fig_no += 1
                per_kp[(kp, 'img')] = per_kp.get((kp, 'img'), 0) + 1
                label = '图%d-%d' % (kp, per_kp[(kp, 'img')])
                # 短文件名：中文标点/空格在 Markdown 链接里要转义，短名最稳
                dest = label + '.png'
                shutil.copyfile(os.path.join(WORK, 'images', obj['file']),
                                os.path.join(ATTACH_DIR, dest))
                emitted.append(dest)
                parts = embed_images(os.path.join(ATTACH_DIR, dest))
                imgs = []
                for k, (uri, meta) in enumerate(parts, 1):
                    EMBED_STATS.append((label, meta))
                    suffix = '（%d/%d）' % (k, len(parts)) if len(parts) > 1 else ''
                    alt = '%s%s %s' % (label, suffix, e['caption'])
                    if REF_IMAGES:
                        # 引用式：正文只留短行，payload 统一放文末定义
                        rid = '%s%s' % (label, '' if len(parts) == 1 else '-%d' % k)
                        REF_DEFS.append('[%s]: %s' % (rid, uri))
                        imgs.append('![%s][%s]' % (alt, rid))
                    else:
                        imgs.append('![%s](%s)' % (alt, uri))
                note = '　（大图分 %d 块，按 1→%d 顺序拼看）' % (len(parts), len(parts)) if len(parts) > 1 else ''
                caption = '*%s　%s（%s）%s*' % (label, e['caption'], src, note)
                # 图片各占一段（切块的大图是连续几张），图注跟在后面
                for one in imgs:
                    w.block('img', one)
                w.block('caption', caption)
            else:
                tbl_no += 1
                per_kp[(kp, 'tbl')] = per_kp.get((kp, 'tbl'), 0) + 1
                label = '表%d-%d' % (kp, per_kp[(kp, 'tbl')])
                caption = '*%s　%s（%s）*' % (label, e['caption'], src)
                # 表标题 + 表格；单元格内容居中由 md_table 的 :---: 负责
                w.block('caption', caption)
                w.block('tbl', md_table(obj['rows']))

    for i, blk in enumerate(BLOCKS):
        typ = blk['type']
        text = blk.get('text', '')
        if typ == 'h':
            if kp_no is not None and cur_attr is not None:
                render_attach(kp_no, cur_attr)
            kp_no = int(re.match(r'^(\d+)\.', text).group(1))
            cur_attr = None
            # 出处取自 mapping.py（页码的唯一数据源），不再从描述内容里读
            rec = MAPPING_BY_SEQ.get(kp_no)
            ref = ref_text(rec) if rec else ''
            w.block('h', '## ' + plain_math(text))
            w._blank()
            w.out.append('> 出处：' + (ref or '未定位'))
            w.kind = 'h'
            continue
        if typ == 'b':
            if cur_attr is not None:
                render_attach(kp_no, cur_attr)
                cur_attr = None
            # 自成一段：Markdown 里若不留空行，这一行会被合并进总结段。
            w.block('b', bold_heading(plain_math(text)))
            continue
        if typ == 'a':
            if cur_attr is not None:
                render_attach(kp_no, cur_attr)
            cur_attr = text
            w.block('a', bold_heading(plain_math(text)))
            continue
        t = plain_math(text)
        if re.match(r'^\d+\.', t):
            # 末条用句号：下一条不是同组的编号分点即为末条
            nxt = BLOCKS[i + 1] if i + 1 < len(BLOCKS) else None
            nxt_num = re.match(r'^(\d+)\.', nxt.get('text', '')) if nxt and nxt['type'] == 'n' else None
            cur_num = int(re.match(r'^(\d+)\.', t).group(1))
            last = not (nxt_num and int(nxt_num.group(1)) == cur_num + 1)
            w.item(numbered_item(t, last))
        elif re.match(r'^（\d+）', t):
            w.item('  - ' + t)
        else:
            w.block('para', t)
    if kp_no is not None and cur_attr is not None:
        render_attach(kp_no, cur_attr)

    text = w.text()
    if REF_DEFS:
        # 引用式：payload 定义统一放文末（编辑器一般不显示；正文保持短行）
        text += '\n' + '\n'.join(REF_DEFS) + '\n'
    return text, fig_no, tbl_no, used_attrs, emitted


def main():
    deck = json.load(io.open(os.path.join(WORK, 'deck.json'), encoding='utf-8'))
    idx = build_index(deck)

    os.makedirs(ATTACH_DIR, exist_ok=True)
    for f in os.listdir(ATTACH_DIR):
        os.remove(os.path.join(ATTACH_DIR, f))

    # 只有一份交付 Markdown（外链图片版已取消）
    inline_text, fig_no, tbl_no, used_attrs, emitted = render(deck, idx)
    path = os.path.join(OUT, MAIN_MD)
    io.open(path, 'w', encoding='utf-8', newline='\n').write(inline_text)
    print('已生成: %s  (%.2f MB)' % (MAIN_MD, os.path.getsize(path) / 1e6))
    # 旧版外链图片版若还在，删掉（现在只交付内嵌版）
    stale = os.path.join(OUT, _CH['md'].replace('.md', '（外链图片版）.md'))
    if os.path.exists(stale):
        os.remove(stale)

    print('图 %d 张、表 %d 张已挂载；附件目录 %d 个文件' % (fig_no, tbl_no, len(emitted)))

    # 内嵌图压缩统计：单行是否都在预算内、有几张降了色/缩了尺寸
    if EMBED_STATS:
        longest = max(len(l) for l in inline_text.split('\n') if l.startswith('!['))
        scaled = [(l, m) for l, m in EMBED_STATS if m['scale'] < 1.0]
        tiles = {}
        for l, m in EMBED_STATS:
            if 'grid' in m:
                tiles[l] = m['grid']
        quant = [(l, m) for l, m in EMBED_STATS if m['colors'] != '无损']
        over = [(l, m) for l, m in EMBED_STATS if m.get('overflow')]
        print('内嵌图 %d 段：最长一行 %d 字符（上限 %d）；量化 %d 段，缩小 %d 段，切块大图 %d 张，超预算 %d 段'
              % (len(EMBED_STATS), longest, MAX_B64_CHARS, len(quant), len(scaled), len(tiles), len(over)))
        for l, g in tiles.items():
            print('   切块 %s：%d×%d' % (l, g[0], g[1]))
        for l, m in scaled:
            print('   缩小 %s：scale=%.2f colors=%s %d 字节' % (l, m['scale'], m['colors'], m['bytes']))
        for l, m in over:
            print('   [警告] 仍超预算：%s' % l)
    by_attr = {}
    for e in ATTACH:
        by_attr.setdefault((e['kp'], e['attr']), []).append(e)
    unused = [k for k in by_attr if k not in used_attrs]
    if unused:
        print('[警告] 这些归挂项的属性名在正文里找不到：', unused)

    # 未挂载的图片（既不是装饰插画，也没被归挂表引用）
    referenced = {resolve(idx, e)[0].get('file') for e in ATTACH if e['kind'] == 'img'}
    missing = []
    for s in deck:
        for b in s['blocks']:
            if b['kind'] != 'image' or b['class'] == 'decoration':
                continue
            if b['file'] in referenced or b['file'] in DECORATION_FILES:
                continue
            missing.append('%s P%d %s（%s）' % (deck_no(s['deck']), s['page'], b['file'], b['class']))
    print('未挂载图片:', len(missing))
    for m in missing:
        print('   ', m)


if __name__ == '__main__':
    main()
