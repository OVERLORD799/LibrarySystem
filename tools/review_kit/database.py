"""Printable database handout for the extracted course package (ReportLab)."""
from reportlab.pdfbase.pdfmetrics import stringWidth

from release.manuals import GREEN, H, LEFT, MUTED, NAVY, RIGHT, ROOT, Guide

IMAGES = ROOT / "docs/06_testing/evidence/r52/ssms"
SHA256 = "7660E13B8B0702880E5BCF143A420DB10FA55BD9EC2368F055EA0DF170491591"
LEARN = "https://learn.microsoft.com/zh-cn/"
SQL = LEARN + "sql/"
BACKUP = SQL + "relational-databases/backup-restore/"
DOWNLOADS = (
    ("SQL Server 2022 Express", "本机数据库引擎，选 SQLEXPRESS 命名实例",
     "https://www.microsoft.com/zh-cn/download/details.aspx?id=108838"),
    ("ODBC Driver 18 x64", "运行程序必需，在 Windows 下载区选择 x64",
     SQL + "connect/odbc/download-odbc-driver-for-sql-server?view=sql-server-ver16"),
    ("SQL Server Management Studio", "手动还原、查看表结构和执行查询时使用",
     LEARN + "ssms/install/install"),
)


def link(g, y, title, url, *, x=LEFT, end=RIGHT, size=10.5, font="bold"):
    """Visible in print, clickable in a reader. Int denotes an internal page."""
    g.text(x, y, title, size, font, GREEN, end)
    end = x + stringWidth(title, font, size)
    g.line(y + 3, x, end, GREEN)
    area = x, H - y - 4, end, H - y + size
    if isinstance(url, int):
        g.c.linkRect("", str(url), area, thickness=0)
    else:
        g.c.linkURL(url, area, thickness=0)


def step(g, y, number, *lines):
    g.text(LEFT, y, f"{number:02}", 12.5, "code", GREEN)
    for n, text in enumerate(lines):
        g.text(69, y + 18 * n, text, 11.2)


def illustration(g, name, caption, fallback):
    """Only use a real, privacy-checked SSMS screenshot when supplied."""
    path = IMAGES / f"{name}.png"
    if path.is_file():
        g.c.drawImage(str(path), LEFT, H - 712, RIGHT - LEFT, 275,
                      preserveAspectRatio=True, anchor="c", mask="auto")
        g.text(LEFT, 730, "SSMS 实际窗口   /   " + caption, 10, "ui", MUTED)
    else:
        fallback(g)


def automatic(g):
    g.start("首次使用，先恢复数据库",
            r"本机 SQL Server 2022 Express 实例 .\SQLEXPRESS 适用。其他实例先看第 7 页。")
    g.note(160, "只恢复一次，保留原有数据库",
           "已成功恢复本作业的副本，可直接按第 6 页连接。已有同名库且来源不明时，请选新库名，",
           "不要清空、覆盖或借用原库。自动与手动两条路线任选其一。")
    g.head(272, "01", "打开备份目录")
    g.body(299, "完整解压至本机，打开 02_数据库备份。按住 Shift 右键空白处，在此打开 PowerShell",
           "或终端的 PowerShell 标签页。先查来源和第 5 页校验值，用 Get-ExecutionPolicy",
           "查策略。仅在获准运行脚本且有建库权限时继续。若为 Restricted 或受阻请转第 3 页。")
    g.head(383, "02", "确认库名未用，只执行下面一条命令")
    g.text(LEFT, 410, "默认库名 LibrarySystem 可用时", 11.2, "bold", GREEN)
    g.command(421, r".\restore_course.ps1")
    g.text(LEFT, 487, "已有同名库时，为演示副本选一个未用的新名字", 11.2, "bold", GREEN)
    g.command(498, r".\restore_course.ps1 -Database LibrarySystem_R5_QA_Demo01")
    g.text(LEFT, 560, "若 Demo01 也已使用，可换为 Demo02。记下完整新库名，第 6 页需同步修改配置。", 10.6)
    g.head(602, "03", "核对成功标志，再启动程序")
    g.body(630, "脚本校验备份后，将数据和日志写入新的物理文件。请等到 RESTORE DATABASE、",
           "DBCC CHECKDB、Course consistency、Metadata 四项均显示 PASS。若中途失败，",
           "先按第 8 页核查，不能假定新库尚未创建。无需另行建表、导入样例或激活账户。")
    g.text(LEFT, 702, "默认配置未变时，双击 03_程序/可运行程序/启动程序.bat。登录信息见根目录账户文件。", 10.6, "bold", NAVY)
    g.line(727)
    for x, page, title in ((42, 2, "环境"), (127, 3, "手动还原"), (234, 5, "核验"),
                           (319, 6, "配置"), (401, 7, "兼容性"), (495, 8, "排障")):
        link(g, 756, f"{page}  {title}", page, x=x, size=10.6)


