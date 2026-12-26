# -*- coding: utf-8 -*-
"""生成《选中效果对照测试.md》：三版写法，各放一张图 + 一张表 + 几行文字。

用来定位「选中效果不好」是哪一种原因：
  A 现状       —— 图片 data URI 直接写在 ![]() 里（正文出现 7 千字符的长行）
  B 引用式     —— 正文只写 ![说明][图52-1]，payload 统一放文末定义（正文都是短行）
  C 不用 HTML  —— 图片不套 <div align="center">（去掉原始 HTML 行）
三版渲染出来的图/表内容一样，只有写法不同；粘进编辑器对比选中感受即可。
"""
from __future__ import annotations

import io
import os

from PIL import Image

from render_md import embed_images, md_table

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
ATTACH = os.path.join(OUT, '附件')
# 探针小样不放进交付区，统一写 out/_work/probes/
PATH = os.path.join(OUT, '_work', 'probes', '选中效果对照测试.md')

SRC = os.path.join(ATTACH, '图52-1.png')
ALT = '图52-1 循环右移指令ROR的指令框（EN、IN、N、OUT）'
CAPTION = '*图52-1　循环右移指令ROR的指令框（EN、IN、N、OUT）*'
TABLE = md_table([
    ['', 'PLC软元件', '元件符号/名称', '功能'],
    ['输入', 'I0.0', 'SB1', '启动按钮（NO）'],
    ['', 'I0.1', 'SB2', '停止按钮（NO）'],
    ['输出', 'Q0.0', 'HL1', '指示灯1'],
])
PARA = ('循环右移指令把输入数据按位循环移动，移出的位补到另一侧空出的位上，'
        '因此数据中“1”的个数保持不变。使能输入端EN为1时执行：结果送输出OUT。')
LIST = ['1. 循环右移指令ROR；', '2. 循环左移指令ROL；', '3. 数据类型必须一致。']


def sample(uri: str) -> str:
    parts = [uri]
    body = '\n\n'.join(parts)
    return body


def build():
    uri, meta = embed_images(SRC)[0]
    lines = ['# 选中效果对照测试', '',
             '> 三版内容一样，只有写法不同：A 长行 + div 居中 / B 引用式（正文短行）+ div 居中 / '
             'C 不用 HTML 居中。',
             '> **结论（2026-12-26）：采用 C 版。** A、B 两版在平台编辑器里拖选时屏幕会跟着鼠标跑，'
             '根因是 `<div align="center">` 这些原始 HTML 块；C 版没有它们，选中正常。',
             '> 现交付的《第3章_知识点结构化描述.md》已是 C 版写法（表格仍用 `:---:` 让单元格内容居中）。',
             '']

    # A. 现状：data URI 写在 ![]() 里，图片套 div
    lines += ['## A 现状（长行 + div 居中）', '', PARA, '']
    lines += LIST + ['']
    lines += ['<div align="center">', '',
              '![%s](%s)' % (ALT, uri), '', CAPTION, '', '</div>', '']
    lines += ['<div align="center">', '', '*表53-1　天塔之光 PLC 的 I/O 分配表*', '',
              TABLE, '', '</div>', '']

    # B. 引用式：正文短行，payload 放文末定义
    lines += ['## B 引用式（正文短行 + 文末定义）', '', PARA, '']
    lines += LIST + ['']
    lines += ['<div align="center">', '',
              '![%s][fig52-1]' % ALT, '', CAPTION, '', '</div>', '']
    lines += ['<div align="center">', '', '*表53-1　天塔之光 PLC 的 I/O 分配表*', '',
              TABLE, '', '</div>', '']

    # C. 不用 HTML 居中（图裸放；表格仍用 :---: 让单元格居中）
    lines += ['## C 不用 HTML 居中', '', PARA, '']
    lines += LIST + ['']
    lines += ['![%s](%s)' % (ALT, uri), '', CAPTION, '']
    lines += ['*表53-1　天塔之光 PLC 的 I/O 分配表*', '', TABLE, '']

    lines += ['<!-- 下面是 B 版引用的定义，编辑器一般不会显示 -->', '',
              '[fig52-1]: %s' % uri, '']

    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    io.open(PATH, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
    print('已生成: %s  (%.1f KB)' % (PATH, os.path.getsize(PATH) / 1024))
    print('  图片压缩：colors=%s bytes=%d' % (meta['colors'], meta['bytes']))


if __name__ == '__main__':
    build()
