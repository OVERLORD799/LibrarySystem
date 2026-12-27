"""Render both course handbooks. Python 3.10+, ReportLab, Windows fonts."""
import argparse
import os
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "docs/06_testing/evidence/r5/gui"
FONTS = Path(os.environ["WINDIR"]) / "Fonts"
W, H = A4
NAVY, GREEN, GOLD, INK = "#103e36", "#0f715f", "#f3c66a", "#20352f"
MUTED, BORDER, PAPER = "#4c665f", "#ceded6", "#eff6f3"
LEFT, RIGHT = 42, W - 42
for key, name in (("ui", "msyh.ttc"), ("bold", "msyhbd.ttc"), ("code", "consola.ttf")):
    pdfmetrics.registerFont(TTFont(key, str(FONTS / name), subfontIndex=0))


class Guide:
    def __init__(self, folder, title, section, count):
        self.output = folder / (title + ".pdf")
        self.title, self.section, self.count = title, section, count
        self.c = Canvas(str(self.output), pagesize=A4, invariant=True, pageCompression=1)
        self.c.setTitle("图书管理系统 · " + title)
        self.c.setAuthor("图书管理系统课程设计小组")
        self.c.setSubject("本地部署与使用")
        self.number = 0

    def line(self, y, x=LEFT, end=RIGHT, color=BORDER):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(0.65)
        self.c.line(x, H-y, end, H-y)

    def box(self, x, y, width, height, color, radius=0):
        self.c.setFillColor(HexColor(color))
        self.c.roundRect(x, H-y-height, width, height, radius, stroke=0, fill=1)

    def text(self, x, y, s, size=11.4, font="ui", color=INK, end=RIGHT):
        width = pdfmetrics.stringWidth(s, font, size)
        if x + width > end + .35 or not 0 < y < H:
            raise ValueError((s, round(width), round(end-x)))
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        self.c.drawString(x, H-y, s)

    def start(self, title, sub):
        if self.number:
            self.c.showPage()
        self.number += 1
        self.c.bookmarkPage(str(self.number))
        self.c.addOutlineEntry(title, str(self.number))
        self.box(LEFT, 36, 20, 20, NAVY, 4)
        self.box(LEFT+5, 41, 4, 10, GOLD, 1)
        self.box(LEFT+11, 41, 4, 10, "#ffffff", 1)
        self.text(71, 51, "图书管理系统", 12, "bold", NAVY)
        self.text(159, 51, "LIBRARY SYSTEM", 10, "code", MUTED)
        self.text(438, 51, self.section + "   /   " + self.title, 10, "bold", GREEN)
        self.line(70)
        self.text(LEFT, 111, title, 24, "bold", NAVY)
        self.text(LEFT, 138, sub, 11, "ui", MUTED)
        self.line(787)
        self.text(LEFT, 807, "数据库应用技术     /     图书管理系统", 9.4, "ui", MUTED)
        self.text(503, 807, f"{self.number:02} / {self.count:02}", 11, "code", GREEN)

    def head(self, y, n, s):
        self.text(LEFT, y, n, 14, "code", GREEN)
        self.text(69, y, s, 14, "bold", NAVY)

    def body(self, y, *lines):
        for k, s in enumerate(lines):
            self.text(LEFT, y+20*k, s)

    def command(self, y, *lines):
        self.box(LEFT, y, RIGHT-LEFT, 21+18*len(lines), NAVY, 4)
        for k, s in enumerate(lines):
            self.text(54, y+23+k*18, s, 10.4, "code", "#f7fff9", RIGHT-10)

    def note(self, y, label, *lines):
        h = 40+18*len(lines)
        self.box(LEFT, y, RIGHT-LEFT, h, PAPER, 4)
        self.box(LEFT, y+10, 3, h-20, GREEN)
        self.text(56, y+21, label, 11.4, "bold", GREEN)
        for k, s in enumerate(lines):
            self.text(56, y+41+k*18, s, 10.6, "ui", INK, RIGHT-10)

    def grid(self, y, widths, rows, height=32, numeric=()):
        xs = [LEFT + sum(widths[:n]) for n in range(len(widths))]
        assert abs(sum(widths)-(RIGHT-LEFT)) < 1
        self.box(LEFT, y, RIGHT-LEFT, height, PAPER)
        for idx, row in enumerate(rows):
            assert len(row) == len(widths)
            for j, text in enumerate(row):
                self.text(xs[j]+9, y+height/2+4, text, 10.4,
                          "bold" if not idx else "code" if j in numeric else "ui",
                          NAVY if idx == 0 else INK, xs[j] + widths[j] - 5)
            y += height
            self.line(y)
        if y > 777:
            raise ValueError(y)

    def photo(self, name, x, y, w, h):
        self.c.drawImage(str(SHOTS / f"{name}.png"), x, H-y-h, w, h,
                         preserveAspectRatio=True, anchor="c", mask="auto")

    def finish(self):
        assert self.number == self.count
        self.c.save()
        print(self.output.name, self.number, "pages", self.output.stat().st_size, "bytes")