def environment(g):
    g.start("确认本机环境和权限",
            "建议使用 Windows 10/11 x64。自动恢复可用 64 位 PowerShell 5.1 或 7。手动恢复使用 SSMS。")
    g.head(173, "01", "先看服务和驱动")
    g.text(LEFT, 198, "Win + R 运行 services.msc，确认 SQL Server (SQLEXPRESS) 正在运行。括号内为实例名，", 10.7)
    g.text(LEFT, 217, "MSSQLSERVER 表示默认实例，应走手动还原。仅安装 SSMS 无法托管数据库。", 10.7)
    g.text(LEFT, 236, "打开“ODBC 数据源 (64 位) → 驱动程序”，确认有 ODBC Driver 18 for SQL Server。", 10.7)
    g.text(LEFT, 261, "没有 SSMS 时，可在开始菜单打开“SQL Server 安装中心 → 工具 → 已安装的 SQL Server", 10.7, "bold", GREEN)
    g.text(LEFT, 280, "功能发现报告”查看版本和实例。若权限不明，用下方查询核实，勿执行恢复脚本试权限。", 10.7, "bold", GREEN)
    g.head(314, "02", "在 SSMS 使用 Windows 身份验证，连接后新建查询")
    g.text(LEFT, 338, "也可用已安装的 sqlcmd。在终端输入 sqlcmd -S . -E -d master -W（默认实例），命名实例", 10.7)
    g.text(LEFT, 356, r"将点号改成 .\SQLEXPRESS 等实际名称。粘贴下方查询，另起一行输入 GO 并回车，EXIT 退出。", 10.7)
    g.command(368,
              "USE master;",
              "SELECT SERVERPROPERTY('ServerName') AS InstanceName,",
              "       SERVERPROPERTY('ProductVersion') AS VersionNo,",
              "       SERVERPROPERTY('Edition') AS Edition,",
              "       SERVERPROPERTY('EngineEdition') AS Engine,",
              "       HAS_PERMS_BY_NAME(NULL,NULL,'VIEW ANY DATABASE') AS CanList,",
              "       HAS_PERMS_BY_NAME(DB_NAME(),'DATABASE','CREATE DATABASE') AS CanCreate;")
    g.text(LEFT, 538, "InstanceName 为服务器及实例名。自动脚本要求本机 SQLEXPRESS，版本号以 16. 开头，", 10.7)
    g.text(LEFT, 557, "Edition 为 Express，Engine 为 4。CanList 和 CanCreate 为 1，表示可查看全部库名、建库。", 10.7)
    g.text(LEFT, 576, "若为 0 或 NULL，请由获授权的 Windows 用户建库还原并执行 DBCC CHECKDB 检查。", 10.7)
    g.head(619, "03", "微软官方下载入口")
    g.text(293, 619, "点击下划线标题打开对应网页", 10.3, "ui", MUTED)
    for n, (label, description, url) in enumerate(DOWNLOADS):
        y = 652 + 44 * n
        link(g, y, label, url, size=10.6)
        g.text(250, y, description, 10.6)
        g.text(LEFT, y + 17, url, 8.5, "code", MUTED)


