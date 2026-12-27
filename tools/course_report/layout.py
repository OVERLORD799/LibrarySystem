"""Native Word headings, outline, pagination, references, figures and three-rule tables."""
from datetime import datetime, timezone
from pathlib import Path
import re
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree

from PIL import Image
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

TITLE = "图书管理系统设计及开发"
TEXT_WIDTH = 164
CN = "宋体"
HEADING = "黑体"
LATIN = "Times New Roman"
BODY = "Report Body"


def node(tag, **kw):
    element = OxmlElement("w:" + tag)
    for name, value in kw.items():
        element.set(qn("w:" + name), str(value))
    return element


def style_text(obj, size=12, bold=False, cn=CN, latin=LATIN, color="000000"):
    obj.font.name = latin
    obj.font.size = Pt(size)
    obj.font.bold = bold
    obj.font.italic = False
    obj.font.color.rgb = RGBColor.from_string(color)
    pr = obj._element.get_or_add_rPr()
    fonts = pr.rFonts
    for prop in tuple(fonts.attrib):
        if "theme" in prop.lower():
            del fonts.attrib[prop]
    for name, face in (("ascii", latin), ("hAnsi", latin), ("eastAsia", cn), ("cs", latin)):
        fonts.set(qn(f"w:{name}"), face)
    return obj


def field_begin(p, instruction):
    p.add_run()._r.append(node("fldChar", fldCharType="begin"))
    text = node("instrText")
    text.set(qn("xml:space"), "preserve")
    text.text = f" {instruction} "
    p.add_run()._r.append(text)
    p.add_run()._r.append(node("fldChar", fldCharType="separate"))


def field_end(p):
    p.add_run()._r.append(node("fldChar", fldCharType="end"))


def field(p, instruction, value):
    field_begin(p, instruction)
    result = p.add_run(str(value))
    field_end(p)
    return result


