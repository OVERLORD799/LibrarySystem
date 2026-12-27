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
from PIL import Image
from pypdf import PdfReader
import pdfplumber

from build import data_from_database, digest, read_team, ROOT, SCREENS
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


def verify_group(docx, pdf, team, meta, folder):
    """Compare local identifiers in memory. Never add them to diagnostics or the manifest."""
    if meta["team_missing"]:
        check(team is None, "unexpected placeholders")
        return {"group_verified": False}
    check(team is not None, "Supply the local team file for this personalized report")
    group = read_team(team)
    doc = Document(docx)
    members = group["members"]
    fields = ("name", "id", "work", "rank")
    rows = [tuple(m[k] for k in fields) for m in members]
    check(rows == [tuple(c.text for c in row.cells) for row in doc.tables[0].rows[1:]], "group table mismatch")
    private = [group["class"], *(m[k] for m in members for k in ("name", "id"))]
    cover = [compact("班级" + group["class"]), compact("小组成员" + "、".join(m["name"] for m in members)),
             compact("学号" + "、".join(m["id"] for m in members)), compact(group["date"])]
    check([compact(p.text) for p in doc.paragraphs[3:7]] == cover, "cover contents mismatch")
    with ZipFile(docx) as z:
        content = z.read("word/document.xml").decode("utf8")
        check(not any(w in content for w in ("待补充", "待负责人", "表中占位行不代表小组人数", "按实际分工补充")), "placeholder")
        for name in z.namelist():
            if name != "word/document.xml" and name.endswith((".xml", ".rels")):
                raw = z.read(name).decode("utf-8")
                check(not any(v in raw for v in private), "personal value outside document body")
    with pdfplumber.open(pdf) as file:
        check(not any(v in str(file.metadata) for v in private), "PDF metadata contains personal data")
        cover_page, group_page = file.pages[0], file.pages[2]
        lines = [compact(s) for s in cover_page.extract_text().splitlines()]
        check(lines[-4:] == cover, "rendered cover mismatch")
        text = compact(group_page.extract_text())
        check(all(compact(v) in text for v in private), "missing group value")
        check(len(members) != 1 or "单人组" in text, "missing single-member statement")
        # Check the printed body of the first table column by column, including any line wraps.
        rules = sorted(v["top"] for v in group_page.lines if v["width"] > 455 and v["height"] < 1)
        check(len(rules) == 3, "first table must use three rules")
        x = 23
        for j, width in enumerate((30, 38, 66, 30)):
            left, right = (x * 72 / 25.4, (x + width) * 72 / 25.4)
            column = group_page.crop((left, rules[1], right, rules[2]))
            check(compact(column.extract_text() or "") == compact("".join(row[j] for row in rows)),
                  "printed group column mismatch")
            x += width
        for page in file.pages[1:]:
            if page.page_number != 3:
                value = compact(page.extract_text() or "")
                check(not any(compact(v) in value for v in private), "identity outside cover or group page")
    for file in folder.glob("*.json"):
        check(not any(v in file.read_text(encoding="utf8") for v in private), "unsafe audit metadata")
    return {"group_verified": True, "group_size": len(members), "identity_locations_verified": True}


def check_rendered_member(pdf, images, path):
    """Review the pixels of the single-member fields locally. No excerpts are exported."""
    group = read_team(path)
    if len(group["members"]) != 1:
        return
    person = group["members"][0]
    with pdfplumber.open(pdf) as file:
        for i in (1, 3):
            page = file.pages[i-1]
            expected = [group["class"], person["name"], person["id"]]
            if i == 1:
                expected.append(group["date"])
            lines = page.extract_text_lines()
            with Image.open(images / f"page-{i:02}.png") as raster:
                pixels = raster.convert("L")
                for value in expected:
                    value = compact(value)
                    matches = [line for line in lines if value in compact(line["text"])]
                    check(len(matches) == 1, "member field absent, split or ambiguous")
                    line = matches[0]
                    if i == 1:
                        check(abs((line["x0"] + line["x1"] - page.width) / 2) < 1.4, "cover alignment")
                    chars = [c for c in line["chars"] if c["text"].strip()]
                    text = "".join(c["text"] for c in chars)
                    start = text.find(value)
                    check(start >= 0, "glyph order")
                    for char in chars[start:start+len(value)]:
                        bbox = tuple(round(char[k] * 96 / 72) for k in ("x0", "top", "x1", "bottom"))
                        check(pixels.crop(bbox).getextrema()[0] < 172, "unpainted group glyph")


def audit(folder, screens, db, render, team=None):
    meta = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    check(not meta["inspection"], "Unrefreshed draft")
    check(meta["metadata_sha256"] == digest(db / "schema.json"), "SQL schema hash")
    check(meta["data"] == json.loads(json.dumps(data_from_database(db))), "SQL counts and service data")
    docx, pdf = (folder / (TITLE + ext) for ext in (".docx", ".pdf"))
    check(meta["docx_sha256"] == digest(docx) and meta["pdf_sha256"] == digest(pdf), "hash mismatch")
    checks = word(docx, meta, screens)
    trace, links = check_pdf(pdf, meta)
    checks.update(verify_group(docx, pdf, team, meta, folder))
    out = {"checks": checks, "local_pdf_links": links, "trace": trace,
           "docx_sha256": digest(docx), "pdf_sha256": digest(pdf)}
    if render:
        images = folder / "rendered"
        images.mkdir(exist_ok=True)
        subprocess.run(["pdftoppm", "-r", "96", "-png", str(pdf), str(images / "page")], check=True)
        check(len(list(images.glob("page-*.png"))) == len(trace), "render count")
        out["rendered_pages"] = len(trace)
        if team and checks.get("group_size") == 1:
            check_rendered_member(pdf, images, team)
            checks["member_glyphs_verified"] = True
    (folder / "audit.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"PASS pages={len(trace)} headings={len(meta['outline'])} figures={len(meta['figures'])} "
          f"tables={len(meta['tables'])} local_pdf_links={links} {checks}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--db", type=Path, default=ROOT / "docs/06_testing/evidence/r5/database")
    parser.add_argument("--screens", type=Path, required=True)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--team", type=Path)
    opts = parser.parse_args()
    audit(opts.folder, opts.screens, opts.db, opts.render, opts.team)