def source_fields(g):
    g.grid(453, (150, 361), [
        ("“常规”页字段", "填写示例或预期值"),
        ("源", "设备 → 文件 → 添加，选择 LibrarySystem.bak"),
        ("源数据库", "LibrarySystem"),
        ("目标数据库", "LibrarySystem_R5_QA_Demo01（本例假定尚未使用）"),
        ("还原到", "保留最近一次备份，无须指定时间点"),
        ("要还原的备份集", "只勾选位置 1 的数据库完整备份")], 31)
    g.note(658, "找不到备份文件时",
           "SQL Server 服务身份需要读权限。可将核验过的备份副本放到目标实例能读取的本机",
           "专用目录，再从“设备”添加。请勿放开整个下载目录的访问权限。")


def source(g):
    g.start("用 SSMS 手动还原  /  选择来源",
            "适用于可接收此备份的本机实例。先核对第 5 页的文件校验值，确认目标未用后才可以执行。")
    step(g, 175, 1, "打开 SQL Server Management Studio（SSMS）。可跳过微软账户登录，选“数据库引擎”。")
    step(g, 207, 2, r"选择 Windows 身份验证。服务器名称填 .\SQLEXPRESS、本机默认实例的点号 .",
         r"或实际的命名实例（如 .\SCHOOL），再选“连接”。SSMS 中只写一个反斜杠。")
    step(g, 257, 3, "在“对象资源管理器”展开目标实例下的“数据库”。右键刷新，核对已有库名。")
    step(g, 289, 4, "右键“数据库”节点，选择“还原数据库…”。不要在已有业务库上执行还原。")
    step(g, 321, 5, "在“常规”页的“源”中选“设备”，点击右侧“…”打开“选择备份设备”。")
    step(g, 353, 6, "媒体类型选“文件”，点“添加”，选 02_数据库备份/LibrarySystem.bak 并确定。")
    step(g, 385, 7, "选中 LibrarySystem 的完整备份集。只有一份完整备份，无需差异或日志备份。")
    step(g, 417, 8, "在“目标”填写未用新库名，如 LibrarySystem_R5_QA_Demo01。先别点确定。")
    illustration(g, "general", "在“常规”页分别核对来源和目标。目标必须是未使用的新库名。", source_fields)
    link(g, 764, "微软操作说明   /   使用 SSMS 还原数据库备份",
         BACKUP + "restore-a-database-backup-using-ssms?view=sql-server-ver17")


def target_fields(g):
    g.grid(454, (151, 360), [
        ("逻辑文件名", "“还原为”列的新文件名示例，前面应有完整目录"),
        ("LibrarySystem", "LibrarySystem_R5_QA_Demo01.mdf"),
        ("LibrarySystem_log", "LibrarySystem_R5_QA_Demo01_log.ldf")], 34, (0, 1))
    g.text(LEFT, 596, "确认新文件的保存位置", 14, "bold", NAVY)
    g.body(623, "在对象资源管理器右键服务器，选“属性 → 数据库设置”，查看实例的数据和日志",
           "默认目录。分别把目录与上表文件名拼成完整路径，不要照抄备份中的原机器目录。")
    g.note(671, "发现原库或旧文件时先取消",
           "如果 SSMS 建议覆盖已有库、断开他人连接或备份旧库尾日志，请退出并重新选新库名。")


