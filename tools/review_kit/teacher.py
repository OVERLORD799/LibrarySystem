"""Two A4 pages for a first-time examiner. No credentials or external links."""
from pathlib import Path

from release.manuals import Guide, GREEN, INK, LEFT, MUTED, NAVY, PAPER, RIGHT


def _row(g, y, label, *lines):
    g.text(LEFT, y, label, 11.2, "bold", GREEN, 131)
    for i, line in enumerate(lines):
        g.text(136, y + 18 * i, line, 11)


def _walkthrough(g):
    g.start("图书管理系统   快速评阅指南",
            "数据库应用技术课程设计     /     C++17、Qt Widgets 与 SQL Server 2022 Express")
    g.text(LEFT, 162, "系统采用前后端分离架构。管理员维护图书类别、图书、读者类别和读者，读者办理借阅。", 11)
    g.head(195, "01", "核对本机环境")
    g.box(LEFT, 208, RIGHT-LEFT, 75, PAPER, 4)
    for y, (attr, value, other, setting) in enumerate((
        ("运行平台", "Windows 10 / 11 x64", "数据库", "SQL Server 2022 Express"),
        ("驱动", "ODBC Driver 18 x64", "默认实例", r".\SQLEXPRESS"),
        ("默认库名", "LibrarySystem", "服务地址", "127.0.0.1:18080"),
    )):
        baseline = 225 + y * 25
        g.text(54, baseline, attr, 10.7, "bold", GREEN)
        g.text(122, baseline, value, 10.7, "ui", INK, 293)
        g.text(301, baseline, other, 10.7, "bold", GREEN)
        g.text(369, baseline, setting, 10.7)
        if y < 2:
            g.line(baseline+8, 53, RIGHT-11)
    g.text(LEFT, 304, "运行无需安装 Visual Studio、VS Code、CMake 或 Qt SDK。环境检查见《数据库恢复说明》第 2 页。",
           10.4, "ui", MUTED)

    g.head(337, "02", "完整解压后，按三步启动")
    _row(g, 361, "1   恢复新库",
         "在 02_数据库备份 中按《数据库恢复说明》第 1 页运行 restore_course.ps1。",
         "手动还原 LibrarySystem.bak 见第 3–5 页。已有同名库时请另选新库，勿覆盖。")
    _row(g, 406, "2   启动程序",
         "若实例或库名有变，先按《数据库恢复说明》第 6 页修改 config/server.json。",
         "双击 03_程序/可运行程序/启动程序.bat，等候登录窗口。")
    _row(g, 451, "3   登录系统", "打开根目录的 00_演示账户及密码.txt，按下列顺序选用账户。")
    g.box(LEFT, 463, RIGHT-LEFT, 45, PAPER, 4)
    for x, name, role in ((56, "librarian", "管理员 · 查看资料"),
                          (226, "20260001", "普通读者 · 借还图书"),
                          (396, "20260002", "满额读者 · 验证上限")):
        g.text(x, 481, name, 12, "code", NAVY)
        g.text(x, 499, role, 10.6, "ui", GREEN)

    g.head(539, "03", "用《呐喊》核对借还、撤销与额度")
    _row(g, 565, "管理员", "先看「图书管理」「读者管理」「借阅记录查询（只读）」。",
         "切换前点左下角「退出登录」。增删改查见《程序使用说明》第 4–6 页。")
    _row(g, 608, "普通读者", "在「图书查询与借阅」输入“呐喊”，点「查询」，选中后点「借阅此书」并确认。",
         "在「当前借阅」选中该笔，点「归还图书」并确认。每步回查「可借 / 馆藏」，",
         "初始数据应从 3 / 3 变为 2 / 3，再恢复至 3 / 3。再借一次，10 分钟内在",
         "「当前借阅」点「撤销误借」并确认。「历史借阅」可查这两次操作的记录。")
    _row(g, 687, "满额读者", "再借《呐喊》应提示已达到可借上限，点「关闭并刷新」，可借数不变。")
    g.note(709, "结束演示", "退出登录并关闭客户端，再在同一 Windows 会话双击 03_程序/可运行程序/停止服务.bat。")


