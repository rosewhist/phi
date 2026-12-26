# -*- coding: utf-8 -*-
"""生成 blocks.json（第3章知识点结构化描述）并调用 build_doc/build_index 出件。

用法： python make_blocks.py            # 写 out/blocks_ch3.json
"""
from __future__ import annotations

import io
import json
import os

import chapters

CH = chapters.current()
BLOCKS = chapters.load()['BLOCKS']

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
WORK = chapters.work_dir()          # 中间产物：out/_work/ch<N>

data = {'chapter': CH['title'], 'blocks': BLOCKS}
os.makedirs(WORK, exist_ok=True)
path = os.path.join(WORK, 'blocks_ch%d.json' % CH['id'])
with io.open(path, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)

h = [b for b in BLOCKS if b['type'] == 'h']
print('blocks=%d  一级知识点=%d  包括行=%d  属性=%d' % (
    len(BLOCKS),
    len(h),
    sum(1 for b in BLOCKS if b['type'] == 'b'),
    sum(1 for b in BLOCKS if b['type'] == 'a'),
))
print('written', path)
