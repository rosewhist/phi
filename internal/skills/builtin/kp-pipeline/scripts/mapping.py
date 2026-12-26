# -*- coding: utf-8 -*-
"""知识点 ↔ 课程材料 ↔ 页码的**唯一数据源**。

以前页码写在 content_ch3.py 的 h 块里（描述内容的数据），导致「只想要映射」也得先把
整段描述写完。现在拆开：

    mapping.py（本文件）  ← 只有定位信息：哪个知识点、在哪份材料的哪几页、依据是什么
        ├─ build_mapping.py → out/知识点-PPT页码对应表.md   （可以单独产出）
        └─ render_md.py     → 主文档每个知识点下的「> 出处：…」（同一份数据，不会漂移）

字段说明（每条 MAPPING 记录）：
    seq   : 知识点序号，沿用《知识点清单》的行号（整门课 1—82）
    name  : 知识点名称（与清单一致；重名的知识点靠 seq 区分）
    items : 该知识点对应的材料页码，可多条（跨多份材料时不合并成一个范围）
              file  : 材料文件名（如 '3.3.1 循环移位指令.pptx' / '教材.pdf'）
              kind  : 'ppt' 或 'book'（决定映射表里页码的写法：P2-P10 / 书 P93-P96）
              pages : 页码范围，'P2-P10' 或 'P2-P4；P7'（同一份材料内不连续的页用；隔开）
              basis : 依据——这几页讲什么的短摘要，供人工复核
    desc  : 本批是否已经产出结构化描述（True 才要求 content_ch*.py 里有对应 h 块）
    note  : 无对应材料时的说明（如「已提供 PPT 但无对应内容」「未提供 PPT」）
"""

PPT = 'ppt'
BOOK = 'book'

# 映射表的标题（改成整门课时把这里改成「PLC基础应用技术」这类课程名即可）
TITLE = '第3章 知识点—PPT 页码对应表'
COURSE = 'PLC基础应用技术'

# 本批已产出结构化描述的课件（3.3.1—3.5.2）
CH331 = '3.3.1 循环移位指令.pptx'
CH332 = '3.3.2 天塔之光的PLC控制的设计.pptx'
CH341 = '3.4.1比较指令（CMP）.pptx'
CH342 = '3.4.2 交通灯的PLC控制的设计.pptx'
CH351 = '3.5.1 数学函数指令.pptx'
CH352 = '3.5.2 9S倒计时的PLC控制的设计.pptx'

MAPPING = [
    {'seq': 52, 'name': 'PLC循环移位指令', 'desc': True, 'items': [
        {'file': CH331, 'kind': PPT, 'pages': 'P2-P10',
         'basis': '1.循环移位指令（循环右移ROR、循环左移ROL及参数）；2.举例说明；2.数据类型影响'}]},
    {'seq': 53, 'name': '系统设计', 'desc': True, 'items': [
        {'file': CH332, 'kind': PPT, 'pages': 'P2-P6',
         'basis': '1.任务描述；2.PLC的I/O分配；3.PLC外围接线图；4.程序设计'}]},
    {'seq': 54, 'name': '系统任务实施', 'desc': True, 'items': [
        {'file': CH332, 'kind': PPT, 'pages': 'P7-P14',
         'basis': '5.编写程序（启停信号、赋初值、循环左移、各步输出）；6.下载运行调试'}]},
    {'seq': 55, 'name': 'PLC比较指令', 'desc': True, 'items': [
        {'file': CH341, 'kind': PPT, 'pages': 'P2-P14',
         'basis': '值大小比较指令（=、<>、>=、<=、>、<）；值在范围内IN_RANGE与值超出范围OUT_RANGE；'
                  '有效值/无效值检查（OK/NOT_OK）；数据类型选择'}]},
    {'seq': 56, 'name': '系统设计', 'desc': True, 'items': [
        {'file': CH342, 'kind': PPT, 'pages': 'P2-P7',
         'basis': '1.任务描述；2.PLC的I/O分配；3.PLC外围接线图；4.程序设计（62 s 周期与各时段灯色）'}]},
    {'seq': 57, 'name': '系统任务实施', 'desc': True, 'items': [
        {'file': CH342, 'kind': PPT, 'pages': 'P8-P11',
         'basis': '5.编写程序（启停信号、62 s 周期定时、东西/南北方向比较控制）；5.下载运行调试'}]},
    {'seq': 58, 'name': '掌握在博途软件中完成 PLC 硬件组态、变量表创建', 'desc': True, 'items': [
        {'file': CH332, 'kind': PPT, 'pages': 'P3-P4', 'basis': '选型、PLC的I/O分配、PLC外围接线图'},
        {'file': CH342, 'kind': PPT, 'pages': 'P3-P4', 'basis': '选型、PLC的I/O分配、PLC外围接线图'},
        {'file': CH352, 'kind': PPT, 'pages': 'P3-P4', 'basis': '选型、PLC的I/O分配、PLC外围接线图'}]},
    {'seq': 59, 'name': '熟悉博途软件中数码管 / LED 显示模块的组态与数据传输逻辑', 'desc': True, 'items': [
        {'file': CH352, 'kind': PPT, 'pages': 'P5-P12；P14',
         'basis': '4.程序设计（七段数码管、按字符驱动、按段驱动）；5.编写程序；多位数码管（CD4513）'}]},
    {'seq': 60, 'name': '掌握 S7-1200PLC 数学运算指令使用方法及参数设置', 'desc': True, 'items': [
        {'file': CH351, 'kind': PPT, 'pages': 'P2-P13',
         'basis': 'CALCULATE计算指令；四则运算指令ADD/SUB/MUL/DIV及举例；其他整数与浮点数运算指令'},
        {'file': CH352, 'kind': PPT, 'pages': 'P9-P10',
         'basis': '9 s 倒计时程序（1 s 脉冲、MW10 赋初值9、每秒减1）'}]},
]


def by_seq() -> dict[int, dict]:
    """seq → 记录，供描述渲染时查「出处」。"""
    return {m['seq']: m for m in MAPPING}


def ref_text(rec: dict) -> str:
    """主文档里「> 出处：…」用的文本：'3.3.1 P2-P10' 或 '3.3.1 P3-P4；3.4.2 P3-P4'。"""
    parts = []
    for it in rec.get('items', []):
        code = short_name(it['file'])
        if it.get('kind') == BOOK:
            parts.append('教材 %s' % it['pages'])
        elif code:
            parts.append('%s %s' % (code, it['pages']))
        else:
            parts.append(it['pages'])
    return '；'.join(parts)


def short_name(file: str) -> str:
    """课件编号：文件名开头的 3.3.1 这类（有的文件名编号后没有空格）。"""
    import re
    m = re.match(r'(\d+(?:\.\d+)*)', file or '')
    return m.group(1) if m else ''
