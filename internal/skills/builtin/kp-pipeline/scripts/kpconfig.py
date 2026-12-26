# -*- coding: utf-8 -*-
"""运行环境的路径解析（装进 phi 的 builtin skill 之后，脚本不再能假设自己在某目录下）。

需要三样外部东西：

| 东西 | 用来做什么 | 怎么找 |
| --- | --- | --- |
| OCR CLI（`ocr.mjs` / `verify-latex.mjs`） | 图片文字识别、公式 KaTeX 校验 | `KP_OCR_ROOT` 环境变量 → 向上找 `OCR-buddy` → 当前目录 `OCR-buddy` → `~/.phi/kp-ocr` |
| 课件目录 | 默认的 PPT 所在处 | `KP_DECKS` 环境变量 → 当前目录 → 脚本目录 |
| node | 跑 OCR CLI | `KP_NODE` 环境变量 → `node`（PATH 里） |

`python run.py doctor` 会把这三样连同 Python 依赖一起查一遍，缺什么直接说清。
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))


def _candidates() -> list[str]:
    """OCR CLI 所在项目的候选目录（优先级从高到低）。"""
    out: list[str] = []
    env = os.environ.get('KP_OCR_ROOT')
    if env:
        out.append(os.path.expanduser(env))
    # 从脚本目录与当前目录分别向上找 OCR-buddy（开发时的布局：kp-pipeline 与 OCR-buddy 并排）
    for start in (HERE, os.getcwd()):
        d = os.path.abspath(start)
        for _ in range(5):
            out.append(os.path.join(d, 'OCR-buddy'))
            parent = os.path.dirname(d)
            if parent == d:
                break
            d = parent
    out.append(os.path.join(os.path.expanduser('~'), '.phi', 'kp-ocr'))
    return out


def ocr_root() -> str | None:
    """含 tools/ocr/ocr.mjs 的那个目录（OCR Buddy 项目根）。"""
    for d in _candidates():
        if os.path.isfile(os.path.join(d, 'tools', 'ocr', 'ocr.mjs')):
            return d
    return None


def ocr_cli() -> str:
    root = ocr_root()
    if not root:
        raise SystemExit(
            '找不到 OCR CLI（tools/ocr/ocr.mjs）。\n'
            '把它所在的 OCR Buddy 项目放到当前目录旁的 OCR-buddy/，'
            '或设环境变量 KP_OCR_ROOT=<项目根>。\n'
            '（`python run.py doctor` 可查看详细诊断）')
    return os.path.join(root, 'tools', 'ocr', 'ocr.mjs')


def verify_latex_cli() -> str:
    return ocr_cli().replace('ocr.mjs', 'verify-latex.mjs')


def node_bin() -> str:
    return os.environ.get('KP_NODE') or shutil.which('node') or 'node'


def decks_dir() -> str:
    """课件目录：KP_DECKS → 当前目录。"""
    return os.path.expanduser(os.environ.get('KP_DECKS') or os.getcwd())


# ── doctor ───────────────────────────────────────────────────────────────────
PY_DEPS = [
    ('PIL', 'Pillow', '图片量化 / 尺寸（内嵌压缩）'),
    ('fitz', 'PyMuPDF', '扫描件 PDF 逐页渲染（extract_book.py）'),
    ('pptx', 'python-pptx', 'PPTX 逐页抽取（extract.py）'),
    ('markdown_it', 'markdown-it-py', '交付前用 CommonMark 解析器实检'),
]


def doctor() -> bool:
    """查环境；返回是否全部就绪。"""
    ok = True
    print('─' * 60)
    print('Python 依赖')
    for mod, pkg, why in PY_DEPS:
        have = importlib.util.find_spec(mod) is not None
        print('  %-14s %s  %s' % (pkg, 'OK ' if have else '缺 ', why))
        if not have:
            print('                  → pip install %s' % pkg)
            ok = False

    print('node')
    node = node_bin()
    ver = ''
    try:
        ver = subprocess.run([node, '-v'], capture_output=True, text=True).stdout.strip()
    except Exception as e:            # noqa: BLE001
        ver = '不可用：%s' % e
    print('  %-14s %s' % (node, ver or '（无法执行）'))
    if not ver.startswith('v'):
        ok = False

    print('OCR CLI（图片文字识别 / KaTeX 校验）')
    root = ocr_root()
    if root:
        print('  ocr.mjs        %s' % os.path.join(root, 'tools', 'ocr', 'ocr.mjs'))
        models = os.path.join(root, 'public', 'models')
        n_models = len(os.listdir(models)) if os.path.isdir(models) else 0
        print('  模型文件       %s（%d 个）' % (models, n_models))
        mods = os.path.join(root, 'node_modules')
        need = ['onnxruntime-node', 'ppu-paddle-ocr', 'katex']
        missing = [m for m in need if not os.path.isdir(os.path.join(mods, m))]
        print('  node_modules   %s%s' % (mods, '' if not missing else '（缺 %s）' % missing))
        if not n_models or missing:
            ok = False
    else:
        print('  找不到：设 KP_OCR_ROOT 指向含 tools/ocr/ocr.mjs 的项目根，')
        print('          或把它放到当前目录旁的 OCR-buddy/')
        ok = False

    print('课件目录')
    print('  %s%s' % (decks_dir(), '' if os.path.isdir(decks_dir()) else '（不存在：设 KP_DECKS）'))
    print('─' * 60)
    print('环境检查:', '就绪' if ok else '有缺项（见上）')
    return ok