def restore(folder):
    g = Guide(folder, "数据库恢复说明", "02", 2)
    g.start("把备份恢复到新数据库", "适用于本机 SQL Server 2022 Express。只创建新库，保留已有数据库和原备份。")
    g.head(178, "01", "核对实例和权限")
    g.body(204, r"使用 64 位 Windows PowerShell 5.1。自动脚本连接本机 .\SQLEXPRESS，",
           r"按默认服务身份 NT SERVICE\MSSQL$SQLEXPRESS 授予临时备份的读取权限。",
           "请由可创建、恢复并检查数据库的 Windows 用户操作。其他实例或自定义服务",
           "身份请交由数据库管理员处理。运行应用还需安装 64 位 ODBC Driver 18。")
    g.head(308, "02", "完整解压，在 02_数据库备份 目录打开 PowerShell")
    g.body(334, "保留全部脚本及 SQL 文件。先核对备份来源及下页的校验值。若没有同名库，",
           "运行下列命令。执行策略只对这次进程生效，默认新库名为 LibrarySystem。")
    command = r"powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\restore_course.ps1"
    g.command(371, command)
    g.note(427, "已存在同名库时，先保留原库并核实来源",
           "如需独立演示，可在上方命令末尾加一个空格及下列参数，整行一起运行。",
           "-Database LibrarySystem_R5_QA_Demo01",
           "仅选未用过的名字。随后将程序配置的 database.name 改成该新库名。")
    g.head(565, "03", "等待恢复并核对结果")
    g.body(592, "脚本先检查文件与校验和，再用 WITH MOVE 将数据、日志写到新的物理文件。",
           "成功时，控制台会依次出现下列检查结果。若失败，请保留现场，按下一页排查。")
    g.command(635, "RESTORE DATABASE [...] WITH MOVE, CHECKSUM, RECOVERY PASS",
              "DBCC CHECKDB PASS [...]",
              "Course consistency PASS [...]",
              "Metadata PASS tables=7 columns=38 PK=7 UQ=4 FK=6 CHECK=15 ...")
    g.text(LEFT, 753, "恢复后直接使用原有演示账户。无需再运行建表、样例初始化或账户激活脚本。", 10.7, "bold", GREEN)
    g.start("核对初始数据与排查故障", "以下行数用于核对刚刚恢复、尚未进行任何借阅或维护操作的副本。")
    g.grid(164, (169, 66, 276), [
        ("数据表", "行数", "核对内容"),
        ("BookCategories", "8", "图书类别"),
        ("Books", "24", "每条书目归入一个图书类别"),
        ("BookCopies", "56", "50 册可借，6 册在借"),
        ("ReaderCategories", "3", "本科生、研究生、访学人员"),
        ("Readers", "10", "虚构读者，编号按字符串保存"),
        ("Accounts", "11", "1 个管理员账户、10 个绑定读者的账户"),
        ("Loans", "13", "6 笔在借、5 笔已还、2 笔撤销")], 28, (0, 1))
    g.head(426, "04", "校验完整备份")
    g.body(452, "LibrarySystem.bak 文件应为 5,230,592 字节，含一份完整备份，兼容级别 160。",
           "可用下列命令检查 SHA-256。校验值应与第二行一致。")
    g.command(490, r"(Get-FileHash .\LibrarySystem.bak -Algorithm SHA256).Hash",
              "7660E13B8B0702880E5BCF143A420DB10FA55BD9EC2368F055EA0DF170491591")
    g.head(582, "05", "按故障现象检查")
    g.grid(598, (153, 358), [
        ("现象", "处理办法"),
        ("文件校验失败", "停止操作。从可信原件完整解压到新目录，勿改校验值。"),
        ("实例或权限错误", "确认服务已启动、版本为 2022 Express，检查登录及建库权限。"),
        ("无法读取临时副本", "核查服务身份、临时目录与磁盘空间。不要放开整个用户目录。"),
        ("已恢复但无法登录", "核对实例名、库名及程序运行用户权限，并使用配套的演示卡。")], 28)
    g.text(LEFT, 761, "备份含演示账户密码编码及原生备份头元数据，仅供授权课程评阅。", 10.5, "ui", MUTED)
    g.finish()


