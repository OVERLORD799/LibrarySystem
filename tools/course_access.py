"""Prepare the review guide and offline course-access documents for the pinned R5 package."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics

from release.manuals import Guide, H, LEFT, RIGHT, INK, NAVY, MUTED, GREEN, PAPER, GOLD

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "delivery/named/LibrarySystem_R5_Candidate"
ARCHIVE = FOLDER.with_suffix(".zip")
ZIP_SHA = "eb78d4bfd9e82019cb52d1fb1ea863d96cfae53afeb8088f3d6297cfb0502933"
ACCOUNT_INDEX_SHA = "aada9486be28871d41323b00fc7c857f4a981461809596c848c465fdfc2dda00"
INDEX_SHA = "4555bb7536719db82a9bbf404224410082a2290300962fb051712015c7e60b8d"
REVIEW = "README.md"
FIRST, CARD = "请先阅读.txt", "00_演示账户及密码.txt"
GUIDE, SUMS = "03_程序/程序使用说明.pdf", "SHA256SUMS.txt"
DOCUMENTS = (FIRST, CARD, GUIDE)
LOGINS = ("librarian", "20260001", "20260002")
ROLES = ("Administrator", "Reader", "Reader at limit")
TITLE = "图书管理系统    登录账户及密码"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def passwords():
    lines = (ROOT / "secrets/r5_demo_card.secret").read_text(encoding="utf-8-sig").splitlines()
    require(len(lines) == 5 and lines[1] == "Login / role / passphrase", "Private card format")
    result = {}
    for line in lines[2:]:
        name, role, value = line.split(" / ")
        require(name in LOGINS and role == ROLES[LOGINS.index(name)] and
                re.fullmatch(r"[A-Za-z0-9_-]{20}", value), "Private card field")
        result[name] = value
    require(set(result) == set(LOGINS) and len(set(result.values())) == 3, "Private card mapping")
    return tuple(result[key] for key in LOGINS)


def baseline():
    require(sha256(ARCHIVE.read_bytes()).hexdigest() == ZIP_SHA, "Unrecognized R5 archive")
    with ZipFile(ARCHIVE) as z:
        prefix = FOLDER.name + "/"
        require(len(z.namelist()) == 198 and all(n.startswith(prefix) for n in z.namelist()), "R5 entries")
        return {name[len(prefix):]: z.read(name) for name in z.namelist()}


def inventory(folder):
    def link(p):
        return p.is_symlink() or getattr(p, "is_junction", lambda: False)()

    require(folder.is_dir() and not link(folder), "Use a local directory")
    files = {}
    for p in folder.rglob("*"):
        require(not link(p), "Unexpected link")
        if p.is_file():
            files[p.relative_to(folder).as_posix()] = p.read_bytes()
    return files


def manifest(files):
    return "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())
                   if name != SUMS).encode("utf-8")


def text_documents(original, values):
    lines = [TITLE, "=" * 48]
    for name, value, role in zip(LOGINS, values, (
            "系统管理员（推荐先用）   管理图书、读者及查询借阅记录",
            "普通读者                 查找图书、借阅、归还及撤销",
            "额度已满读者             尝试借阅有库存的图书，查看额度提示")):
        lines.extend([role, "登录名：" + name, "密码：" + value, "-" * 48])
    lines += ["首次使用请先恢复数据库，再启动程序。以上账户仅供本课程作业离线演示。",
              "复制密码时只选取冒号后的内容，区分大小写。"]

    def windows(extra):
        return ("\r\n".join(lines + [""] + extra) + "\r\n").encode("utf-8-sig")

    notes = original.decode("utf-8-sig").splitlines()
    handoff = [i for i, s in enumerate(notes) if s.startswith("5.  ")]
    require(len(handoff) == 1, "Expected R5 instructions")
    notes[handoff[0]] = "5.  登录资料也可在根目录的 00_演示账户及密码.txt 和《程序使用说明》首页查看。"
    return {FIRST: windows(notes), CARD: windows([
        "《数据库恢复说明》中的演示卡即本文件。以上账户仅用于登录图书管理系统。",
        "恢复数据库后，双击 03_程序\\可运行程序\\启动程序.bat。",
        "切换身份时，请先在工作台左下角点击“退出登录”。",
        "请仅在授权的课程评阅环境内使用，勿公开转发。"])}


def usage_pdf(original, values):
    # Render the cover in memory. The two original procedure pages are imported unchanged.
    g = Guide(FOLDER / "03_程序", "程序使用说明", "03", 3)
    title = "演示账户与登录密码"
    g.start(title, "建议先用系统管理员查看馆藏和读者资料，再切换为普通读者体验借阅、归还与撤销。")
    widths = (99, 81, 159, RIGHT - LEFT - 339)
    x = [LEFT + sum(widths[:i]) for i in range(4)]
    g.box(LEFT, 158, RIGHT - LEFT, 32, NAVY, 4)
    g.box(LEFT, 180, RIGHT - LEFT, 10, NAVY)
    for i, heading in enumerate(("身份", "登录名", "登录密码", "推荐体验功能")):
        g.text(x[i] + 10, 179, heading, 10.7, "bold", "#ffffff")
    roles = ("系统管理员", "普通读者", "额度已满读者")
    actions = ("管理图书和读者，查询借阅记录", "查找图书，借阅、归还及撤销", "借阅有库存的图书，查看额度提示")
    for i in range(len(LOGINS)):
        top = 190 + i * 42
        g.box(LEFT, top, RIGHT - LEFT, 42, ("#dbf0e6", "#f1f8f5", "#f1f8f5")[i])
        g.line(top + 42)
        if i == 0:
            g.box(LEFT, top, 3, 42, GREEN)
            g.box(LEFT + 67, top + 12, 26, 17, GOLD, 4)
            g.text(LEFT + 71, top + 24, "首选", 8.8, "bold", NAVY)
        g.text(x[0] + 10, top + 25, roles[i], 10.6, "bold", NAVY)
        g.text(x[3]+10, top+25, actions[i], 10.0, "ui", INK, RIGHT-6)
    # Keep cells in vertical runs so PDF readers don't append a synthetic space to a selection.
    for i, name in enumerate(LOGINS):
        top = 190 + i * 42
        g.text(x[1] + 10, top + 25, name, 11.5, "code", NAVY, x[2] - 6)
    for i, value in enumerate(values):
        top = 190 + i * 42
        # One text object per password. Never put a secret in a layout exception.
        require(pdfmetrics.stringWidth(value, "code", 12) < widths[2]-20, "Password width")
        g.c.setFillColor(HexColor(NAVY if i == 0 else INK))
        g.c.setFont("code", 12)
        g.c.drawString(x[2]+10, H-top-25, value)
    g.text(LEFT, 339, "仅供本课程离线演示。可选中表中密码直接复制，粘贴时请勿带入空格或换行。", 10.4, "ui", MUTED)

    g.head(382, "01", "首次使用先恢复数据库")
    g.body(407, "建议使用 Windows 11 x64。请安装 SQL Server 2022 Express 和 64 位 ODBC",
           r"Driver 18 for SQL Server。按《数据库恢复说明》在本机 .\SQLEXPRESS 默认",
           "服务身份下恢复到新库。日常运行只需目标库业务权限，无需开发工具或 Qt SDK。")
    g.head(489, "02", "打开 03_程序 下的「可运行程序」")
    g.body(514, "核对 config/server.json。默认库名为 LibrarySystem，端口为 18080。",
           "使用其他库名时先按第 3 页修改配置，再双击「启动程序.bat」。")
    g.photo("login", LEFT, 555, 223, 136)
    g.box(282, 555, RIGHT-282, 136, PAPER, 5)
    g.text(296, 581, "登录与切换身份", 11.8, "bold", GREEN)
    for i, line in enumerate(("在登录窗口输入上表中的登录名和密码。",
                              "切换身份前，先在左下角点击「退出登录」。",
                              "会话有效期为两小时，到期后请重新登录。",
                              "也可从根目录的演示卡中复制登录资料。")):
        g.text(296, 605+i*21, line, 10.5, "ui", INK, RIGHT-8)
    g.head(726, "03", "结束演示")
    g.body(750, "先退出登录并关闭客户端，再从同一目录、同一 Windows 会话双击「停止服务.bat」。",
           "仅关闭客户端会保留本机服务。")

    cover = PdfReader(BytesIO(g.c.getpdfdata()))
    previous = PdfReader(BytesIO(original))
    require(len(cover.pages) == 1 and len(previous.pages) == 3, "Guide page count")
    writer = PdfWriter()
    writer.add_page(cover.pages[0])
    writer.add_outline_item(title, 0)
    for i in (1, 2):
        writer.add_page(previous.pages[i])
        writer.add_outline_item(previous.outline[i].title, i)
    writer.add_metadata({k: str(v) for k, v in previous.metadata.items()})
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def review_readme(source=None):
    # Share the teacher-facing portion with the repository, without the internal development notes.
    text, mark, _ = (source or (ROOT / REVIEW).read_text(encoding="utf-8-sig")).partition("<!-- 课程包导读结束 -->")
    require(mark and "## 课程评阅指南" in text, "Missing review guide")
    text = re.sub(r"^本机课程包位于 .*\n\n", "", text, flags=re.M)
    text = re.sub(r"\]\((src|database|include)/", r"](03_程序/项目源代码/\1/", text)
    text = re.sub(r"`((?:0[0-3]_)[^`\n]+\.(?:pdf|txt|json))`", r"[\1](\1)", text)
    return (text.rstrip() + "\n").replace("\n", "\r\n").encode("utf-8-sig")


def documents(original, values):
    result = text_documents(original[FIRST], values)
    result[GUIDE] = usage_pdf(original[GUIDE], values)
    require(sha256(manifest(original | result)).hexdigest() == ACCOUNT_INDEX_SHA,
            "The approved R5.1 account documents must remain unchanged")
    # The historical R5.1 verifier must not import newer navigation from the working tree.
    source = subprocess.check_output(["git", "show", "23b14c97191db38ce3239d573c6253f7f5ddc078:README.md"],
                                     cwd=ROOT).decode("utf-8-sig")
    result[REVIEW] = review_readme(source)
    result[SUMS] = manifest(original | result)
    return result


def publish():
    require(not any(getattr(p, "is_junction", lambda: False)() or p.is_symlink()
                    for p in (FOLDER, FOLDER.parent, FOLDER.parent.parent)), "Unexpected delivery path")
    subprocess.run(["git", "check-ignore", "-q", str(FOLDER)], cwd=ROOT, check=True)
    require(not subprocess.check_output(["git", "ls-files", "--", str(FOLDER)], cwd=ROOT),
            "Candidate must be outside the Git index")
    for name in (FIRST, GUIDE, SUMS):
        require((FOLDER / name).stat().st_nlink == 1, "Shared candidate file")
    original = baseline()
    before = inventory(FOLDER)
    require(before == original, "Only an untouched R5 folder can be updated")
    values = passwords()
    changes = documents(original, values)
    # Reject any change to the approved document set, including a different private card.
    require(sha256(changes[SUMS]).hexdigest() == INDEX_SHA, "Unrecognized R5.1 manifest")
    require(all(changes[key].decode("utf-8-sig").count(value) == 1
                for key in (CARD, FIRST) for value in values), "Text content")
    first_page = PdfReader(BytesIO(changes[GUIDE])).pages[0].extract_text()
    require(all(first_page.count(value) == 1 for value in values), "PDF content")
    written = []
    try:
        # No credential-bearing staging files. Write only the approved paths, manifest last.
        for name in (REVIEW, CARD, FIRST, GUIDE, SUMS):
            file = FOLDER / name
            if name in original:
                require(file.read_bytes() == original[name], "Concurrent change")
            with file.open("wb" if name in original else "xb") as stream:
                written.append(name)
                stream.write(changes[name])
        require(inventory(FOLDER) == original | changes, "Written candidate differs")
    except BaseException:
        for name in reversed(written):
            path = FOLDER / name
            if name in original:
                path.write_bytes(original[name])
            elif changes[name].startswith(path.read_bytes()):
                path.unlink()
        raise
    print("PASS review guide, course documents and SHA256SUMS.txt updated. R5 ZIP untouched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", required=True)
    parser.parse_args()
    try:
        publish()
    except Exception:
        sys.exit("Course documentation update refused. Check archive, original directory, fonts and private card.")
