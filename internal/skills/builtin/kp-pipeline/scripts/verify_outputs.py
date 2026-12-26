# -*- coding: utf-8 -*-
"""交付前的最后一道复核。

    python verify_outputs.py            # 全量：主文档 + 映射表 + 附件 + 报告
    python verify_outputs.py --mapping  # 只要映射表（run.py mapping 之后用）

全量检查：
  1. 图片：每处都是内嵌 data URI；整行长度在平台单行上限内；
  2. 表格：每张表的单元格居中（`:---:`）；文档里**不含任何原始 HTML 标签**
     （`<div …>` 会让平台编辑器拖选时屏幕跟着鼠标跑 —— 已按实测结论去掉）；
  3. 外链图片版已取消；正文不出现 `附件/` 相对链接；
  4. 《知识点-PPT页码对应表.md》：行数 = mapping.py 记录数、有「依据 / 图 / 表」列、
     页码与正文「出处」一致（mapping.py 是两边共用的唯一数据源）；
  5. 知识点标题 9 个；正文不含 LaTeX（$...$ = 0）；
  6. CommonMark 解析器实检：编号分点各自成行（<ol><li>）、每项中文分号收尾末项句号、
     「包括」行与属性名真的渲染成 <strong>。
"""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
import chapters

_CH = chapters.load()
MAIN = os.path.join(OUT, _CH['md'])
MAPPING = os.path.join(OUT, '知识点-PPT页码对应表.md')
ATTACH = os.path.join(OUT, '附件')
OLD_LINKED = os.path.join(OUT, _CH['md'].replace('.md', '（外链图片版）.md'))

problems: list[str] = []


def need(cond, msg):
    if not cond:
        problems.append(msg)


def read(path):
    import io
    return io.open(path, encoding='utf-8').read()


# ── 映射表（两种模式都查） ──────────────────────────────────────────────────
def check_mapping(md: str | None) -> int:
    """对应表本身 + （有主文档时）与正文「出处」逐条一致。返回行数。"""
    from mapping import MAPPING as MROWS

    need(os.path.exists(MAPPING), '缺少 知识点-PPT页码对应表.md')
    if not os.path.exists(MAPPING):
        return 0
    map_md = read(MAPPING)
    rows = [l for l in map_md.split('\n') if re.match(r'^\| \d+ \|', l)]
    need(len(rows) == len(MROWS),
         '对应表 %d 行 != mapping.py %d 条记录' % (len(rows), len(MROWS)))
    head = [l for l in map_md.split('\n') if l.startswith('| 序号')]
    need(bool(head) and all(c in head[0] for c in ('依据', '图', '表')),
         '对应表缺少「依据 / 图 / 表」列：%s' % (head[0] if head else '无表头'))
    need(bool(head) and ':---:' in map_md, '对应表没有 :---: 居中分隔行')
    need('<div' not in map_md, '对应表里出现原始 HTML')

    for row in rows:
        cells = [c.strip() for c in row.strip('|').split('|')]
        need(len(cells) == 7, '对应表列数 %d（应为 7）: %s' % (len(cells), row[:50]))
        if len(cells) < 7:
            continue
        seq, deck, pages, basis, fig, tbl = cells[0], cells[2], cells[3], cells[4], cells[5], cells[6]
        need(basis and basis != '—', '知识点 %s 的「依据」列为空' % seq)
        # 页码格式：P2-P10 / P5-P12；P14 / 3.3.2 P3-P4；…
        if pages != '未定位':
            need(re.fullmatch(r'[-\d P；.、教材]+', pages.replace(' ', ' ')),
                 '知识点 %s 页码格式异常：%s' % (seq, pages))
            need(re.search(r'P\d', pages), '知识点 %s 页码里没有 P 编号：%s' % (seq, pages))
        # 有来源就该有页码；未定位就不该有来源
        need((deck == '—') == (pages == '未定位'),
             '知识点 %s 来源与页码不匹配：来源「%s」页码「%s」' % (seq, deck, pages))
        # 已在 mapping 里标 desc=True 的，必须挂了图或表（否则说明归挂丢了）
        rec = next((m for m in MROWS if m['seq'] == int(seq)), None)
        if rec and rec.get('desc'):
            need(fig != '—' or tbl != '—', '知识点 %s 有描述但没挂图也没挂表' % seq)

    # 与正文「出处」比对：正文带课件编号，表格单份材料时只写页码，先归一化
    if md is not None:
        refs = re.findall(r'^> 出处：(.+)$', md, re.M)
        need(len(refs) == len(rows), '正文「出处」%d 条 != 对应表 %d 行' % (len(refs), len(rows)))
        seq_to_ref = {}
        for line in md.split('\n'):
            m = re.match(r'^## (\d+)\.', line)
            last_seq = m.group(1) if m else None
            if last_seq:
                seq_to_ref.setdefault(last_seq, None)
        # 按出现顺序把「出处」配给知识点
        seq_order = re.findall(r'^## (\d+)\.', md, re.M)

        def norm(s: str) -> str:
            return re.sub(r'\b\d+(?:\.\d+)+\s+', '', s).replace(' ', '').strip()

        for row in rows:
            cells = [c.strip() for c in row.strip('|').split('|')]
            if len(cells) < 4:
                continue
            seq, pages = cells[0], cells[3]
            body = ''
            if seq in seq_order:
                body = refs[seq_order.index(seq)] if seq_order.index(seq) < len(refs) else ''
            need(norm(pages) == norm(body),
                 '知识点 %s 页码与正文「出处」不一致：表「%s」vs 正文「%s」' % (seq, pages, body))
    return len(rows)


