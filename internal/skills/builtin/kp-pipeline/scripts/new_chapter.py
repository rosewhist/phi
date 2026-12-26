# -*- coding: utf-8 -*-
"""给新的一章搭骨架：content_chN.py / attach_chN.py / chapters.py 登记。

    python new_chapter.py --chapter 4 --seq 61-82 --decks 4.2.1 4.2.2
    python new_chapter.py --chapter 4 --seq 61-82 --list-decks 4      # 只列出 4.x 的课件名

它只做「机械」的部分：按 mapping.py 里本章的知识点序号生成 BLOCKS 的 h 块骨架、
空的 ATTACH、在 chapters.py 里登记。**内容由子 agent 按 CHAPTER_BRIEF.md 填**。
骨架里的 h 块已经带着 mapping 里的知识点名称，子 agent 只需要写正文与归挂。
"""
from __future__ import annotations

import argparse
import io
import os
import re

import chapters
from mapping import MAPPING

HERE = os.path.dirname(os.path.abspath(__file__))
DECKS_DIR = os.environ.get('KP_DECKS', r'C:\Users\bai\Desktop\class\PLC基础应用\PPT')


def seq_range(spec: str) -> tuple[int, int]:
    a, _, b = spec.partition('-')
    return int(a), int(b or a)


def list_decks(prefix: str) -> list[str]:
    """按章号列课件：4 → 「4.2.1 …」这种「章号.小节号」开头的（4.2.1、4.3.1…）。"""
    if not os.path.isdir(DECKS_DIR):
        return []
    pat = re.compile(r'^%s\.\d' % re.escape(prefix))
    return [f for f in sorted(os.listdir(DECKS_DIR))
            if f.lower().endswith('.pptx') and pat.match(f)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--chapter', type=int, required=True)
    ap.add_argument('--seq', default=None, help='本章知识点序号范围，如 61-82')
    ap.add_argument('--decks', nargs='*', default=[], help='本章课件文件名（只写前缀也行，如 4.2.1）')
    ap.add_argument('--list-decks', default=None, help='只列出该前缀可用的课件名')
    ap.add_argument('--title', default=None)
    args = ap.parse_args()

    if args.list_decks:
        for f in list_decks(args.list_decks):
            print(f)
        return
    if not args.seq:
        raise SystemExit('缺少 --seq（如 --seq 61-82）；只想列课件用 --chapter 4 --list-decks 4')

    n = args.chapter
    lo, hi = seq_range(args.seq)
    recs = [m for m in MAPPING if lo <= m['seq'] <= hi]
    if not recs:
        print('提示：mapping.py 里 %d—%d 还没有记录；骨架只会有 h 块占位。' % (lo, hi))
    # --decks 允许只给编号前缀：补全成文件名
    decks = []
    for d in args.decks:
        if d.lower().endswith('.pptx'):
            decks.append(d)
        else:
            hits = [f for f in os.listdir(DECKS_DIR) if f.startswith(d) and f.endswith('.pptx')] \
                if os.path.isdir(DECKS_DIR) else []
            decks += hits or [d]

    title = args.title or '第%d章' % n
    content_path = os.path.join(HERE, 'content_ch%d.py' % n)
    attach_path = os.path.join(HERE, 'attach_ch%d.py' % n)

    if not os.path.exists(content_path):
        lines = ['# -*- coding: utf-8 -*-', '"""%s 的知识点结构化内容（骨架，由子 agent 填充）。' % title,
                 '', '块类型：h 一级知识点 / b「名称包括：」行 / a 属性详述标题 / n 正文与分点。',
                 '页码不写在这里（见 mapping.py）。规范见 CHAPTER_BRIEF.md。', '"""',
                 'from __future__ import annotations', '', 'BLOCKS = [']
        for m in recs:
            lines.append("    {'type': 'h', 'text': '%d.%s'}," % (m['seq'], m['name']))
            lines.append("    # TODO: 总结段 + 包括行/属性清单 + 各属性详述")
            lines.append('')
        lines += [']', '']
        io.open(content_path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
        print('生成', content_path)
    else:
        print('已存在，跳过', content_path)

    if not os.path.exists(attach_path):
        io.open(attach_path, 'w', encoding='utf-8', newline='\n').write(
            '# -*- coding: utf-8 -*-\n'
            '"""%s 的图/表归挂（骨架，由子 agent 填充）。\n\n'
            'ref = (课件编号, 页码, 序号)：img 的序号是该页第几张非装饰图（1 起），\n'
            'tbl 是该页第几张表（0 起）。attr 必须与某个 a 块文本完全一致（含冒号）。\n'
            '"""\n\n'
            "DECORATION_FILES = set()   # 装饰插画（不挂载）的文件名\n\n"
            'ATTACH = [\n'
            '    # {"kp": %d, "attr": "属性名：", "kind": "img", "ref": ("x.y.z", 3, 1),\n'
            '    #  "caption": "图的说明（用全角括号）"},\n'
            ']\n' % (title, recs[0]['seq'] if recs else lo))
        print('生成', attach_path)
    else:
        print('已存在，跳过', attach_path)

    # 在 chapters.py 里登记（只在没登记时加）
    src = io.open(os.path.join(HERE, 'chapters.py'), encoding='utf-8').read()
    if ('    %d: {' % n) in src:
        print('chapters.py 已登记第 %d 章' % n)
    else:
        entry = ("    %d: {\n"
                 "        'title': %r,\n"
                 "        'content': 'content_ch%d',\n"
                 "        'attach': 'attach_ch%d',\n"
                 "        'md': '第%d章_知识点结构化描述.md',\n"
                 "        'seq': [%d, %d],\n"
                 "        'decks': %r,\n"
                 "    },\n") % (n, title, n, n, n, lo, hi, decks)
        src = src.replace('CHAPTERS: dict[int, dict] = {\n',
                          'CHAPTERS: dict[int, dict] = {\n' + entry)
        io.open(os.path.join(HERE, 'chapters.py'), 'w', encoding='utf-8', newline='\n').write(src)
        print('chapters.py 已登记第 %d 章' % n)

    print('\n下一步：')
    print('  1. python run.py chapter %d     # 先抽本章的 slides.json / 逐页大纲（或手动跑前两步）' % n)
    print('  2. 按 CHAPTER_BRIEF.md 让子 agent 填 content_ch%d.py / attach_ch%d.py' % (n, n))
    print('  3. python run.py chapter %d     # 出件 + 校验' % n)


if __name__ == '__main__':
    main()
