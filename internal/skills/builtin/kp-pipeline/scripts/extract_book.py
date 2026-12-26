# -*- coding: utf-8 -*-
"""教材/电子书 → 逐页文字（输出 out/_work/<name>/slides.json，格式与 PPT 抽取一致）。

教材多是**扫描件 PDF**（整页是图片，没有文本层），所以每页先看有没有文本层：

  · 有文本层（电子版 PDF / 电子书）→ 直接用 PyMuPDF 取文字，快且零误差；
  · 没文本层（扫描页）       → 按 DPI 渲染成 PNG，交给本地 OCR（PP-OCRv5 中文包）
                                识别，再当文字用；
  · 两者都有（图文混排页）   → 文本层优先（扫描件几乎不会有这种情况，但手写批注
                                等会落在文本层里）。

页码：默认用 **PDF 页序号（1 起）**，与 mapping.py 里的 `pages` 一致。想要「书上的
印刷页码」时加 `--label`，输出里会带 `label` 字段（PyMuPDF 读不到标签就留空）。

用法：
  python extract_book.py 教材.pdf --out out/_work/book            # 全本
  python extract_book.py 教材.pdf --pages 90-110 --out out/_work/book   # 只抽一段（快）
  python extract_book.py 教材.pdf --no-ocr                        # 只看文本层，不跑 OCR
  python extract_book.py 教材.pdf --dpi 200                        # 渲染精度
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import os
import subprocess
import sys

import fitz  # PyMuPDF

import kpconfig

HERE = os.path.dirname(os.path.abspath(__file__))

# 少于这个字数的页按扫描页处理（页眉页脚/图注常只有几个字，不能算文本层）
MIN_TEXT_CHARS = 12


def page_numbers(doc, spec: str | None) -> list[int]:
    """--pages 90-110 / 90,95,120 / 空（全本）→ 1 起的页序号列表。"""
    n = doc.page_count
    if not spec:
        return list(range(1, n + 1))
    picked: list[int] = []
    for part in spec.split(','):
        part = part.strip()
        if '-' in part:
            a, b = part.split('-', 1)
            picked.extend(range(int(a), int(b) + 1))
        elif part:
            picked.append(int(part))
    bad = [p for p in picked if p < 1 or p > n]
    if bad:
        raise SystemExit('页码超出范围（共 %d 页）：%s' % (n, bad[:5]))
    return picked


def render_page(page, dpi: int, path: str) -> None:
    """把一页渲染成 PNG（扫描件就是靠这个进入 OCR）。"""
    zoom = dpi / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    pix.save(path)


def ocr_images(images: list[str], lang: str, out_json: str) -> dict[str, str]:
    """批量 OCR（一次进程调用，模型只加载一次）：文件名 → 文字。"""
    if not images:
        return {}
    cmd = [kpconfig.node_bin(), kpconfig.ocr_cli(), 'text', *images,
           '--lang', lang, '--out', out_json]
    print('   OCR %d 页（本地 PP-OCRv5，%s）…' % (len(images), lang), flush=True)
    r = subprocess.run(cmd, cwd=HERE)
    if r.returncode != 0:
        raise SystemExit('OCR 失败：%s' % ' '.join(cmd))
    with io.open(out_json, encoding='utf-8') as f:
        rows = json.load(f)
    return {os.path.basename(x['image']): (x.get('text') or '') for x in rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf', nargs='+')
    ap.add_argument('--out', default=os.path.join(HERE, 'out', '_work', 'book'))
    ap.add_argument('--pages', default=None, help='只抽这几页，如 90-110 或 90,95')
    ap.add_argument('--dpi', type=int, default=200, help='扫描页渲染精度（默认 200）')
    ap.add_argument('--lang', default='zh')
    ap.add_argument('--no-ocr', action='store_true', help='只读文本层，不跑 OCR（看这本有没有文本层）')
    ap.add_argument('--keep-images', action='store_true', help='保留渲染出来的页图')
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    page_dir = os.path.join(args.out, 'pages')
    os.makedirs(page_dir, exist_ok=True)

    slides = []
    scanned: list[tuple[str, str]] = []      # (页图路径, 输出文件名)
    for path in args.pdf:
        deck = os.path.basename(path)
        doc = fitz.open(path)
        pages = page_numbers(doc, args.pages)
        n_text = n_scan = 0
        for pno in pages:
            page = doc[pno - 1]
            text = page.get_text().strip()
            label = ''
            try:
                label = page.get_label() or ''
            except Exception:
                pass
            if len(text) >= MIN_TEXT_CHARS or args.no_ocr:
                n_text += 1
                blocks = [{'kind': 'text', 'text': t.strip()} for t in text.split('\n') if t.strip()]
                slides.append({'deck': deck, 'page': pno, 'label': label,
                               'source': 'text', 'blocks': blocks, 'notes': ''})
                continue
            # 扫描页：渲染成 PNG，稍后批量 OCR
            n_scan += 1
            name = '%s_p%04d.png' % (os.path.splitext(deck)[0].replace(' ', '_'), pno)
            img_path = os.path.join(page_dir, name)
            render_page(page, args.dpi, img_path)
            scanned.append((img_path, name))
            slides.append({'deck': deck, 'page': pno, 'label': label,
                           'source': 'ocr', 'blocks': [], 'notes': ''})
        doc.close()
        print('%s：%d 页（文本层 %d，扫描页 %d）' % (deck, len(pages), n_text, n_scan))

    # 扫描页批量 OCR，回填文字
    if scanned:
        ocr_json = os.path.join(args.out, 'book-ocr.json')
        texts = ocr_images([p for p, _ in scanned], args.lang, ocr_json)
        by_key = {(s['deck'], s['page']): s for s in slides}
        for img_path, name in scanned:
            t = texts.get(name, '')
            for s in slides:
                if s['source'] == 'ocr' and s['blocks'] == [] and (s['deck'], s['page']) in by_key:
                    # 按名字里的 p#### 对应回页
                    if ('_p%04d' % s['page']) in img_path:
                        if t.strip():
                            s['blocks'] = [{'kind': 'text', 'text': line.strip()}
                                           for line in t.split('\n') if line.strip()]
                        break
        if not args.keep_images:
            for img_path, _ in scanned:
                os.remove(img_path)
            try:
                os.rmdir(page_dir)
            except OSError:
                pass

    out_json = os.path.join(args.out, 'slides.json')
    with io.open(out_json, 'w', encoding='utf-8') as f:
        json.dump(slides, f, ensure_ascii=False, indent=1)
    n_ocr = sum(1 for s in slides if s['source'] == 'ocr')
    print('→ %s（%d 页，其中扫描页 OCR %d 页）' % (out_json, len(slides), n_ocr))


if __name__ == '__main__':
    main()