def target(g):
    g.start("用 SSMS 手动还原  /  检查目标",
            "目标库名、数据文件和日志文件都必须未被使用。更改目标库名后，还需逐一确认物理路径。")
    step(g, 175, 9, "转到“文件”页，核对 .mdf 和 .ldf 的“还原为”路径。目录须存在且服务可写。")
    step(g, 205, 10, "必要时选“将所有文件重新定位到文件夹”，分别指定数据和日志目录。检查两行文件名，",
         "若已存在，则改用不重名的新文件。不要更改原逻辑文件名。")
    step(g, 253, 11, "在“选项”页保持“覆盖现有数据库 (WITH REPLACE)”未勾选。恢复状态选",
         "RESTORE WITH RECOVERY，使新库还原后可直接使用。")
    step(g, 301, 12, "回看常规和文件页。确认没有覆盖风险后点“确定”，等待还原成功提示。")
    step(g, 331, 13, "在对象资源管理器刷新“数据库”。右键新库 → 属性 → 常规，检查状态为联机。")
    step(g, 361, 14, "按第 5 页在新库执行只读检查。核对七张表、借阅状态与可借数量。")
    step(g, 391, 15, "按第 6 页修改 server.json 中的实例名和数据库名。保存前确认拼写与实际一致。")
    step(g, 421, 16, "双击 03_程序/可运行程序/启动程序.bat，用根目录账户文件中的管理员账户登录。")
    illustration(g, "files", "“文件”页中的“还原为”是实际写入路径。请使用本机未占用的路径。", target_fields)
    link(g, 764, "微软操作说明   /   将数据库还原到新位置",
         BACKUP + "restore-a-database-to-a-new-location-sql-server?view=sql-server-ver17")


def verify(g):
    g.start("核验备份与初始数据",
            "先查文件，再查刚恢复的新库。录入数据或借还后，行数和库存会变化，无需为此重做还原。")
    g.head(175, "01", "还原前，在 02_数据库备份 目录打开 PowerShell")
    g.body(204, "LibrarySystem.bak 共 5,230,592 字节，来自 SQL Server 2022，兼容级别 160。",
           "运行第一行，将输出与第二行逐字符比对。不一致时立即停止，从可信原件重新解压。")
    g.command(244, r"(Get-FileHash .\LibrarySystem.bak -Algorithm SHA256).Hash", SHA256)
    g.text(LEFT, 324, "自动脚本还会核对完整备份标记、COPY_ONLY、CHECKSUM、逻辑文件并执行 VERIFYONLY。", 10.5)
    g.head(364, "02", "还原后，在 SSMS 选择新库")
    g.body(392, "右键新库 → 新建查询。执行下列语句，确认库名正确、状态为 ONLINE，库存为 56 和 50。")
    g.command(407, "SELECT DB_NAME() AS DbName, DATABASEPROPERTYEX(DB_NAME(),'Status') AS DbState;",
              "SELECT SUM(TotalCopies) AS Copies, SUM(AvailableCopies) AS Available",
              "FROM dbo.BookInventory;")
    g.text(LEFT, 502, "仅在刚恢复且尚未演示时打开 02_数据库备份/verify.sql，选中新库按 F5，核对返回的一行汇总。", 10.6, "bold", GREEN)
    g.text(LEFT, 520, "仅提示聚合时消除 NULL 值且汇总相符时可继续。遇到错误或无汇总时请先查库名与数据。", 10.5)
    g.grid(534, (148, 56, 307), [
        ("基表", "行数", "刚恢复时的核对内容"),
        ("BookCategories", "8", "图书类别"),
        ("Books", "24", "每条书目对应一个类别"),
        ("BookCopies", "56", "50 册可借，6 册在借"),
        ("ReaderCategories", "3", "本科生、研究生、访学人员"),
        ("Readers", "10", "虚构读者，编号按字符串保存"),
        ("Accounts", "11", "1 个管理员，10 个与读者绑定的账户"),
        ("Loans", "13", "在借 6 笔，归还 5 笔，撤销 2 笔")], 26, (0, 1))
    g.text(LEFT, 763, "共 38 列、7 个主键、6 个外键、15 个检查约束、20 个索引、1 个视图、1 个触发器。", 10.5, "ui", MUTED)


