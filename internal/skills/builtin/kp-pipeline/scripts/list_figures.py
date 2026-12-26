# -*- coding: utf-8 -*-
"""列出每张非装饰图片及其上下文，供人工/AI 归挂到知识点并起标题。"""
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')
WORK = os.path.join(OUT, '_work')
RUNNING = {'可编程控制器概述', '数学函数指令', '比较指令'}

deck = json.load(io.open(os.path.join(WORK, 'deck.json'), encoding='utf-8'))
rows = []
for s in deck:
    texts = [b['text'].replace('\n', ' / ') for b in s['blocks'] if b['kind'] == 'text']
    figs = [b for b in s['blocks'] if b['kind'] == 'image' and b['class'] != 'decoration']
    for i, b in enumerate(figs, 1):
        # 页面标题：该页最后一个短文本（去掉页眉）
        short = [t for t in texts if len(t) <= 26 and t not in RUNNING]
        topic = short[-1] if short else (texts[0] if texts else '')
        rows.append({
            'deck': s['deck'], 'page': s['page'], 'idx': i, 'file': b['file'],
            'w': b['w'], 'h': b['h'], 'class': b['class'], 'topic': topic[:40],
            'ocr': (b.get('ocr') or '').replace('\n', ' ⏎ ')[:70],
        })

with io.open(os.path.join(WORK, 'figure-candidates.json'), 'w', encoding='utf-8') as f:
    json.dump(rows, f, ensure_ascii=False, indent=1)
for r in rows:
    print('%-6s p%02d #%d %-11s %-14s %s | %s' % (
        r['deck'][:5], r['page'], r['idx'], r['class'], f"{r['w']}x{r['h']}",
        r['topic'][:30], r['ocr'][:60]))
print('total', len(rows))