def check_full() -> None:
    from markdown_it import MarkdownIt

    need(os.path.exists(MAIN), '缺少主文档 %s' % os.path.basename(MAIN))
    if not os.path.exists(MAIN):
        return
    md = read(MAIN)
    lines = md.split('\n')
    MD = MarkdownIt('commonmark').enable('table')
    MD_HTML = MarkdownIt('commonmark', {'html': True}).enable('table')
    plain_html = MD.render(md)
    html = MD_HTML.render(md)

    # ── 1. 图片：内嵌 + 单行长度 ──────────────────────────────────────────
    img_lines = [l for l in lines if l.startswith('![')]
    imgs = re.findall(r'<img src="([^"]+)"', plain_html)
    need(len(img_lines) == len(imgs),
         '图片行 %d 条与渲染出的 <img> %d 个不符' % (len(img_lines), len(imgs)))
    bad = [s[:40] for s in imgs if not s.startswith('data:image/webp;base64,')]
    need(not bad, '有非内嵌图：%s' % bad[:3])
    longest = max((len(l) for l in img_lines), default=0)
    need(longest <= 7600, '图片行最长 %d 字符，超过平台单行安全上限 7600' % longest)

    # ── 2. 不许出现原始 HTML（居中只用纯 Markdown 的 :---:） ────────────────
    need('<div' not in md and '</div>' not in md, '文档里还有 div（会让编辑器选中出问题）')
    html_lines = [l[:60] for l in lines if re.search(r'</?(div|span|br|center)\b', l)]
    need(not html_lines, '文档里有原始 HTML 标签：%s' % html_lines[:3])

    # ── 3. 表格 ────────────────────────────────────────────────────────────
    sep_lines = [l for l in lines if re.match(r'^\|(\s*:?-{3,}:?\s*\|)+$', l)]
    tbls_rendered = len(re.findall(r'<table>', plain_html))
    need(tbls_rendered == 5, '渲染出的表格 %d 张（应为 5）' % tbls_rendered)
    need(len(sep_lines) == tbls_rendered, '表格分隔行 %d 条 != 表格 %d 张' % (len(sep_lines), tbls_rendered))
    need(all(':---:' in s for s in sep_lines), '有表格分隔行不是 :---:（内容没居中）')
    need(len(re.findall(r'<th style="text-align:center"', plain_html)) >= 5,
         '没有 :---: 生效的居中单元格')

    # ── 4. 外链图片版已取消 ────────────────────────────────────────────────
    need(not os.path.exists(OLD_LINKED), '外链图片版文件仍在：%s' % os.path.basename(OLD_LINKED))
    need('附件/' not in md, '正文仍出现 附件/ 相对链接')

    # ── 5. 标题与公式 ──────────────────────────────────────────────────────
    heads = [l for l in lines if l.startswith('## ')]
    need(len(heads) == 9, '知识点标题 %d 个（应为 9）' % len(heads))
    latex_left = re.findall(r'\$[^$\n]+?\$', md)
    need(not latex_left, '正文残留 LaTeX %d 处' % len(latex_left))

    # ── 6. 分点成列表、加粗生效、标点合规 ──────────────────────────────────
    ol_blocks = re.findall(r'<ol[^>]*>(.*?)</ol>', plain_html, re.S)
    li_html = re.findall(r'<li>(.*?)</li>', plain_html, re.S)
    strong = re.findall(r'<strong>(.*?)</strong>', plain_html, re.S)
    md_items = [l for l in lines if re.match(r'^\d+\.\s', l)]
    md_bolds = [l for l in lines if l.startswith('**')]
    not_listed = re.findall(r'<p>[^<]*\b\d+\.\s', plain_html)
    bad_punct = []
    for g in ol_blocks:
        items = re.findall(r'<li>(.*?)</li>', g, re.S)
        for i, item in enumerate(items):
            t = re.sub(r'<[^>]+>', '', item).strip()
            want = '。' if i == len(items) - 1 else '；'
            if not t.endswith(want):
                bad_punct.append((want, t[:30]))
    need(len(li_html) == len(md_items) and not not_listed,
         '有 %d 个编号段落没被识别成列表' % len(not_listed))
    need(len(strong) == len(md_bolds),
         '加粗 %d 处 != 正文加粗行 %d 行' % (len(strong), len(md_bolds)))
    need(not bad_punct, '分点标点不合规 %d 条：%s' % (len(bad_punct), bad_punct[:3]))

    # ── 7. 附件 ────────────────────────────────────────────────────────────
    files = sorted(os.listdir(ATTACH)) if os.path.isdir(ATTACH) else []
    need(len(files) == 74, '附件目录 %d 个文件（应为 74）' % len(files))

    # ── 8. 映射表（并与正文出处比对） ───────────────────────────────────────
    n_map = check_mapping(md)

    print('交付主文档   %.2f MB  图 %d 段  表 %d 张（单元格居中 :---:）'
          '  列表 %d/%d 条  加粗 %d  原始 HTML 行 %d'
          % (len(md.encode()) / 1e6, len(imgs), tbls_rendered,
             len(ol_blocks), len(li_html), len(strong), len(html_lines)))
    print('图片行最长   %d 字符（安全上限 7600）' % longest)
    print('对应表       %d 行  附件 %d 张' % (n_map, len(files)))


def main():
    if '--mapping' in sys.argv:
        n = check_mapping(None)
        print('映射表 %d 行（只校验映射，不查主文档）' % n)
    else:
        check_full()
    print('复核结果:', '通过' if not problems else '不通过')
    for p in problems:
        print('  -', p)
    raise SystemExit(1 if problems else 0)


if __name__ == '__main__':
    main()