def configure(g):
    g.start("让程序连接刚恢复的新库",
            "退出登录并关闭客户端，双击同目录的“停止服务.bat”。修改配置后，再用“启动程序.bat”启动。")
    g.head(175, "01", "打开 03_程序/可运行程序/config/server.json")
    g.body(201, "用记事本编辑并以 UTF-8 保存。下面是完整默认配置。实例、库名和端口都未变时无需编辑。")
    g.command(218, "{",
              '  "http": { "port": 18080 },',
              '  "database": {',
              '    "driver": "ODBC Driver 18 for SQL Server",',
              r'    "server": ".\\SQLEXPRESS",',
              '    "name": "LibrarySystem",',
              '    "trustedConnection": true,',
              '    "encrypt": true,',
              '    "trustServerCertificate": true,',
              '    "timeoutSeconds": 4',
              '  }',
              "}")
    g.head(494, "02", "按实际环境替换对应字段的值")
    g.grid(510, (165, 137, 209), [
        ("场景", "所在字段", "JSON 中的值，含必要引号"),
        (r"本机 .\SQLEXPRESS", "database.server", r'".\\SQLEXPRESS"'),
        ("本机默认实例", "database.server", '"."'),
        (r"本机命名实例 .\SCHOOL", "database.server", r'".\\SCHOOL"'),
        ("使用新库名", "database.name", '"LibrarySystem_R5_QA_Demo01"'),
        ("HTTP 端口占用", "http.port", "18180")], 26.5, (1, 2))
    g.text(LEFT, 693, "JSON 的两个反斜杠表示实例名中的一个。端口填 1 至 65535 的空闲整数，用同一启动入口，", 10.7)
    g.text(LEFT, 712, "客户端会同步连接 127.0.0.1 的新端口，无需修改 SQL Server 端口。保留其余字段和布尔值。", 10.7)
    g.text(LEFT, 746, "双击 03_程序/可运行程序/启动程序.bat。用根目录 00_演示账户及密码.txt 中的 librarian", 10.7, "bold", NAVY)
    g.text(LEFT, 765, "登录，打开“图书管理”确认可查询。演示账户只用于该系统，连接数据库使用 Windows 身份。", 10.7, "bold", NAVY)


def compatibility(g):
    g.start("不同 SQL Server 环境如何选择",
            "本机已验证 SQL Server 2022 Express 16.0.1000.6。其他环境按引擎规则和程序限制判断，尚未实测。")
    g.grid(163, (161, 97, 74, 99, 80), [
        ("本机 SQL Server", "还原此备份", "自动脚本", "服务端连接", "业务实测"),
        ("2022 Express / SQLEXPRESS", "已还原", "支持", "已连接", "已运行"),
        ("2022 Developer", "可手动还原", "不支持", "可配置", "未实测"),
        ("2022 Standard", "可手动还原", "不支持", "可配置", "未实测"),
        ("2022 Express / 其他实例", "可手动还原", "不支持", "可配置", "未实测"),
        ("2025 Express", "可向上还原", "不支持", "可配置", "未实测"),
        ("2019 及更早版本", "不能还原", "不支持", "无可用副本", "不适用")], 31)
    g.text(LEFT, 404, "2022 的用户库可还原到支持其数据特性的同版实例，也可向上还原到 2025，保留兼容级别 160。", 10.5)
    g.text(LEFT, 423, "恢复副本未检出版本特有的持久化功能。备份不能向下还原，改兼容级别也无法绕过引擎版本。", 10.5)
    g.head(462, "01", "自动脚本的限制")
    g.body(489, r"脚本固定连接 .\SQLEXPRESS，要求主版本 16、EngineEdition 为 4。脚本将",
           r"临时副本目录的读取权限授予 NT SERVICE\MSSQL$SQLEXPRESS，不检查服务",
           "的实际登录名。服务身份不同或无读取权限时，请用第 3 页的 SSMS 路线。")
    g.text(LEFT, 574, "脚本按大小写检查库名。默认 LibrarySystem。另可用 LibrarySystem_ 加 RestoreValidation_R5、", 10.5)
    g.text(LEFT, 593, "R5_Package、R5_Screenshots 或 R5_QA，后四种可再接下划线及 1 至 24 位英文字母或数字。", 10.5)
    g.head(632, "02", "程序启动时另查架构和权限")
    g.text(LEFT, 659, "程序未限定版本、版本类型、实例或库名清单。“可配置”仅指允许尝试连接。实际库名要与配置", 10.7)
    g.text(LEFT, 678, "相符，须保留架构标记和指定字段。运行者需对 7 张表有 SELECT、INSERT、UPDATE 权限，", 10.7)
    g.text(LEFT, 697, "对 Loans 以外 6 表有 DELETE 权限，并能查询 BookInventory。可用第 8 页方法核查。", 10.7)
    g.line(723)
    g.text(LEFT, 754, "微软依据", 10.5, "bold", NAVY)
    link(g, 754, "还原版本限制", SQL + "t-sql/statements/restore-statements-transact-sql?view=sql-server-ver17", x=113)
    link(g, 754, "2025 迁移规则", SQL + "database-engine/install-windows/supported-version-and-edition-upgrades-2025?view=sql-server-ver17", x=225)
    link(g, 754, "2022 版本功能", SQL + "sql-server/editions-and-components-of-sql-server-2022?view=sql-server-ver16", x=341)
    link(g, 754, "跨版本功能检查", SQL + "relational-databases/system-dynamic-management-objects/sys-dm-db-persisted-sku-features-transact-sql?view=sql-server-ver17", x=467)


