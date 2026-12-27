"""Print-sized analytical diagrams for the report, drawn at 3x resolution.

The role structure and relationships follow function_structure.mmd and er_diagram.mmd.
Native PNGs from the archived architecture and state diagrams are included separately.
"""
import math
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SCALE = 3
INK = "#19344c"
LINE = "#425e70"
BLUE = "#eaf1fb"
JADE = "#dcf3ec"
DARK = "#144b44"
GOLD = "#fff2d5"
SOFT = "#f8fafb"
FONT = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"


@lru_cache
def font(size, bold):
    return ImageFont.truetype(str(FONT / ("msyhbd.ttc" if bold else "msyh.ttc")), size * SCALE)


def points(seq):
    return [(int(x * SCALE), int(y * SCALE)) for x, y in seq]


class Drawing:
    def __init__(self, height):
        self.image = Image.new("RGB", (920 * SCALE, height * SCALE), "white")
        self.draw = ImageDraw.Draw(self.image)

    def text(self, x, y, label, size=21, bold=False, color=INK, limit=None):
        face = font(size, bold)
        width = self.draw.textlength(label, font=face) / SCALE
        if limit and width > limit:
            raise ValueError(f"Long diagram label {label} ({width:.0f} > {limit})")
        self.draw.text((x * SCALE, y * SCALE), label, font=face, fill=color, anchor="mm")

    def line(self, *seq, arr=False):
        self.draw.line(points(seq), fill=LINE, width=2 * SCALE, joint="curve")
        if arr:
            x, y = seq[-1]
            prev = seq[-2]
            angle = math.atan2(y - prev[1], x - prev[0])
            arrow = [(x, y)] + [(x - 12 * math.cos(angle + a), y - 12 * math.sin(angle + a))
                                for a in (0.44, -0.44)]
            self.draw.polygon(points(arrow), fill=LINE)

    def rect(self, x, y, w, h, fill):
        self.draw.rectangle(points([(x-w/2, y-h/2), (x+w/2, y+h/2)]), fill=fill, outline=LINE, width=SCALE * 2)

    def block(self, x, y, w, h, title, sub="", fill=BLUE, size=21):
        self.rect(x, y, w, h, fill)
        self.text(x, y - (17 if sub else 0), title, size, True, "white" if fill == DARK else INK, w-8)
        if sub:
            self.text(x, y+17, sub, size-2, False, INK, w-8)

    def save(self, path):
        self.image.save(path, dpi=(435, 435))


def structure(path):
    d = Drawing(548)
    d.block(460, 33, 296, 58, "图书管理系统", fill=DARK, size=25)
    d.line((460, 62), (460, 88))
    for x, name in ((230, "管理员工作台"), (690, "读者中心")):
        d.line((460, 88), (x, 88), (x, 116))
        d.block(x, 143, 278, 54, name, fill=JADE)
        d.line((x, 170), (x, 187), (x-200, 187), (x-200, 510 if x == 230 else 236))
    entries = [
        ("图书类别管理", "维护类别名称"),
        ("图书管理", "书目、馆藏与导入"),
        ("读者类别管理", "在借上限与借期"),
        ("读者管理", "建档、改号与借阅资格"),
        ("借阅记录查询", "全体记录，只读"),
    ]
    for n, (title, desc) in enumerate(entries):
        y = 232 + 69*n
        d.line((30, y), (54, y))
        d.rect(252, y, 396, 56, BLUE if n < 4 else GOLD)
        d.text(135, y, title, 20, True)
        d.text(325, y, desc, 19)
    d.line((490, 232), (514, 232))
    d.block(712, 232, 396, 56, "图书借阅管理", fill=BLUE)
    d.line((712, 260), (712, 281), (535, 281), (535, 484))
    for i, (title, desc) in enumerate([("选书", "检索、筛选与借阅"), ("在借", "归还与限时撤销"), ("历史", "查询本人借阅明细")]):
        y = 322 + 81*i
        d.line((535, y), (562, y))
        d.rect(736, y, 348, 60, SOFT)
        d.text(616, y, title, 20, True)
        d.text(774, y, desc, 19)
    d.save(path)


