# -*- coding: utf-8 -*-
"""入口：映射链与描述链分开；描述按章触发（一章一个子 agent，可并行）。

    python run.py doctor           查环境（Python 依赖 / node / OCR CLI / 模型 / 课件目录）
    python run.py mapping          只要页码映射表（不写描述、不导图）
    python run.py desc             第 3 章的结构化描述（= chapter 3）
    python run.py chapter 4        第 4 章的结构化描述（可并行跑多章）
    python run.py all              映射表 + 全部已登记章节的描述

环境变量：KP_DECKS（课件目录，默认当前目录）、KP_OCR_ROOT（OCR Buddy 项目根，默认自动向上找）、
KP_NODE（node 可执行文件）、KP_CHAPTER（选章，本脚本内部设置）。

为什么拆开：页码映射只需要「材料 + 知识点清单」，常在写描述之前就要（排课、挂资源）；
描述又是一章一份内容文件，按章触发就能多章并行，互不干扰（各章写自己的
content_chN.py / attach_chN.py，不在同一个文件上抢）。

两条链都读 mapping.py（页码的唯一数据源），所以映射表和主文档的「出处」不会不一致。
"""
from __future__ import annotations

import glob
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# 父进程和子进程共用同一个 stdout：父进程默认块缓冲，子进程（python/node）直接写，
# 结果日志会拧在一起。改成行缓冲，输出就按真实顺序来。
try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

import chapters  # noqa: E402  （要在 reconfigure 之后）
import kpconfig   # noqa: E402  （路径解析：装成 phi 的 builtin skill 后不再有相对路径）

DECKS_DIR = kpconfig.decks_dir()
NODE = kpconfig.node_bin()
WORK = os.path.join(HERE, 'out', '_work')                       # 描述链的中间产物
WORK_MAP = os.path.join(HERE, 'out', '_work', 'mapping')        # 映射链的中间产物（互不覆盖）


def sh(cmd: list[str], **kw) -> None:
    """跑一步；失败就立刻停（不让后面的步骤在坏数据上继续）。"""
    print('\n$ ' + ' '.join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=HERE, **kw)
    if r.returncode != 0:
        raise SystemExit('步骤失败（%d）：%s' % (r.returncode, ' '.join(cmd)))


def py(script: str, *args: str, chapter: int | None = None) -> None:
    # PYTHONIOENCODING 保证 Windows 控制台按 UTF-8 输出中文；
    # KP_CHAPTER 让子脚本知道是哪一章（chapters.load() 读它）
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    if chapter is not None:
        env['KP_CHAPTER'] = str(chapter)
    sh([sys.executable, script, *args], env=env)


def ocr(*args: str) -> None:
    """调 OCR CLI（图片文字识别）。路径由 kpconfig 解析。"""
    sh([NODE, kpconfig.ocr_cli(), *args])


def verify_latex(blocks: str, out_md: str) -> None:
    sh([NODE, kpconfig.verify_latex_cli(), blocks, out_md])


def banner(title: str) -> None:
    print('=' * 72, flush=True)
    print(title, flush=True)
    print('=' * 72, flush=True)


def deck_paths(cid: int) -> list[str]:
    info = chapters.CHAPTERS.get(cid, {})
    return [os.path.join(DECKS_DIR, d) for d in info.get('decks', [])]


def chain_mapping() -> None:
    """映射链：抽逐页文字（不导图）→ 逐页大纲 → 映射表 → 校验。"""
    banner('映射链：只出知识点 ↔ 材料 ↔ 页码（不写描述、不导图）')
    decks = []
    for cid in chapters.CHAPTERS:
        decks += deck_paths(cid)
    if decks:
        py('extract.py', *decks, '--out', WORK_MAP, '--no-images')
        py('slide_outline.py', os.path.join(WORK_MAP, 'slides.json'))
    py('build_mapping.py')
    py('verify_outputs.py', '--mapping')


def chain_desc(cid: int) -> None:
    """描述链（按章）：抽文字+图 → 图文字识别 → 归挂 → 主文档 → 公式/报告/校验。"""
    info = chapters.load(cid)
    banner('描述链 · 第 %d 章：%s' % (cid, info.get('title', '')))
    if not info['content_ready']:
        raise SystemExit('第 %d 章还没写内容：先按 CHAPTER_BRIEF.md 让子 agent 填 %s.py'
                         % (cid, info['content']))
    decks = deck_paths(cid)
    if not decks:
        raise SystemExit('第 %d 章没登记课件（chapters.py 的 decks）' % cid)

    # 每章自己的中间目录：多章并行时互不覆盖
    work = os.path.join(WORK, 'ch%d' % cid)
    py('extract.py', *decks, '--out', work)
    images = sorted(glob.glob(os.path.join(work, 'images', '*.png')))
    if not images:
        raise SystemExit('没有抽到图片，先看 extract.py 的输出')
    ocr('text', *images, '--lang', 'zh', '--out', os.path.join(work, 'image-ocr.json'))
    py('attach_ocr.py', chapter=cid)
    py('make_blocks.py', chapter=cid)
    py('render_md.py', chapter=cid)
    py('build_mapping.py', chapter=cid)
    verify_latex(os.path.join(work, 'blocks_ch%d.json' % cid),
                 os.path.join(HERE, 'out', '公式清单.md'))
    py('build_reports.py', chapter=cid)
    py('verify_outputs.py', chapter=cid)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if what == 'doctor':
        raise SystemExit(0 if kpconfig.doctor() else 1)
    if what == 'mapping':
        chain_mapping()
    elif what == 'desc':
        chain_desc(chapters.DEFAULT_CHAPTER)
    elif what == 'chapter':
        if len(sys.argv) < 3:
            raise SystemExit('用法：python run.py chapter <章号>，已登记：%s'
                             % sorted(chapters.CHAPTERS))
        chain_desc(int(sys.argv[2]))
    elif what == 'all':
        chain_mapping()
        for cid in sorted(chapters.CHAPTERS):
            chain_desc(cid)
    else:
        print(__doc__)
        raise SystemExit(2)


if __name__ == '__main__':
    main()