def troubleshoot(g):
    g.start("按故障现象排查",
            "双击“启动程序.bat”失败时，按弹窗文字排查，无需找数字退出码。恢复中断后先查新库状态。")
    g.grid(164, (150, 361), [
        ("现象", "检查入口与处理办法"),
        ("SQL Server 未运行", "运行 services.msc，启动正确的 SQL Server 实例服务。"),
        ("找不到实例", "核对服务括号内名称，用 SSMS 连接实测，再按第 6 页填写。"),
        ("找不到 ODBC 驱动", "查 64 位 ODBC 数据源，按第 2 页安装 18 x64 后重开程序。"),
        ("版本不符或错误 3169", "查第 2 页版本号。旧引擎改用 2022 或兼容实例，新版走手动。"),
        ("同名库已存在", "保留原库，按第 1 页换新名字，再同步修改 database.name。"),
        ("访问备份被拒绝", "复制到服务可读的专用目录，按第 3 页重新选副本，不放开全盘。"),
        ("数据或日志路径无效", "对照第 4 页改为现有可写目录，给两文件各取未用的新名字。"),
        ("Windows 身份权限不足", "按第 2 页核对建库权限。运行者按下方检查所需对象权限。"),
        ("已恢复，数据库仍未就绪", "用启动程序的 Windows 身份连库。核查第 5 页状态及第 6 页配置。"),
        ("服务端口被占用", "保留原进程。将 http.port 改为空闲整数，按第 6 页重新启动。"),
        ("看不到客户端", "用启动程序.bat 并检查任务栏。提示缺文件时完整解压到新目录。"),
        ("登录失败", "核对根目录账户文件，复制时去掉首尾空白，确认连接的是新库。"),
        ("无法读取配置文件", "按第 6 页补齐字段、双引号、双反斜杠，去掉注释和末尾逗号。"),
        ("脚本执行策略受限", "保留现有策略，直接使用第 3 至 4 页的 SSMS 手动还原。"),
        ("SSMS 不信任证书", "核对实例名是否与证书匹配，使用可信证书。可查下方微软说明。")], 27)
    g.text(LEFT, 632, "从 SSMS 检查运行程序所用 Windows 身份的权限", 14, "bold", NAVY)
    g.text(LEFT, 658, "在目标库执行只读查询。将 Books 换成第 5 页的其他表名或 BookInventory，逐项对照第 7 页。", 10.5)
    g.command(670, "SELECT permission_name FROM sys.fn_my_permissions('dbo.Books','OBJECT')",
              "WHERE subentity_name='' AND permission_name IN ('SELECT','INSERT','UPDATE','DELETE');")
    g.text(LEFT, 752, "如缺少权限，请由数据库授权人员仅补足所需权限。", 10.6, "ui", MUTED)
    link(g, 752, "微软说明   /   证书信任错误",
         LEARN + "troubleshoot/sql/connect/error-message-when-you-connect", x=418)


def render() -> bytes:
    pages = (automatic, environment, source, target, verify, configure, compatibility, troubleshoot)
    g = Guide(ROOT, "数据库恢复说明", "02", len(pages))
    for page in pages:
        page(g)
    return g.c.getpdfdata()