def borrow(path):
    d = Drawing(997)
    x = 294
    d.block(x, 36, 386, 60, "读者确认所选书目", fill=DARK)
    d.line((x, 66), (x, 101), arr=True)
    steps = [
        (164, "有效读者会话？", "拒绝请求", "尚未开启事务"),
        (396, "有资格且未满额？", "回滚事务", "说明资格或额度限制"),
        (548, "能占用一册？", "回滚事务", "报告无可借副本"),
        (708, "写入并核对成功？", "回滚事务", "撤回副本占用"),
    ]
    for y, label, title, desc in steps:
        diamond = [(x, y-63), (x+215, y), (x, y+63), (x-215, y), (x, y-63)]
        d.draw.polygon(points(diamond), fill=GOLD)
        d.line(*diamond)
        d.text(x, y, label, 21, True)
        d.line((x+215, y), (610, y), arr=True)
        d.text(560, y-20, "否", 19)
        d.block(759, y, 296, 83, title, desc, SOFT)
        d.text(x+32, y+70, "是", 19)
    d.line((x, 227), (x, 249), arr=True)
    d.block(x, 285, 494, 72, "开启事务并锁定读者", "核验账户版本，读取类别规则与在借量", BLUE)
    d.line((x, 321), (x, 333), arr=True)
    d.line((x, 459), (x, 485), arr=True)
    d.line((x, 611), (x, 645), arr=True)
    d.line((x, 771), (x, 796), arr=True)
    d.block(x, 836, 494, 80, "提交同一连接上的事务", "依据数据库返回结果判断是否成功", JADE)
    d.line((541, 836), (610, 836), arr=True)
    d.block(759, 836, 296, 80, "提交结果不明", "先核实记录，避免重借", GOLD)
    d.line((x, 876), (x, 919), arr=True)
    d.block(x, 957, 494, 73, "提交成功，刷新库存和借阅记录", fill=DARK)
    d.save(path)


def pair(path, catalog):
    d = Drawing(450)
    sets = [
        ("图书类别", "类别号", "名称", "", BLUE),
        ("书目", "书目号", "书名、作者、出版社", "书号（可缺）", JADE),
        ("馆藏副本", "副本号", "存放位置", "占用标志", JADE),
    ] if catalog else [
        ("读者类别", "类别号", "名称、最大在借量", "借期天数", BLUE),
        ("读者资料", "读者标识", "读者编号、姓名", "借阅资格", JADE),
        ("登录账户", "账户号", "登录名、角色、摘要", "启用标志、行版本", GOLD),
    ]
    # Each multiplicity is printed beside the entity being counted.
    for i, (title, key, sub, extra, fill) in enumerate(sets):
        y = 55 + 170*i
        d.rect(460, y, 668, 100, fill)
        d.line((380, y-50), (380, y+50))
        d.text(252, y, title, 25, True)
        d.text(588, y-20, "标识属性　" + key, 21, True)
        d.text(588, y+20, sub + ("、" + extra if extra else ""), 20, limit=401)
    for i in range(2):
        y = 105 + 170*i
        d.line((460, y), (460, y+70))
        last = not catalog and i == 1
        d.text(419, y+17, "0..1" if last else "1", 20, True)
        d.text(419, y+51, "1" if last else "0..*", 20, True)
        d.text(530, y+35, (("归类", "收录") if catalog else ("归类", "开通"))[i], 21)
    d.save(path)


def global_er(path):
    d = Drawing(665)
    xs = (184, 736)
    for x, y, title, relation, fill in [
        (xs[0], 61, "图书类别", "BookCategories", BLUE),
        (xs[0], 240, "书目", "Books", JADE),
        (xs[0], 420, "馆藏副本", "BookCopies", JADE),
        (xs[1], 61, "读者类别", "ReaderCategories", BLUE),
        (xs[1], 240, "读者资料", "Readers", JADE),
        (xs[1], 420, "登录账户", "Accounts", BLUE),
        (460, 606, "借阅记录", "Loans", GOLD),
    ]:
        d.block(x, y, 316, 94, title, relation, fill, 23)
    for x, y, y2, rel in [(184, 108, 193, "归类"), (184, 287, 373, "收录"),
                          (736, 108, 193, "归类"), (736, 287, 373, "开通")]:
        d.line((x, y), (x, y2))
        d.text(x-35, y+19, "0..1" if rel == "开通" else "1", 20, True)
        d.text(x-35, y2-19, "1" if rel == "开通" else "0..*", 20, True)
        d.text(x+58, (y+y2)//2, rel, 21)
    d.line((184, 467), (184, 606), (302, 606))
    d.text(153, 486, "1", 20, True)
    d.text(267, 634, "0..*", 20, True)
    d.text(113, 541, "历次借出", 21)
    d.line((578, 240), (460, 240), (460, 559))
    d.text(550, 214, "1", 20, True)
    d.text(423, 538, "0..*", 20, True)
    d.text(503, 385, "办理", 21)
    d.save(path)


def generate(folder):
    folder.mkdir(parents=True, exist_ok=True)
    structure(folder / "structure.png")
    borrow(folder / "borrow.png")
    pair(folder / "catalog_er.png", True)
    pair(folder / "reader_er.png", False)
    global_er(folder / "global_er.png")
