# -*- coding: utf-8 -*-
"""Step 2/3 — attach OCR text to the extracted slides and classify each picture.

Classification is deliberately coarse and honest: these decks are PLC lecture
slides, so the pictures are TIA Portal screenshots (ladder networks, instruction
boxes, instruction lists, seven-segment/LED figures) plus a repeated school logo.
A picture whose OCR text reads like a printed math formula is flagged `formula`
and left for the formula model; nothing else is sent to it.
"""
from __future__ import annotations

import io
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
# 中间产物统一放 out/_work：slides.json / deck.json / image-ocr.json / images/
# out/ 顶层只放交付物（Markdown + 附件图片），避免把原始图片池和交付图片混在一起。
import chapters

WORK = chapters.work_dir()      # out/_work/ch<N>

# A printed formula: an equation with real math operators, no Chinese prose.
# NB: `_`/`^` alone are not enough — the OK/NOT_OK comparison instruction box
# would otherwise be mislabelled as a formula (and then fed to the formula model).
FORMULA_RE = re.compile(r'[=<>≤≥±×÷∑∫√∞]')


def classify(text, chars, w, h):
    t = (text or '').strip()
    if chars <= 3:
        return 'decoration'
    if '程序段' in t:
        return 'ladder'
    if re.search(r'\b(EN|ENO|IN1|IN2|OUT|MIN|VAL|MAX)\b', t) or 'OUT:=' in t.replace(' ', ''):
        return 'instruction'
    if t.count('回') >= 2 or '计算平方' in t or '数学函数' in t:
        return 'list'
    # No CJK at all and operator-dense → plausibly a typeset formula
    if not re.search(r'[\u4e00-\u9fff]', t) and FORMULA_RE.search(t) and chars <= 40:
        return 'formula'
    return 'figure'


def main():
    with io.open(os.path.join(WORK, 'slides.json'), encoding='utf-8') as f:
        slides = json.load(f)
    with io.open(os.path.join(WORK, 'image-ocr.json'), encoding='utf-8') as f:
        ocr = {os.path.basename(r['image']): r for r in json.load(f)}

    counts = {}
    for s in slides:
        for b in s['blocks']:
            if b['kind'] != 'image':
                continue
            r = ocr.get(b['file'], {})
            text = (r.get('text') or '').strip()
            chars = len(re.sub(r'\s', '', text))
            b['ocr'] = text
            b['ocrChars'] = chars
            b['ocrConfidence'] = r.get('confidence')
            b['ocrError'] = r.get('error')
            b['class'] = classify(text, chars, b['w'], b['h'])
            counts[b['class']] = counts.get(b['class'], 0) + 1

    with io.open(os.path.join(WORK, 'deck.json'), 'w', encoding='utf-8') as f:
        json.dump(slides, f, ensure_ascii=False, indent=1)
    print('classes:', json.dumps(counts, ensure_ascii=False))


if __name__ == '__main__':
    main()
