# -*- coding: utf-8 -*-
"""章节注册表：一章一个内容文件 + 一个归挂文件，可以被单独触发。

第 3 章已经做完（`content_ch3.py` + `attach_ch3.py`）。后面每章都照这个结构来：

    content_chN.py   BLOCKS   —— 这一章的知识点正文（h/b/a/n 四种块）
    attach_chN.py    ATTACH   —— 这一章的图/表归挂（哪张图挂到哪个属性下）
                      DECORATION_FILES —— 判定为装饰插画、不挂载的图片

章节编号由环境变量 `KP_CHAPTER` 指定（`run.py chapter 4` 会设好），
没设时默认第 3 章，保持以前的用法不变。

新增一章的步骤（也写在 CHAPTER_BRIEF.md 里，给子 agent 用）：

    1. python new_chapter.py --chapter 4 --seq 61-82 --decks 4.2.1 4.2.2 …
       → 生成 content_ch4.py / attach_ch4.py 骨架，并在 CHAPTERS 里登记
    2. 子 agent 填内容（读 slide_outline 的逐页大纲 → 写 BLOCKS / ATTACH）
    3. python run.py chapter 4   → 出这一章的主文档 + 校验
"""
from __future__ import annotations

import importlib
import os

# 章的注册信息。decks 只影响 run.py（抽取哪几份 PPT）与 new_chapter 的默认值；
# 页码/材料关系仍以 mapping.py 为准（唯一数据源）。
CHAPTERS: dict[int, dict] = {
    3: {
        'title': '第3章 数学函数与比较、移位指令',
        'content': 'content_ch3',
        'attach': 'attach_ch3',
        'md': '第3章_知识点结构化描述.md',
        'seq': [52, 60],
        'decks': [
            '3.3.1 循环移位指令.pptx',
            '3.3.2 天塔之光的PLC控制的设计.pptx',
            '3.4.1比较指令（CMP）.pptx',
            '3.4.2 交通灯的PLC控制的设计.pptx',
            '3.5.1 数学函数指令.pptx',
            '3.5.2 9S倒计时的PLC控制的设计.pptx',
        ],
    },
}

DEFAULT_CHAPTER = 3

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out')


def work_dir(cid: int | None = None) -> str:
    """本章的中间产物目录：out/_work/ch<N>（多章并行时互不覆盖）。"""
    return os.path.join(OUT, '_work', 'ch%d' % (current_id() if cid is None else cid))


def current_id() -> int:
    raw = os.environ.get('KP_CHAPTER', '').strip()
    if not raw:
        return DEFAULT_CHAPTER
    try:
        return int(raw)
    except ValueError:
        raise SystemExit('KP_CHAPTER 不是数字：%r' % raw)


def current() -> dict:
    """当前章的注册信息（带 id）。"""
    cid = current_id()
    if cid not in CHAPTERS:
        raise SystemExit('第 %d 章还没登记（见 chapters.py 的 CHAPTERS）。'
                         '先跑 python new_chapter.py --chapter %d …' % (cid, cid))
    info = dict(CHAPTERS[cid])
    info['id'] = cid
    return info


def load(cid: int | None = None) -> dict:
    """载入一章：注册信息 + BLOCKS + ATTACH + DECORATION_FILES。

    内容模块还没写（文件不存在）时返回空列表，让「只出映射」的链不受影响。
    """
    cid = current_id() if cid is None else cid
    if cid not in CHAPTERS:
        raise SystemExit('第 %d 章还没登记（chapters.py）' % cid)
    info = dict(CHAPTERS[cid])
    info['id'] = cid

    def try_import(name, attr, default):
        try:
            mod = importlib.import_module(name)
        except ModuleNotFoundError:
            return default
        return getattr(mod, attr, default)

    info['BLOCKS'] = try_import(info['content'], 'BLOCKS', [])
    info['ATTACH'] = try_import(info['attach'], 'ATTACH', [])
    info['DECORATION_FILES'] = try_import(info['attach'], 'DECORATION_FILES', set())
    info['content_ready'] = bool(info['BLOCKS'])
    return info