def usage(folder):
    g = Guide(folder, "程序使用说明", "03", 3)
    g.start("从解压到登录", "程序只在本机运行。已配好数据库的电脑无需开发工具、Qt 开发包或 PowerShell 7。")
    g.head(179, "01", "确认本机环境")
    g.body(205, "建议使用 Windows 11 x64。安装 SQL Server 2022 Express 和 64 位 ODBC",
           r"Driver 18 for SQL Server。按《数据库恢复说明》在本机 .\SQLEXPRESS 默认",
           "服务身份下恢复一个新库。日常运行用户须有目标库业务权限，无需建库权限。")
    g.head(295, "02", "打开 03_程序 下的「可运行程序」")
    g.body(322, "检查 config/server.json。默认库名为 LibrarySystem，本机端口为 18080。",
           "如果恢复到了其他库，请先按第 3 页修改配置，再双击「启动程序.bat」。")
    g.photo("login", LEFT, 372, 301, 184)
    g.text(363, 391, "选择演示身份", 12, "bold", NAVY)
    g.text(363, 423, "librarian", 12, "code", GREEN)
    g.text(363, 443, "管理员，维护书目与读者。", 10.5)
    g.text(363, 472, "20260001", 12, "code", GREEN)
    g.text(363, 492, "普通读者，可演示借还。", 10.5)
    g.text(363, 521, "20260002", 12, "code", GREEN)
    g.text(363, 541, "已达额度，可演示上限提示。", 10.5)
    g.note(577, "登录凭据由交付人单独提供", "请使用对应演示卡上的密码。不要把密码写进配置文件。切换账户前，在左下角点击",
           "「退出登录」。会话从登录时起有效两小时，到期后请重新登录。")
    g.head(692, "03", "离开时关闭程序")
    g.body(718, "先退出登录并关闭客户端，再双击「停止服务.bat」。单独关闭客户端会保留",
           "本机服务。请从启动服务的同一目录、同一 Windows 会话停止服务。")
    g.start("用一次借还核对系统", "从未写入的演示副本开始。以下数字以初始数据为准，已操作过的副本请以实际库存为准。")
    g.photo("catalog", LEFT, 161, RIGHT-LEFT, 305)
    g.text(LEFT, 484, "读者端「图书查询与借阅」中的可借数量会随借阅和归还而变化。", 10.2, "ui", MUTED)
    g.head(525, "01", "以普通读者 20260001 登录")
    g.body(550, "搜索《呐喊》，选中书目后点击「借阅此书」并确认。在「当前借阅」查看副本号、",
           "借期和应还日。刷新后可借数由 3 变为 2。选中记录归还，库存应恢复为 3。")
    g.head(611, "02", "演示撤销并保留历史")
    g.body(636, "再次借阅同一书目，在借出后 10 分钟内撤销误借。打开「历史借阅」，应能看到",
           "已归还和已撤销的两笔记录。超过时限只能正常归还，逾期也可以归还。")
    g.head(698, "03", "切换到管理员复核")
    g.body(723, "退出并以 librarian 登录。查看图书管理中的书目和馆藏副本，再到借阅记录查询",
           "按读者、书目或状态筛选。管理员只读查看借阅记录，不能代替读者借还或撤销。")
    g.start("调整配置与恢复运行", "改动配置前先关闭客户端并停止本包服务。修改后保存为 UTF-8，重新双击启动入口。")
    g.head(179, "01", "确认 config/server.json")
    g.grid(196, (162, 127, 222), [
        ("配置项", "默认值", "用途"),
        ("database.server", r'".\\SQLEXPRESS"', "本机实例，JSON 内保留两个反斜杠"),
        ("database.name", '"LibrarySystem"', "与实际恢复的新库名一致"),
        ("http.port", "18080", "选本机未占用的端口，例如 18180"),
        ("database.timeoutSeconds", "4", "连接超时秒数，允许 1 至 30")], 31, (0,1))
    g.body(381, "保留其余字段及原有 JSON 结构。客户端通过 127.0.0.1 访问服务端，只有服务端",
           "连接数据库。启动器会检查库版本标记、关键列、业务权限和库存视图。")
    g.head(450, "02", "按启动器退出码检查")
    g.grid(467, (131, 380), [
        ("提示或退出码", "处理办法"),
        ("2、3   参数或配置", "确认文件齐全，检查 JSON 引号、字段拼写、整数和端口范围。"),
        ("4、6   驱动或数据库", "核对 64 位驱动、服务、库名、结构和权限。恢复后再启动。"),
        ("5         端口占用", "改用其他空闲端口。不要终止不属于本包的服务进程。"),
        ("7         缺少运行库", "请重新完整解压，确认保留 client、server 及平台插件目录。"),
        ("8         配置已改", "在原目录关客户端并停止服务，然后重新启动。"),
        ("9、10   无法停服", "确认服务属于本目录，并已关闭该目录启动的客户端。"),
        ("11、12 启动失败或忙", "稍候再试，检查程序目录读取和执行权限。")], 28)
    g.note(707, "需要技术协助时", "记录退出码、执行步骤和失败时间。不要提供密码、令牌、私人路径或原始配置。")
    g.finish()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    output = parser.parse_args().folder
    output.mkdir(parents=True, exist_ok=True)
    restore(output)
    usage(output)