# Each row names an observable check, not an assessment of the submitted work.
RUBRIC = (
    ("设计文档", 20, (
        ("格式规范", 8, "报告第 4、19、24 页", "对照课件第 10–12 页核对字体、图题和三线表。"),
        ("内容完备、清晰", 6, "报告第 2 页目录", "查分组、功能、需求及概念、逻辑、物理设计。"),
        ("设计合理", 6, "报告第 19–26 页", "从实体联系查到关系模式、字段长度和主外键。"),
    )),
    ("数据库备份", 5, (
        ("完整备份与恢复", 2, "恢复说明第 1、3–5 页", "将完整备份恢复到新库，检查在线状态和数据。"),
        ("与设计文档一致", 2, "报告第 24–28 页", "在恢复库比对 7 张表、38 个字段及约束。"),
        ("数据量与关联", 1, "恢复说明第 5 页", "核对每表至少 3 行，副本状态与在借记录一致。"),
    )),
    ("程序运行与代码", 11, (
        ("正常运行", 5, "本指南第 1 页", "启动后借还《呐喊》，刷新核对库存变化。"),
        ("三层架构", 1, "报告第 5 页、下方代码", "沿借阅请求查接口、业务与数据访问三层。"),
        ("连接配置", 1, "使用说明第 3 页", "对照 server.json 和 loadConfig 读取的库名。"),
        ("标识符命名", 4, "loans/contracts.hpp", "核对 isActive、maxBorrowCount 的类型和用途。"),
    )),
    ("程序功能", 14, (
        ("两类用户登录", 2, "使用说明第 1 页", "依次登录管理员、读者，核对角色及可用菜单。"),
        ("管理员主界面", 1, "报告第 6 页图 4", "进入四个管理页面及只读借阅记录查询。"),
        ("读者主界面", 1, "报告第 10 页图 11", "图书查询与借阅、当前借阅、历史借阅、归还与撤销。"),
        ("图书类别管理", 2, "使用说明第 4 页", "新增、查找、改名，解除引用后删除临时类别。"),
        ("图书管理", 2, "使用说明第 4 页", "下拉选类别，查书并核对类别名，改作者再删。"),
        ("读者类别管理", 2, "使用说明第 5 页", "新增并查询，修改借期后复查，最后删除。"),
        ("读者管理", 2, "使用说明第 5 页", "下拉选类别，开户、查询、改名，核对后删除。"),
        ("图书借阅管理", 2, "使用说明第 2、6 页", "读者端四个入口可借还、撤销、查询，管理员只读。"),
    )),
)


def _index(g):
    g.start("课程评分项目索引    ·    50 分",
            "报告见 01_设计文档，恢复说明见 02_数据库备份，程序使用说明见 03_程序。页码按 PDF 顺序。")
    if (sum(len(rows) for _, _, rows in RUBRIC) != 18
            or sum(total for _, total, _ in RUBRIC) != 50
            or any(sum(row[1] for row in rows) != total for _, total, rows in RUBRIC)):
        raise ValueError("Incomplete course rubric")

    y = 156
    g.box(LEFT, y, RIGHT - LEFT, 26, NAVY, 3)
    cols = (LEFT+7, 135, 171, 302, RIGHT+2)
    for x, title in zip(cols, ("检查项目", "分值", "入口或材料位置", "检查方法与预期结果")):
        g.text(x, y+17, title, 10.5, "bold", "#ffffff")
    y += 26
    for section, total, rows in RUBRIC:
        g.box(LEFT, y, RIGHT-LEFT, 23, PAPER)
        g.text(cols[0], y+15.8, f"{section}    /    {total} 分", 10.5, "bold", GREEN)
        y += 23
        for label, points, source, observation in rows:
            for i, cell in enumerate((label, str(points), source, observation)):
                g.text(cols[i] + (7 if i == 1 else 0), y+16.4, cell, 10.1,
                       "bold" if i == 1 else "ui", NAVY if i < 2 else INK, cols[i+1]-5)
            y += 23
            g.line(y)
    g.text(LEFT, 713, "代码入口    03_程序/项目源代码/src/server/", 11.4, "bold", GREEN)
    g.text(LEFT, 734, "在 loans 目录依次打开 loan_handler.cpp、loan_service.cpp、sql_loan_store.cpp，", 10.8)
    g.text(LEFT, 752, "查找 registerRoutes、borrowBook、claimOneCopy。读取配置的函数在 infra/config.cpp。", 10.8)
    g.text(LEFT, 770, "项目源代码/database/scripts 中，06_course.sql 为 01_schema.sql 增补 Accounts.AccountVersion。", 10.8, "ui", MUTED)


def render() -> bytes:
    g = Guide(Path(), "快速评阅指南", "00", 2)
    _walkthrough(g)
    _index(g)
    return g.c.getpdfdata()
