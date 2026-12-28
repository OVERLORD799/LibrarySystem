"""Publish only the teacher handouts, using the uncompressed named folder as input."""
import argparse
from hashlib import sha256
from io import BytesIO
import subprocess
import sys

from pypdf import PdfReader

import course_access as course
from course_access import CARD, FIRST, FOLDER, GUIDE, REVIEW, ROOT, SUMS, require
from review_kit import database, teacher, usage

QUICK = "00_教师快速评阅指南.pdf"
DB = "02_数据库备份/数据库恢复说明.pdf"
UPDATES = (REVIEW, FIRST, DB, GUIDE, SUMS)
PREVIOUS = ROOT / "docs/06_testing/evidence/r52/before.sha256"
APPROVED = "9000f92c221ba206b23a8edf54fe51eafa9f883ccf59a21cd70732e92d7215ed"


def hashes(data):
    lines = data.decode("utf8").splitlines()
    mapping = {name: digest for digest, name in (line.split("  ", 1) for line in lines)}
    require(len(mapping) == len(lines), "Duplicate file")
    return mapping


def verify_input(files):
    # Preserve exact UTF-8 bytes of the pinned index even under Git autocrlf.
    previous = PREVIOUS.read_bytes().replace(b"\r\n", b"\n")
    require(sha256(previous).hexdigest() == course.INDEX_SHA, "Unexpected original index")
    old = hashes(previous)
    require(len(old) == 199 and course.manifest(files) == files[SUMS], "Wrong file hashes")
    now = hashes(files[SUMS])
    if QUICK not in now:
        require(previous == files[SUMS], "Use the named, uncompressed 200-file directory")
    else:
        require(now.keys() == old.keys() | {QUICK}, "Unexpected items")
        require({n for n in old if now[n] != old[n]} == set(UPDATES) - {SUMS}, "Protected file change")
    require(len(files) == len(now) + 1, "Unexpected file count")
    return sha256(files[SUMS]).hexdigest()


def start_here(card):
    # Only the first 16 lines of the existing offline card contain the common login instructions.
    lines = card.decode("utf-8-sig").splitlines()[:16]
    require(lines[0] == course.TITLE and len(lines) == 16, "Account card format")
    lines[0] = "先看 00_教师快速评阅指南.pdf    |    登录账户及密码"
    instructions = r"""
评阅入口    00_教师快速评阅指南.pdf
第 1 页说明运行与借还，第 2 页按课程评分项定位材料。
另有 00_演示账户及密码.txt 可单独打开。本目录仅供课程离线评阅。

1. 完整解压到本机新目录。无需编译，也无需打开 Markdown 文件。
   01_设计文档 中有同版 Word 和 PDF。指南中的页码按 PDF 顺序计算。

2. 打开 02_数据库备份\数据库恢复说明.pdf，先按第 2 页核对环境。
   推荐 Windows 10/11 x64、SQL Server 2022 Express 和 ODBC Driver 18 x64。
   本机 .\SQLEXPRESS 符合第 1 页条件时可用脚本恢复 LibrarySystem.bak。
   其他实例或脚本受限时见第 3–5 页。请只恢复到未使用的新库，切勿覆盖已有数据库。

3. 默认库名为 LibrarySystem。若换库名或实例，请先按恢复说明第 6 页修改
   03_程序\可运行程序\config\server.json，再双击 03_程序\可运行程序\启动程序.bat。

4. 先用管理员看图书、读者和借阅记录。退出登录，换普通读者借还《呐喊》，
   再借一次并在 10 分钟内撤销。最后换满额读者验证借阅限制。
   03_程序\程序使用说明.pdf 第 4–6 页可用临时数据验证管理功能及删除保护。

5. 退出登录，关闭客户端，再双击 03_程序\可运行程序\停止服务.bat。
   代码在 03_程序\项目源代码，审查入口见 README.md，编译方法见源码目录内的源代码构建说明.txt。
   SHA256SUMS.txt 列出本目录其余文件的相对路径和校验值。"""
    return ("\r\n".join(lines + instructions.splitlines()) + "\r\n").encode("utf-8-sig")


def render(files, values):
    updated = files | {QUICK: teacher.render(), REVIEW: course.review_readme(),
                       FIRST: start_here(files[CARD]), DB: database.render(),
                       GUIDE: usage.render(files[GUIDE], values)}
    for key in (FIRST, CARD):
        for value in values:
            require(updated[key].decode("utf-8-sig").count(value) == 1, "Plain text count")
    for name, count in ((GUIDE, 6), (QUICK, 2), (DB, 8)):
        doc = PdfReader(BytesIO(updated[name]))
        require(len(doc.pages) == count and not doc.is_encrypted, "PDF page count")
        for index, page in enumerate(doc.pages):
            text = page.extract_text()
            require(all(text.count(v) == int(name == GUIDE and index == 0) for v in values),
                    "PDF credential scope")
    updated[SUMS] = course.manifest(updated)
    verify_input(updated)
    return updated


def publish(apply, expected):
    require(not any(p.is_symlink() or getattr(p, "is_junction", lambda: False)()
                    for p in (FOLDER.parent.parent, FOLDER.parent, FOLDER)), "Unexpected link")
    subprocess.run(["git", "check-ignore", "-q", str(FOLDER)], cwd=ROOT, check=True)
    require(not subprocess.check_output(["git", "ls-files", "--", str(FOLDER)], cwd=ROOT), "Check Git index")
    before = course.inventory(FOLDER)
    source = verify_input(before)
    after = render(before, course.passwords())
    target = verify_input(after)
    print("input", source, "output", target, "files", len(after), "bytes", sum(map(len, after.values())))
    if not apply:
        return
    require(source == expected and target == APPROVED, "Unexpected revision")
    touched = []
    try:
        for name in (*UPDATES[:-1], QUICK, SUMS):
            path = FOLDER / name
            if name in before:
                require(path.stat().st_nlink == 1 and path.read_bytes() == before[name], "Concurrent change")
                if after[name] == before[name]:
                    continue
            # No temporary file may contain the card or the unredacted program guide.
            with path.open("wb" if name in before else "xb") as stream:
                touched.append(name)
                stream.write(after[name])
        require(course.inventory(FOLDER) == after, "Check published files")
    except BaseException:
        for name in reversed(touched):
            path = FOLDER / name
            if name in before:
                path.write_bytes(before[name])
            elif name == QUICK and after[name].startswith(path.read_bytes()):
                path.unlink()
        raise
    print("PASS verified after publication. Changed files:", len(touched))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--from-sha256")
    args = parser.parse_args()
    try:
        publish(args.apply, args.from_sha256)
    except Exception as err:
        import traceback
        frames = [(f.name, f.lineno) for f in traceback.extract_tb(err.__traceback__)]
        sys.exit(f"Publication stopped ({type(err).__name__}) at {frames}. Details withheld.")
