# -*- coding: utf-8 -*-
"""Step 1 — PPTX → slides.json + exported pictures.

For every slide: body text (text frames, groups, tables, charts), speaker notes,
and every picture written to out/images/<sha1>.<ext> with a page anchor. Pictures
are de-duplicated by content hash, so a logo repeated on 88 slides is stored and
OCR'd once.

Usage:
  python extract.py <deck.pptx> [<deck2.pptx> ...] [--out out]

Output: out/slides.json  (list of {deck, page, blocks[]})
        out/images/      (the unique picture files)
This script does no OCR and no interpretation — it only reports what is there.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

HERE = os.path.dirname(os.path.abspath(__file__))


def ole_preview(shape, img_dir, deck, page, hashes):
    """导出 OLE 对象的预览图（PPT 为每个嵌入对象保存的静态画面）。

    外围接线图是 Visio 之类的嵌入对象（EMBEDDED_OLE_OBJECT），幻灯片里没有
    PICTURE，只按 PICTURE 取图会把它整张漏掉；预览图在对象的 a:blip 上。
    """
    R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
    A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
    for blip in shape._element.findall('.//' + A + 'blip'):
        rid = blip.get(R + 'embed')
        if not rid:
            continue
        try:
            part = shape.part.related_part(rid)
        except Exception:
            continue
        blob = part.blob
        ext = part.partname.ext or 'png'
        h = hashlib.sha1(blob).hexdigest()[:12]
        if h not in hashes:
            name = f'{h}.{ext}'
            path = os.path.join(img_dir, name)
            if not os.path.exists(path):
                with open(path, 'wb') as f:
                    f.write(blob)
            hashes[h] = name
        from PIL import Image as PILImage
        try:
            with PILImage.open(io.BytesIO(blob)) as im:
                w, hpx = im.size
        except Exception:
            w = hpx = 0
        return {'kind': 'image', 'file': hashes[h], 'w': w, 'h': hpx,
                'bytes': len(blob), 'ole': True, 'name': getattr(shape, 'name', '')}
    return None


NO_IMAGES = False          # --no-images：跳过导图（映射阶段用，只要逐页文字）


def shape_blocks(shape, out, images, img_dir, deck, page, hashes):
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for sub in shape.shapes:
            shape_blocks(sub, out, images, img_dir, deck, page, hashes)
        return
    if getattr(shape, 'has_text_frame', False):
        t = shape.text_frame.text.strip()
        if t:
            out.append({'kind': 'text', 'text': t})
    if getattr(shape, 'has_table', False):
        tbl = shape.table
        rows = [[c.text.strip().replace('\n', ' ').replace('|', '｜') for c in r.cells] for r in tbl.rows]
        out.append({'kind': 'table', 'rows': rows})
    if getattr(shape, 'has_chart', False):
        out.append({'kind': 'chart'})
    if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
        try:
            im = shape.image
        except Exception:
            return
        blob = im.blob
        if NO_IMAGES:
            out.append({'kind': 'image', 'noimg': True, 'w': im.size[0], 'h': im.size[1]})
            return
        h = hashlib.sha1(blob).hexdigest()[:12]
        ext = im.ext or 'png'
        if h not in hashes:
            name = f'{h}.{ext}'
            path = os.path.join(img_dir, name)
            if not os.path.exists(path):
                with open(path, 'wb') as f:
                    f.write(blob)
            hashes[h] = name
        ref = {
            'kind': 'image',
            'file': hashes[h],
            'w': im.size[0],
            'h': im.size[1],
            'bytes': len(blob),
        }
        # The picture's own shapes may also carry a text frame (captions).
        out.append(ref)
        images.append({'deck': deck, 'page': page, **ref})
    elif 'oleObj' in shape._element.xml:
        # 嵌入的 OLE 对象（Visio / 画图 / Excel 等）：导出它的预览图。
        if NO_IMAGES:
            out.append({'kind': 'image', 'noimg': True, 'ole': True})
            return
        ref = ole_preview(shape, img_dir, deck, page, hashes)
        if ref:
            out.append(ref)
            images.append({'deck': deck, 'page': page, **ref})


def convert_emf_to_png(img_dir, names):
    """EMF/WMF 是矢量图，浏览器和 Markdown 都显示不了 —— 用 .NET 渲染成 PNG。

    返回 {emf 文件名: png 文件名}。没有 PowerShell 时原样跳过（调用方会报告）。
    """
    todo = [n for n in names if n.lower().endswith(('.emf', '.wmf')) and os.path.exists(os.path.join(img_dir, n))]
    if not todo:
        return {}
    import subprocess
    script = os.path.join(HERE, 'convert-emf.ps1')
    # Windows PowerShell 5.1 ships with every Windows; pwsh 7 is optional.
    out = None
    for exe in ('powershell', 'pwsh'):
        try:
            # -ExecutionPolicy Bypass: a fresh Windows profile defaults to
            # Restricted, which refuses to run any .ps1 at all.
            out = subprocess.run(
                [exe, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script,
                 '-Dir', img_dir, '-Names', ','.join(todo)],
                capture_output=True, text=True,
            )
            break
        except FileNotFoundError:
            continue
    if out is None:
        print('EMF 转换跳过：找不到 powershell/pwsh，接线图会缺（' + ','.join(todo) + '）')
        return {}
    mapping = {}
    for line in out.stdout.splitlines():
        if '->' in line:
            src, dst = [p.strip() for p in line.split('->', 1)]
            mapping[os.path.basename(src)] = os.path.basename(dst)
    if out.returncode != 0:
        print('EMF 转换警告:', (out.stderr or '').strip()[:300])
    return mapping


def read_deck(path, img_dir, hashes):
    prs = Presentation(path)
    deck = os.path.basename(path)
    slides = []
    for page, slide in enumerate(prs.slides, 1):
        blocks = []
        images = []
        for sh in slide.shapes:
            shape_blocks(sh, blocks, images, img_dir, deck, page, hashes)
        notes = ''
        try:
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
        except Exception:
            pass
        slides.append({'deck': deck, 'page': page, 'blocks': blocks, 'notes': notes})
    return slides


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('decks', nargs='+')
    # 默认写到 out/_work：中间产物与交付物分开（交付物只有 Markdown + 附件/）
    ap.add_argument('--out', default=os.path.join(HERE, 'out', '_work'))
    ap.add_argument('--no-images', action='store_true',
                    help='不导出图片（只抽逐页文字/表格，映射阶段用）')
    args = ap.parse_args()

    global NO_IMAGES
    NO_IMAGES = args.no_images
    img_dir = os.path.join(args.out, 'images')
    os.makedirs(img_dir, exist_ok=True)
    hashes = {}
    slides = []
    for d in args.decks:
        slides.extend(read_deck(d, img_dir, hashes))

    # EMF/WMF 预览图 → PNG（Markdown 只能显示位图）；--no-images 时没有图可转
    names = [b['file'] for s in slides for b in s['blocks']
             if b['kind'] == 'image' and 'file' in b]
    converted = convert_emf_to_png(img_dir, names)
    if converted:
        for s in slides:
            for b in s['blocks']:
                if b['kind'] == 'image' and b['file'] in converted:
                    png = converted[b['file']]
                    b['file'] = png
                    b['convertedFrom'] = b.get('convertedFrom') or None
                    from PIL import Image as PILImage
                    with PILImage.open(os.path.join(img_dir, png)) as im:
                        b['w'], b['h'] = im.size
        print('EMF→PNG:', len(converted), '张')
    with io.open(os.path.join(args.out, 'slides.json'), 'w', encoding='utf-8') as f:
        json.dump(slides, f, ensure_ascii=False, indent=1)
    n_img = sum(1 for s in slides for b in s['blocks'] if b['kind'] == 'image')
    print(f'slides={len(slides)} image-placements={n_img} unique-images={len(hashes)}')


if __name__ == '__main__':
    main()
