# -*- coding: utf-8 -*-
"""生成《知识点-PPT页码对应表.md》：知识点 ↔ 材料 ↔ 页码 ↔ 依据 ↔ 图/表。

数据全部来自 mapping.py（知识点定位的唯一数据源），**不依赖描述内容**：
即使某章的内容文件还没写（desc=False），映射表照样能出。
「图 / 表」两列取自各章归挂表（attach_chN.py）——没做描述时为 0 或空。

用法： python build_mapping.py [--out 文件路径]
"""
from __future__ import annotations

import argparse
import io
import os

from mapping import BOOK, COURSE, MAPPING, PPT, TITLE, short_name

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
DEFAULT_PATH = os.path.join(OUT, '知识点-PPT页码对应表.md')


def attach_counts() -> tuple[dict, dict]:
    """(图数, 表数) by 知识点序号。归挂表不在（没做过描述）时返回空。"""
    import chapters
    try:
        ATTACH = chapters.load()['ATTACH']
    except Exception:
        return {}, {}
    fig, tbl = {}, {}
    for e in ATTACH:
        if e['kind'] == 'img':
            fig[e['kp']] = fig.get(e['kp'], 0) + 1
        else:
            tbl[e['kp']] = tbl.get(e['kp'], 0) + 1
    return fig, tbl


def render() -> str:
    fig_cnt, tbl_cnt = attach_counts()
    rows = []
    for m in MAPPING:
        items = m.get('items') or []
        decks, pages, basis = [], [], []
        for it in items:
            if it.get('kind') == BOOK:
                decks.append('教材')
                pages.append(it['pages'])
            else:
                decks.append(short_name(it['file']) or it['file'])
                pages.append(it['pages'])
            basis.append(it.get('basis', ''))
        rows.append({
            'seq': m['seq'], 'name': m['name'],
            'decks': '、'.join(dict.fromkeys(decks)) if decks else '—',
            # 单份材料：页码列只写页码；跨多份材料：带编号（否则不知道属哪份）
            'pages': ('未定位' if not pages else
                      ('；'.join(pages) if len(set(decks)) == 1 else
                       '；'.join('%s %s' % (d, p) if d != '教材' else '教材 %s' % p
                                for d, p in zip(decks, pages)))),
            'basis': '；'.join(dict.fromkeys(b for b in basis if b)),
            'figs': fig_cnt.get(m['seq'], 0), 'tbls': tbl_cnt.get(m['seq'], 0),
            'desc': bool(m.get('desc')),
            'note': m.get('note', ''),
        })

    ppt_decks = sorted({short_name(it['file']) for m in MAPPING for it in m.get('items', [])
                        if it.get('kind') == PPT and short_name(it['file'])})
    books = sorted({it['file'] for m in MAPPING for it in m.get('items', []) if it.get('kind') == BOOK})
    n_desc = sum(1 for r in rows if r['desc'])

    lines = ['# %s' % TITLE, '',
             '> 课程：%s。范围：知识点清单第 %d—%d 项，共 %d 个（已产出结构化描述 %d 个）。'
             % (COURSE, rows[0]['seq'], rows[-1]['seq'], len(rows), n_desc),
             '> 材料：PPT %s（共 %d 份）%s。页码是文件内页码（P1 起）。'
             % ('、'.join(ppt_decks), len(ppt_decks),
                '；教材：' + '、'.join(books) if books else ''),
             '> 只列到**一级知识点**：属性、图表的页码都含在所属知识点的页码范围里。',
             '> 「依据」= 这几页讲什么（页标题摘要），供人工复核；「图 / 表」= 已挂在该知识点下的数量。',
             '',
             '| 序号 | 知识点 | 来源PPT | PPT页码 | 依据 | 图 | 表 |',
             '| :---: | :--- | :---: | :---: | :--- | :---: | :---: |']
    for r in rows:
        fig = str(r['figs']) if r['figs'] else '—'
        tbl = str(r['tbls']) if r['tbls'] else '—'
        basis = r['basis'] or r['note'] or '—'
        lines.append('| %d | %s | %s | %s | %s | %s | %s |' % (
            r['seq'], r['name'], r['decks'], r['pages'], basis.replace('|', '｜'), fig, tbl))
    lines += ['',
              '注：跨多份课件讲的知识点按课件分别给页码，不跨文件取最小—最大值，免得把别的内容算进去。']
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=DEFAULT_PATH)
    args = ap.parse_args()
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    text = render()
    io.open(args.out, 'w', encoding='utf-8', newline='\n').write(text)
    print('知识点 %d 个；生成 %s' % (len(MAPPING), args.out))
    for line in text.split('\n'):
        if line.startswith('| ') and line[2].isdigit():
            print('   ' + line)


if __name__ == '__main__':
    main()
