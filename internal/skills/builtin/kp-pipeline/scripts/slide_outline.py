# -*- coding: utf-8 -*-
"""逐页一览：《幻灯片大纲》——给知识点定页码用。

映射阶段要回答的问题是「第 52 个知识点在这份课件/这本教材的第几页」。直接翻
slides.json 要读 88 页正文；这个脚本把每页压成一行「页号 + 该页的短标题」，
一屏看清整份材料的结构，定出来的页码也有据可查（映射表的「依据」列就抄这里）。

用法：
  python slide_outline.py out/_work/slides.json              # 打印全部材料
  python slide_outline.py out/_work/slides.json --deck 3.3.2 # 只看某份课件
  python slide_outline.py out/_work/slides.json --max 28     # 每页标题最长字数
"""
from __future__ import annotations

import argparse
import io
import json
import re

# 版式上的固定元素，不算「内容标题」
RUNNING = {'可编程控制器概述', '数学函数指令', '比较指令', '石河子工程职业技术学院',
           '专业', '专注', '专心', '谢谢大家!', '主讲：李璇'}


def deck_no(name: str) -> str:
    m = re.match(r'(\d+(?:\.\d+)*)', name or '')
    return m.group(1) if m else name


def page_title(blocks: list[dict], max_len: int) -> str:
    """从一页的文本块里挑一个最能代表该页的短标题。"""
    texts = [b['text'].replace('\n', ' / ').strip() for b in blocks if b['kind'] == 'text']
    texts = [t for t in texts if t and t not in RUNNING and len(t) <= max_len]
    if not texts:
        # 该页全是长段落：用第一段的开头
        long_texts = [b['text'].replace('\n', ' ').strip() for b in blocks if b['kind'] == 'text']
        return (long_texts[0][:max_len] + '…') if long_texts else ''
    return ' / '.join(texts[:3])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('slides', nargs='?', default='out/_work/slides.json')
    ap.add_argument('--deck', default=None, help='只看某份材料（编号如 3.3.2，或文件名片段）')
    ap.add_argument('--max', type=int, default=26, help='每页标题最多字数')
    args = ap.parse_args()

    with io.open(args.slides, encoding='utf-8') as f:
        slides = json.load(f)

    cur = None
    for s in slides:
        code = deck_no(s['deck'])
        if args.deck and args.deck not in s['deck'] and args.deck != code:
            continue
        if code != cur:
            cur = code
            n_pages = sum(1 for x in slides if deck_no(x['deck']) == code)
            print('\n=== %s（%d 页）' % (s['deck'], n_pages))
            print('   页  标题')
        blocks = s['blocks']
        n_img = sum(1 for b in blocks if b['kind'] in ('image', 'chart'))
        n_tbl = sum(1 for b in blocks if b['kind'] == 'table')
        extra = []
        if n_tbl:
            extra.append('表%d' % n_tbl)
        if n_img:
            extra.append('图%d' % n_img)
        tail = ('  [%s]' % ' '.join(extra)) if extra else ''
        print('  P%-3d %s%s' % (s['page'], page_title(blocks, args.max), tail))


if __name__ == '__main__':
    main()
