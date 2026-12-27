"""Validate the exported DOCX/PDF and render each page for separate visual inspection."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from lxml import etree
from pypdf import PdfReader
import pdfplumber

from build import data_from_database, digest, ROOT, SCREENS
from layout import BODY, TITLE
from schema import SCHEMA


def check(condition, name):
    if not condition:
        raise ValueError(name)


def compact(s):
    return re.sub(r"\s+", "", s)


def word(path, meta, screens):
    doc = Document(path)
    check(not doc.core_properties.author and not doc.core_properties.last_modified_by, "personal metadata")
    check(len(doc.inline_shapes) == len(meta["figures"]), "picture count")
    check(len(doc.tables) == len(meta["tables"]), "native tables")
    for sty, cn, en, pt, bold in [
        (BODY, "宋体", "Times New Roman", 12, False),
        ("Report Cell", "宋体", "Times New Roman", 10.5, False),
        ("Caption", "宋体", "宋体", 10.5, True),
        ("Heading 1", "黑体", "Arial", 16, True),
        ("Heading 2", "黑体", "Arial", 14, True),
        ("Heading 3", "黑体", "Arial", 12, True),
    ]:
        style = doc.styles[sty]
        check(style.font.size.pt == pt and style.font.bold == bold and style.font.name == en, sty)
        check(style.element.rPr.rFonts.get(qn("w:eastAsia")) == cn, f"eastAsia {sty}")
    body = doc.styles[BODY]
    check(body.paragraph_format.line_spacing == 1.5, "line spacing")
    check(body.element.pPr.ind.get(qn("w:firstLineChars")) == "200", "indentation")
    for table in doc.tables:
        check(table.rows[0]._tr.xpath("./w:trPr/w:tblHeader"), "repeat header")
        for row in table.rows:
            check(row._tr.xpath("./w:trPr/w:cantSplit"), "split row")
            for cell in row.cells:
                for p in cell.paragraphs:
                    check(p.style.name == "Report Cell", "table style")
                    for run in p.runs:
                        check(run.font.size.pt == 10.5 and run.font.name == "Times New Roman", "table font")
    keys = [t[0] for t in meta["tables"]]
    for relation, rows in SCHEMA.items():
        i = keys.index("dict_" + relation.lower())
        values = [tuple(c.text for c in row.cells) for row in doc.tables[i].rows[1:]]
        check(values == rows, f"embedded table {relation}")
    audit = []
    with ZipFile(path) as file:
        for name in file.namelist():
            if name.endswith((".xml", ".rels")):
                xml = file.read(name).decode("utf8")
                check(not re.search(r'file:/+|TargetMode="External"|[a-z]:[\\/]Users[\\/]|AppData[\\/]', xml,
                                    flags=re.I), f"external path: {name}")
        document = etree.fromstring(file.read("word/document.xml"))
        ns = {"w": document.nsmap["w"]}
        fields = [s.strip() for s in document.xpath("//w:instrText/text()", namespaces=ns)]
        for code, count in [("TOC", 1), ("SEQ Figure", len(meta["figures"])), ("SEQ Table", len(meta["tables"])),
                            ("PAGEREF", sum(row[0] <= 2 for row in meta["outline"]))]:
            check(sum(s.startswith(code) for s in fields) == count, code)
        references = [s.split()[1] for s in fields if s.startswith("REF ")]
        targets = set(document.xpath("//w:bookmarkStart/@w:name", namespaces=ns))
        check(set(references) <= targets, "reference targets")
        check(any("PAGE" in file.read(n).decode("utf8") for n in file.namelist() if n.startswith("word/footer")),
              "footer field")
        import hashlib
        hashes = {hashlib.sha256(file.read(n)).hexdigest() for n in file.namelist() if n.startswith("word/media/")}
        for key in SCREENS:
            check(meta["screens"][key] == digest(screens / (key + ".png")) and meta["screens"][key] in hashes,
                  f"unmodified source capture {key}")
            audit.append(key)
    return {"original_screens": len(audit), "word_refs": len(references), "fields": len(fields)}


def check_pdf(path, meta):
    pdf = PdfReader(path)
    check(not pdf.is_encrypted and not pdf.metadata.author, "PDF metadata")
    check(len(pdf.pages) == meta["pages"], "page count")
    dests = []
    annotations = 0
    for i, page in enumerate(pdf.pages, 1):
        for ref in page.get("/Annots", []):
            annot = ref.get_object()
            check("/A" not in annot and "/Dest" in annot, f"non-local action on p.{i}")
            target = pdf.get_page_number(annot["/Dest"][0].get_object()) + 1
            check(0 < target <= len(pdf.pages), f"link target on p.{i}")
            if i == 2:
                dests.append(target)
            annotations += 1
    toc = [meta["toc"][key] for level, code, title, key in meta["outline"] if level <= 2]
    check(Counter(dests) == Counter(toc * 2), "PDF TOC links")
    body = []
    with pdfplumber.open(path) as exported:
        all_texts = [compact(page.extract_text() or "") for page in exported.pages]
        toc_lines = [compact(l) for l in exported.pages[1].extract_text().splitlines()]
        for level, code, title, key in meta["outline"]:
            n = meta["toc"][key]
            if level <= 2:
                check(any(re.fullmatch(re.escape(code + compact(title)) + r"\.+" + str(n), line)
                          for line in toc_lines), f"TOC {title} p.{n}")
            page = exported.pages[n-1]
            hs = "".join(c["text"] for c in page.chars if "SimHei" in c["fontname"])
            check(title in hs, f"visible heading {title}")
            cs = [c for c in page.chars if "SimHei" in c["fontname"]]
            offset = hs.index(title)
            chunk = cs[offset:offset+len(title)]
            expected = (16, 14, 12)[level-1]
            check(all(abs(c["size"] - expected) < .12 for c in chunk), f"Chinese heading {title}")
            adjacent = [c for c in page.chars if abs(c["top"] - chunk[0]["top"]) < 6 and "Arial-Bold" in c["fontname"]]
            check("".join(c["text"] for c in adjacent) == code, f"heading number {code}")
            check(all(abs(c["size"] - (15, 14, 13)[level-1]) < .12 for c in adjacent), f"Latin heading {title}")
        for i, (page, text) in enumerate(zip(exported.pages, all_texts), 1):
            check(len(text) > 16 and abs(page.width - 595.3) < 1 and abs(page.height - 841.9) < 1, f"A4 p.{i}")
            check(not re.search(r"错误!|错误！|Error!|未找到引用源|未定义书签|\ufffd|[a-zA-Z]:\\|file:/+|\[\[", text),
                  f"text p.{i}")
            if i != 1:
                footer = [c for c in page.chars if c["top"] > 785]
                check("".join(c["text"] for c in footer) == str(i), f"page number {i}")
            chars = [c for c in page.chars if c["top"] <= 785 and c["text"].strip()]
            check(all(c["x0"] >= 63 and c["x1"] <= 533 and c["top"] >= 62 and c["bottom"] <= 780 for c in chars),
                  f"outside text area p.{i}")
            pics = sorted(page.images, key=lambda v: v["top"])
            lines = sorted(v["top"] for v in page.lines if v["width"] > 455 and v["height"] < 1)
            figures = [(num, name) for num, (_, name) in enumerate(meta["figures"], 1)
                       if f"图{num}" + compact(name) in text]
            tables = [(num, name) for num, (_, name) in enumerate(meta["tables"], 1)
                      if f"表{num}" + compact(name) in text]
            check(len(pics) == len(figures), f"figure captions #{i} {figures}")
            check(len(lines) == len(tables)*3, f"three rules #{i} {tables} {lines}")
            if i >= 3:
                check(all(any(s in c["fontname"] for s in ("SimHei", "SimSun", "TimesNewRoman", "Arial"))
                          for c in chars), f"unexpected font substitution p.{i}")
            for j, (pic, (num, name)) in enumerate(zip(pics, figures)):
                check(abs((pic["x0"] + pic["x1"]) - page.width) < 2 and pic["bottom"] <= 764,
                      f"picture geometry: {name}")
                check(not any(pic["top"]+1 < (c["bottom"]+c["top"])/2 < pic["bottom"]-1
                              for c in chars), f"overlap #{i}")
                cap = compact("".join(c["text"] for c in chars if pic["bottom"] <= c["top"] < pic["bottom"]+23))
                check(f"图{num}" + compact(name) in cap, f"caption below {name}")
            for j, (num, name) in enumerate(tables):
                top, mid, bottom = lines[j*3:j*3+3]
                caption = compact("".join(c["text"] for c in chars if top-32 < c["top"] < top))
                check(f"表{num}" + compact(name) in caption, f"caption above {name}")
                table_chars = [c for c in chars if top < c["top"] < bottom]
                check(table_chars and all(abs(c["size"]-10.5) < .12 for c in table_chars), f"table type p.{i}")
                check(all(c["bottom"] <= bottom + 0.2 for c in table_chars), f"table baseline p.{i}")
            body.append({"page": i, "figures": [v[0] for v in figures], "tables": [v[0] for v in tables],
                         "bottom_pt": round(max(c["bottom"] for c in chars), 1)})
    for kind in ("figures", "tables"):
        ordered = [k for p in body for k in p[kind]]
        check(ordered == list(range(1, len(meta[kind])+1)), kind)
    return body, annotations


def audit(folder, screens, db, render):
    meta = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    check(not meta["inspection"], "Unrefreshed draft")
    check(meta["metadata_sha256"] == digest(db / "schema.json"), "SQL schema hash")
    check(meta["data"] == json.loads(json.dumps(data_from_database(db))), "SQL counts and service data")
    docx, pdf = (folder / (TITLE + ext) for ext in (".docx", ".pdf"))
    check(meta["docx_sha256"] == digest(docx) and meta["pdf_sha256"] == digest(pdf), "hash mismatch")
    checks = word(docx, meta, screens)
    trace, links = check_pdf(pdf, meta)
    out = {"checks": checks, "local_pdf_links": links, "trace": trace,
           "docx_sha256": digest(docx), "pdf_sha256": digest(pdf)}
    print(f"PASS pages={len(trace)} headings={len(meta['outline'])} figures={len(meta['figures'])} "
          f"tables={len(meta['tables'])} local_pdf_links={links} {checks}")
    if render:
        images = folder / "rendered"
        images.mkdir(exist_ok=True)
        subprocess.run(["pdftoppm", "-r", "96", "-png", str(pdf), str(images / "page")], check=True)
        check(len(list(images.glob("page-*.png"))) == len(trace), "render count")
        out["rendered_pages"] = len(trace)
    (folder / "audit.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--db", type=Path, default=ROOT / "docs/06_testing/evidence/r5/database")
    parser.add_argument("--screens", type=Path, required=True)
    parser.add_argument("--render", action="store_true")
    opts = parser.parse_args()
    audit(opts.folder, opts.screens, opts.db, opts.render)
