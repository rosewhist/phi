# -*- coding: utf-8 -*-
"""生成探针（排查用的小样），统一写到 out/_work/probes/，不进交付区。

    python build_probes.py

现在有两个：
  · 图片上限自检.md      5 张长度不同的内嵌图，用来定平台编辑器的单行长度上限
  · 选中效果对照测试.md   A/B/C 三版写法，用来定位编辑器选中异常的原因
"""
from __future__ import annotations

import base64
import io
import os

from PIL import Image

import build_selection_test

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out', '_work', 'probes')
SRC = os.path.join(HERE, 'out', '附件', '图52-6.png')
TARGETS = [3000, 5000, 7400, 8700, 10600]


def uri_of(img, colors):
    buf = io.BytesIO()
    q = img.quantize(colors=colors, method=Image.MEDIANCUT, dither=Image.NONE)
    q.save(buf, format='WEBP', lossless=True, method=6)
    return 'data:image/webp;base64,' + base64.b64encode(buf.getvalue()).decode('ascii')


def build_cap_test():
    im = Image.open(SRC).convert('RGB')
    rows = []
    for target in TARGETS:
        best = None
        for k in range(0, 26):
            scale = round(1.0 - 0.02 * k, 2)
            img = im if scale == 1.0 else im.resize(
                (max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
            uri = uri_of(img, 8)
            n = len(uri) + 60
            if n <= target and (best is None or n > best[0]):
                best = (n, uri, scale, img.size)
        if best is None:
            img = im.resize((max(1, round(im.width * 0.36)), max(1, round(im.height * 0.36))), Image.LANCZOS)
            uri = uri_of(img, 8)
            best = (len(uri) + 60, uri, 0.36, img.size)
        n, uri, scale, size = best
        rows.append('![上限自检 目标%d 实际%d字符 %dx%d](%s)' % (target, n, size[0], size[1], uri))
        print('  目标 %5d → 实际 %5d 字符  scale %.2f' % (target, n, scale))
    lines = ['# 图片单行长度上限自检', '',
             '> 整篇粘贴进平台编辑器，看哪几行显示成图片、哪几行变成文字。',
             '> 把「最后一行能显示成图片的长度」记下来，用来定 render_md.MAX_B64_CHARS。', '']
    for r in rows:
        lines += [r, '']
    path = os.path.join(OUT, '图片上限自检.md')
    io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('已生成:', path)


def main():
    os.makedirs(OUT, exist_ok=True)
    build_cap_test()
    build_selection_test.build()


if __name__ == '__main__':
    main()