def setup_styles(doc):
    for key, cn, latin, size, bold, spacing, before, after in (
        ("Normal", CN, LATIN, 12, False, 1, 0, 0),
        (BODY, CN, LATIN, 12, False, 1.5, 0, 3),
        ("Heading 1", HEADING, "Arial", 16, True, 1.25, 0, 9),
        ("Heading 2", HEADING, "Arial", 14, True, 1.25, 9, 7),
        ("Heading 3", HEADING, "Arial", 12, True, 1.25, 9, 6),
        ("Caption", CN, CN, 10.5, True, 1.2, 5, 6),
        ("Report Cell", CN, LATIN, 10.5, False, 1.13, 0, 0),
        ("Report Image", CN, LATIN, 10.5, False, 1, 5, 0),
        ("TOC 1", HEADING, "Arial", 12, True, 1.22, 7, 2),
        ("TOC 2", CN, LATIN, 12, False, 1.20, 1, 2),
        ("Title", HEADING, "Arial", 26, True, 1.3, 0, 0),
    ):
        s = doc.styles[key] if key in doc.styles else doc.styles.add_style(key, WD_STYLE_TYPE.PARAGRAPH)
        if key != "Normal":
            s.base_style = doc.styles["Normal"]
        style_text(s, size, bold, cn, latin)
        fmt = s.paragraph_format
        fmt.space_before, fmt.space_after = Pt(before), Pt(after)
        fmt.line_spacing = spacing
        fmt.first_line_indent = Pt(0)
        fmt.widow_control = True
        fmt.keep_with_next = key.startswith("Heading") or key == "Report Image"
        fmt.keep_together = key.startswith("Heading") or key in ("Report Image", "Caption")
        fmt.alignment = Align.LEFT
        prop = s.element.get_or_add_pPr()
        for e in prop.xpath("./w:pBdr"):
            prop.remove(e)
        if key == BODY:
            fmt.alignment = Align.JUSTIFY
            fmt.first_line_indent = Pt(24)
            prop.ind.set(qn("w:firstLineChars"), "200")
        elif key in ("Caption", "Report Image", "Title"):
            fmt.alignment = Align.CENTER
        elif key in ("TOC 1", "TOC 2"):
            fmt.tab_stops.add_tab_stop(Mm(TEXT_WIDTH-1), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            fmt.left_indent = Pt(0 if key == "TOC 1" else 18)
        elif key.startswith("Heading"):
            fmt.page_break_before = key == "Heading 1"
            if not prop.xpath("./w:outlineLvl"):
                prop.append(node("outlineLvl", val=int(key[-1])-1))


def numbering(doc):
    root = doc.part.numbering_part.element
    abstract = node("abstractNum", abstractNumId=72)
    abstract.append(node("multiLevelType", val="multilevel"))
    for i, size in enumerate((15, 14, 13, 12)):
        level = node("lvl", ilvl=i)
        level.append(node("start", val=1))
        level.append(node("numFmt", val="decimal"))
        level.append(node("suff", val="space"))
        level.append(node("lvlText", val=".".join(f"%{j+1}" for j in range(i+1))))
        level.append(node("lvlJc", val="left"))
        props = node("rPr")
        props.append(node("rFonts", ascii="Arial", hAnsi="Arial", eastAsia=HEADING))
        props.append(node("b"))
        props.append(node("sz", val=size * 2))
        level.append(props)
        abstract.append(level)
    root.insert(0, abstract)
    instance = node("num", numId=72)
    instance.append(node("abstractNumId", val=72))
    root.append(instance)


class Report:
    def __init__(self, images, generated, pages):
        self.doc = Document()
        self.images = images
        self.generated = generated
        self.pages = pages
        self.outline = []
        self.refs, self.keys = [], {}
        self.figures, self.tables = [], []
        self.seq = [0, 0, 0]
        self.bookmark_count = 0
        self.toc = None
        sec = self.doc.sections[0]
        sec.page_height, sec.page_width = Mm(297), Mm(210)
        sec.top_margin, sec.bottom_margin = Mm(23), Mm(23)
        sec.left_margin, sec.right_margin = Mm(23), Mm(23)
        sec.header_distance, sec.footer_distance = Mm(11), Mm(11)
        sec.different_first_page_header_footer = True
        setup_styles(self.doc)
        numbering(self.doc)
        p = sec.footer.paragraphs[0]
        p.alignment = Align.CENTER
        style_text(field(p, "PAGE", 1), 10.5)
        core = self.doc.core_properties
        core.title, core.subject = TITLE, "数据库应用技术课程设计报告"
        core.author, core.last_modified_by, core.comments, core.keywords = "", "", "", ""
        core.identifier = ""
        core.created = core.modified = datetime.now(timezone.utc)
        settings = self.doc.settings.element
        settings.append(node("doNotCompressPictures"))
        settings.append(node("autoHyphenation", val="false"))

    def bookmark(self, p, key, write):
        self.bookmark_count += 1
        p._p.append(node("bookmarkStart", id=self.bookmark_count, name=key))
        write()
        p._p.append(node("bookmarkEnd", id=self.bookmark_count))

    def heading(self, level, text, fresh=False):
        self.seq[level-1] += 1
        self.seq[level:] = [0] * (len(self.seq) - level)
        code = ".".join(map(str, self.seq[:level]))
        p = self.doc.add_paragraph(style=f"Heading {level}")
        prop = p._p.get_or_add_pPr().get_or_add_numPr()
        prop.get_or_add_ilvl().val = level-1
        prop.get_or_add_numId().val = 72
        if fresh:
            p.paragraph_format.page_break_before = True
            p.paragraph_format.space_before = Pt(0)
        key = "chapter_" + code.replace(".", "_")

        def heading_runs():
            for part in re.findall(r"[\x00-\x7f]+|[^\x00-\x7f]+", text):
                pt = ((15, 14, 13) if part.isascii() else (16, 14, 12))[level - 1]
                style_text(p.add_run(part), pt, True, HEADING, "Arial")
        self.bookmark(p, key, heading_runs)
        self.outline.append((level, code, text, key))

    def text(self, msg):
        p = self.doc.add_paragraph(style=BODY)
        if p._p.getprevious() is not None and p._p.getprevious().tag == qn("w:tbl"):
            p.paragraph_format.space_before = Pt(6)
        chunks = re.split(r"\[\[([a-z_0-9]+)]]", msg)
        for i, line in enumerate(chunks):
            if i % 2:
                self.refs.append((field(p, f"REF {line} \\h", ""), line))
            elif line:
                p.add_run(line)
        return p

    def caption(self, key, title, figure):
        assert key not in self.keys
        pool = self.figures if figure else self.tables
        name, sequence = ("图", "Figure") if figure else ("表", "Table")
        number = len(pool) + 1
        pool.append((key, title))
        p = self.doc.add_paragraph(style="Caption")
        p.paragraph_format.keep_with_next = not figure

        def prefix():
            p.add_run(name + " ")
            field(p, f"SEQ {sequence} \\* ARABIC", number)
        self.bookmark(p, key, prefix)
        p.add_run("　" + title)
        self.keys[key] = f"{name} {number}"

    def figure(self, key, title, width=TEXT_WIDTH, source=None):
        f = source or self.images / (key + ".png")
        if not f.is_file():
            raise FileNotFoundError(f)
        if not source:
            # Keep the original image intact. Fit portrait and landscape windows to the available area.
            height_limit = {"login": 84, "edit_book": 77, "copies": 87, "admin_loans": 99}.get(key, 90)
            with Image.open(f) as im:
                width = min(width, height_limit * im.width / im.height)
        p = self.doc.add_paragraph(style="Report Image")
        pic = p.add_run().add_picture(str(f), width=Mm(width))
        pic._inline.docPr.set("descr", title)
        self.caption(key, title, True)

    def diagram(self, key, title, width=TEXT_WIDTH):
        generated = self.generated / (key + ".png")
        if key in ("layers", "loan_state"):
            generated = Path(__file__).resolve().parents[2] / "docs/06_testing/evidence/swarm/diagrams" / (key + ".png")
        self.figure(key, title, width, generated)

    def table(self, key, title, widths, head, rows, centered=(), padding=65):
        if abs(sum(widths) - TEXT_WIDTH) > 0.01:
            raise ValueError(f"{key}: columns sum to {sum(widths)} mm")
        self.caption(key, title, False)
        t = self.doc.add_table(rows=0, cols=len(widths))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        for index, width in enumerate(widths):
            t.columns[index].width = Mm(width)
        pr = t._tbl.tblPr
        rules = node("tblBorders")
        for name in ("top", "left", "bottom", "right", "insideH", "insideV"):
            rules.append(node(name, val="single" if name in ("top", "bottom") else "nil",
                              sz=10, color="000000"))
        pr.append(rules)
        margin = node("tblCellMar")
        for edge in ("top", "bottom", "left", "right"):
            margin.append(node(edge, w=padding if edge in ("top", "bottom") else 70, type="dxa"))
        pr.append(margin)
        for i, values in enumerate([head, *rows]):
            if len(values) != len(widths):
                raise ValueError(f"{key} mismatched columns")
            row = t.add_row()
            rp = row._tr.get_or_add_trPr()
            rp.append(node("cantSplit"))
            if i == 0:
                rp.append(node("tblHeader"))
            for j, cell in enumerate(row.cells):
                cell.width = Mm(widths[j])
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                cp = cell._tc.get_or_add_tcPr()
                if i == 0:
                    borders = node("tcBorders")
                    borders.append(node("bottom", val="single", sz=5, color="000000"))
                    cp.append(borders)
                p = cell.paragraphs[0]
                p.style = "Report Cell"
                p.alignment = Align.CENTER if j in centered else Align.LEFT
                p.paragraph_format.keep_with_next = i == 0
                style_text(p.add_run(str(values[j])), 10.5, i == 0)
        return t

    def cover(self, team):
        def center(text, pt, before, bold=False, cn=CN, title=False):
            p = self.doc.add_paragraph(style="Title" if title else "Normal")
            p.alignment = Align.CENTER
            p.paragraph_format.space_before = Pt(before)
            style_text(p.add_run(text), pt, bold, cn, "Arial" if bold else LATIN)
            return p
        center("山 东 大 学", 24, 67, True, HEADING)
        center("《数据库应用技术》课程设计报告", 17, 24, False)
        center(TITLE, 28, 95, True, HEADING, True)
        center("班　　级　　" + team["class"], 14, 117)
        center("小组成员　　" + "、".join(x["name"] for x in team["members"]), 14, 21)
        center("学　　号　　" + "、".join(x["id"] for x in team["members"]), 14, 21)
        center(team["date"], 14, 100)
        title = center("目　录", 16, 0, True, HEADING)
        title.paragraph_format.page_break_before = True
        title.paragraph_format.space_after = Pt(7)
        self.toc = title

    def add_toc(self):
        previous = self.toc
        entries = [item for item in self.outline if item[0] <= 2]
        for i, (level, code, title, key) in enumerate(entries):
            p = self.doc.add_paragraph(style=f"TOC {level}")
            previous._p.addnext(p._p)
            previous = p
            if i == 0:
                field_begin(p, r'TOC \o "1-2" \h \z \u')
            field(p, f'HYPERLINK \\l "{key}"', code + "　" + title)
            p.add_run("\t")
            field(p, f"PAGEREF {key} \\h", self.pages.get(key, "1"))
            if i == len(entries) - 1:
                field_end(p)

    def save(self, filename):
        self.add_toc()
        for run, key in self.refs:
            run.text = self.keys[key]
        # Omit stale counts and authoring application inherited from python-docx's template.
        raw = BytesIO()
        self.doc.save(raw)
        with ZipFile(raw) as source, ZipFile(filename, "x", compression=ZIP_DEFLATED) as dest:
            for name in source.namelist():
                data = source.read(name)
                if name == "docProps/app.xml":
                    ns = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
                    root = etree.Element(f"{{{ns}}}Properties", nsmap={None: ns})
                    etree.SubElement(root, f"{{{ns}}}Application").text = "python-docx"
                    data = etree.tostring(root, encoding="UTF-8", xml_declaration=True, standalone=True)
                dest.writestr(name, data)
