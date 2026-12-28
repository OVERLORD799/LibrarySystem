"""Course user manual. Build only in memory from the current uncompressed copy."""
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics

from course_access import LOGINS, require
from release.manuals import Guide, H, LEFT, RIGHT, INK, NAVY, MUTED, GREEN, PAPER, GOLD


def _login(g, values):
    g.start("演示账户与登录密码", "先用管理员查看馆藏和读者，再换普通读者借还图书，最后用额度已满的读者验证限制。")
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

    g.head(376, "01", "首次使用先恢复数据库")
    g.body(401, "使用 Windows 10 / 11 x64、SQL Server 2022 Express 和 64 位 ODBC Driver 18。",
           r"在 02_数据库备份 中按《数据库恢复说明》第 1 页恢复到本机 .\SQLEXPRESS。",
           "手动恢复见该说明第 3–5 页。已有同名库时请使用新库，保留原库。无需编译程序。")
    g.head(477, "02", "双击 03_程序/可运行程序/启动程序.bat")
    g.body(502, "启动前核对同目录下的 config/server.json。默认库名 LibrarySystem，端口 18080。",
           "若实例或库名不同，先按第 3 页修改 database.server 或 database.name，再启动程序。")
    g.photo("login", LEFT, 544, 223, 136)
    g.box(282, 544, RIGHT-282, 136, PAPER, 5)
    g.text(296, 570, "登录与切换身份", 11.8, "bold", GREEN)
    for i, line in enumerate(("按上表输入账号和密码，点击「登录」。",
                              "密码也可从 00_演示账户及密码.txt 复制。",
                              "换人前在工作台左下角点「退出登录」。",
                              "会话有效期两小时，到期请重新登录。")):
        g.text(296, 594+i*21, line, 10.5, "ui", INK, RIGHT-8)
    g.head(715, "03", "结束演示")
    g.body(740, "先退出登录，关闭客户端。仅关闭窗口会保留本机服务，请在同一 Windows 会话",
           "双击 03_程序/可运行程序/停止服务.bat，以停止本目录启动的服务。")


def _loans(g):
    g.start("借还《呐喊》，核对库存变化",
            "以下数字以刚恢复的演示数据为准。每次切换账户前，先点左下角「退出登录」。")
    g.head(174, "01", "管理员 librarian    /    先看资料与记录")
    g.body(199, "依次查看「图书管理」「读者管理」「借阅记录查询（只读）」。查看后退出登录。",
           "管理员可按读者编号筛选借阅记录，不能替读者借书、归还或撤销。")
    g.head(260, "02", "普通读者 20260001    /    一次归还，一次撤销")
    # Enlarge the relevant top rows of the actual catalog screenshot for print.
    g.c.saveState()
    crop = g.c.beginPath()
    crop.rect(LEFT, H-471, RIGHT-LEFT, 191)
    g.c.clipPath(crop, stroke=0)
    g.photo("catalog", LEFT, 280, RIGHT-LEFT, 305)
    g.c.restoreState()
    g.text(LEFT, 498, "「图书查询与借阅」页面局部。首行《呐喊》共有 3 册，初始可借 3 册。", 10.6, "ui", MUTED)
    g.body(533, "在「图书查询与借阅」输入“呐喊”，点「查询」。选中《呐喊》，点「借阅此书」",
           "和「确认借阅」。「可借 / 馆藏」变为 2 / 3。在「当前借阅」核对副本号、应还时间，",
           "选中该笔，点「归还图书」和「确认归还」。回到图书查询页再查，可借数恢复为 3。")
    g.body(602, "再借一次，借出后 10 分钟内在「当前借阅」选中该笔，点「撤销误借」和「确认撤销」。",
           "可借数恢复为 3。「历史借阅」保留已归还、已撤销两条新记录。超时可正常归还。")
    g.head(667, "03", "满额读者 20260002    /    验证借阅上限")
    g.body(692, "「当前借阅」已有 3 笔，达到访学人员的上限。保留这 3 笔，尝试再借《呐喊》。",
           "确认后应提示“已达到可借上限，请先归还图书。”点「关闭并刷新」，可借数不变。")
    g.body(744, "如需复核，换回管理员，在「借阅记录查询（只读）」输入 20260001，从下拉框选中",
           "匹配的读者，点「查询」，核对《呐喊》的归还及撤销记录。")


def _configuration(g):
    g.start("调整配置与恢复运行", "修改前请关闭客户端并停止本目录服务。配置保存为 UTF-8 后，再双击「启动程序.bat」。")
    g.head(175, "01", "核对 03_程序/可运行程序/config/server.json")
    g.grid(192, (162, 127, 222), [
        ("配置项", "默认值", "用途"),
        ("database.server", r'".\\SQLEXPRESS"', "本机实例，JSON 内保留两个反斜杠"),
        ("database.name", '"LibrarySystem"', "与实际恢复的新库名一致"),
        ("http.port", "18080", "选本机未占用的端口，例如 18180"),
        ("database.timeoutSeconds", "4", "连接超时秒数，允许 1 至 30")], 30, (0, 1))
    g.body(371, "例如恢复到 LibrarySystem_R5_QA_Demo01，就把 database 对象内的 name 值换成",
           "该库名。保留双引号和其他配置项。客户端经 127.0.0.1 访问服务端，只有服务端连接",
           "数据库。具体示例与兼容性限制见《数据库恢复说明》第 6–7 页。")
    g.head(449, "02", "按启动器提示或退出码排查")
    g.grid(465, (58, 95, 358), [
        ("退出码", "提示", "处理办法"),
        ("2、3", "参数或配置", "从启动脚本运行，核对 JSON 文件、引号、字段名和端口整数。"),
        ("4、6", "驱动或数据库", "查 64 位驱动、服务、库名、结构及权限。见恢复说明第 8 页。"),
        ("5", "端口占用", "在 http.port 改用空闲端口。保留其他程序的进程。"),
        ("7", "缺少运行库", "完整解压到新目录，保留 client、server 以及平台插件目录。"),
        ("8", "配置已改", "关闭原目录客户端，双击该目录的「停止服务.bat」再启动。"),
        ("9、10", "无法停服", "在原 Windows 会话关闭客户端，使用原目录的停止脚本。"),
        ("11、12", "启动失败或忙", "等上一次启动完成。仍未打开时查目录的读取和执行权限。")], 27)
    g.note(697, "窗口已打开但无法登录",
           "重查库名是否指向本次恢复的数据库，按首页同一行复制账号与密码。检查大小写和多余空格。",
           "若提交操作后断线，重连后先查询历史或刷新列表，确认结果后再决定是否重试。")


def _books(g):
    g.start("管理功能快速验证    /    图书",
            "以 librarian 登录。只操作本次新建的临时数据。若已有同名数据，请换一个名称并沿用到最后。")
    g.head(178, "01", "图书类别管理    /    新增、查询并改名")
    g.body(204, "点击「新增类别」，输入“评阅测试类别”，点「保存」。搜索框已填入类别名，点「查询」。",
           "选中新建行，点「编辑」，将名称改为“评阅测试类别A”并保存。按新名称重新查询，",
           "列表应显示更新后的类别。先保留该类别，下一步用它检查图书类别下拉框。")
    g.head(285, "02", "图书管理    /    点击「新增图书」")
    g.grid(304, (123, 185, 203), [
        ("字段", "本次填写", "检查方法"),
        ("书名", "评阅测试图书", "稍后按此书名查询"),
        ("作者", "林舟", "必填，稍后改名"),
        ("图书类别", "评阅测试类别A", "展开下拉框，选中刚改名的类别"),
        ("出版社、ISBN", "均留空", "两项可选，无需编造书号"),
        ("首批入库", "0 册", "只建书目，存放位置留空")], 29)
    g.body(500, "点「保存」，确认「只看可借」未勾选（保存时自动取消）。点击已填入书名的搜索框，",
           "按 Ctrl+A 全选，改为“测试图书”再点「查询」。核对类别名和作者，可借和总量均为 0。",
           "选中书目点「编辑」，展开类别下拉框，核对已选“评阅测试类别A”。保持类别不变，",
           "将作者改为“林舟甲”并保存。按书名重新查询，确认新作者和原类别名同时显示。")
    g.head(592, "03", "检查删除保护，再按先书目、后类别的顺序清理")
    g.body(617, "回「图书类别管理」查找并选中“评阅测试类别A”，点「删除」和「确认删除」。",
           "应提示已有记录引用，类别保留。点「取消」返回。在「图书管理」按书名查找临时书目，",
           "核实后点「删除」和「确认删除」。再删临时类别。分别查询，书目和类别均应消失。")
    g.note(684, "为什么首批入库填 0 册？",
           "这样可以直接验证删除书目。若误为临时书目入库，选中该书打开「馆藏副本」，仅删除自己",
           "新增且从未借出的副本，再删书目。已有借阅历史时请保留相关数据，详见第 6 页。")


def _readers(g):
    g.start("管理功能快速验证    /    读者",
            "继续以 librarian 操作。临时读者只验证登录，不办理借阅，以便最后删除资料和账户。")
    g.head(178, "01", "读者类别管理    /    检查借阅规则")
    g.body(204, "点击「新增类别」，名称填“评阅测试读者类别”，「借阅上限」填 2，「借阅期限」填",
           "14 天，点「保存」。按名称「查询」，选中新类别点「编辑」，将借阅期限改为 21 天。",
           "保存后离开再进入该页，重新查询，核对上限仍为 2、期限为 21 天。暂时保留该类别。")
    g.head(285, "02", "读者管理    /    新增资料并同步开户")
    g.body(311, "先查询编号 20269991，若已存在，请换用另一个未占用的临时编号。点「新增读者」。")
    g.grid(330, (123, 185, 203), [
        ("字段", "本次填写", "检查方法"),
        ("读者编号", "20269991", "登录时原样输入，保留前导零"),
        ("姓名", "林晓", "使用虚构姓名"),
        ("读者类别", "评阅测试读者类别", "打开下拉框，选中新建类别"),
        ("允许新增借阅", "勾选", "列表应显示「允许新借」"),
        ("初始密码", "自定临时密码", "建议 12 位字母与数字，勿用个人密码")], 27)
    g.body(516, "点击「保存并开户」。搜索框已填入编号，点「查询」，核对姓名、类别名和借阅资格。",
           "退出管理员，用临时编号和刚设的密码登录，应进入读者首页。退出后用 librarian 登录。")
    g.head(567, "03", "修改姓名，检查删除保护并清理临时数据")
    g.body(590, "按编号查出临时读者，选中后点「编辑」。展开下拉框，核对当前的读者类别名。",
           "只将姓名改为“林晓宁”，保存后再查。到「读者类别管理」选中“评阅测试读者类别”，",
           "点「删除」和「确认删除」。应提示仍有读者使用该类别，点「取消」返回。",
           "回「读者管理」查出临时读者，核实编号后确认删除，资料和账户应一同删除。",
           "再到「读者类别管理」删除该临时类别。分别查询，临时读者和类别均应消失。")
    g.note(694, "读者编号就是登录名",
           "本例只改姓名。若编辑的是编号，系统同步更改登录名，旧会话失效，改用新编号和原密码登录。",
           "删除临时读者后，该编号不能再登录。请保留首页三个演示账户及其关联资料。")


def _retention(g):
    g.start("借阅操作与删除保护",
            "课程要求核查增、删、改、查。下表说明本项目如何实现这四类操作，时限和权限由项目自行设计。")
    g.head(176, "01", "图书借阅管理    /    用第 2 页的两次借阅检查")
    g.grid(195, (86, 199, 226), [
        ("检查项", "读者操作入口", "预期结果"),
        ("增加", "图书查询与借阅 · 借阅此书", "分配副本，生成在借记录，可借数减 1"),
        ("删除", "当前借阅 · 撤销误借", "从在借列表移除，历史标为已撤销"),
        ("修改", "当前借阅 · 归还图书", "记录归还时间，状态变为已归还"),
        ("查询", "当前借阅、历史借阅 · 借阅明细", "核对副本号、借期、应还时间和状态")], 32)
    g.head(395, "02", "为什么采用逻辑撤销并保留历史？")
    g.body(421, "借出后 10 分钟内（含第 10 分钟整）可以撤销误借。这个期限让读者有时间纠错，",
           "也能区分误借与正常归还。撤销后保留借出和撤销时间，便于追溯库存变化。",
           "超过时限可正常归还。每笔借阅只释放一次副本，已结束的记录不能再归还或撤销。")
    g.body(500, "读者只能处理本人记录，避免误动他人借阅。管理员可在「借阅记录查询（只读）」按读者、",
           "书目和状态核查记录，不能代办借还或改写历史，便于查明每次操作的归属。")
    g.note(557, "关于删除操作的说明",
           "有图书引用的图书类别、有读者引用的读者类别，均不能直接删除。",
           "书目只要还有馆藏副本就不能删除，即使每一册目前都可借。",
           "有任何借阅历史的副本或读者都不能删除，已归还、已撤销的记录同样受保护。",
           "这些限制用于维护数据库参照完整性，让历史记录始终能找到对应的读者和副本。")
    g.text(LEFT, 710, "遇到删除提示时", 12.2, "bold", GREEN)
    g.body(735, "请核对选中的是本次新增的数据。按第 4–5 页的顺序，先删除临时书目或读者，",
           "再删除各自所属的临时类别。请保留原有演示数据及全部借阅历史。")


def render(original_pdf: bytes, values: tuple[str, str, str]) -> bytes:
    """Reject missing or mismatched credentials before composing the six pages."""
    previous = PdfReader(BytesIO(original_pdf))
    require(len(previous.pages) in (3, 6), "Unexpected current user guide")
    cover = previous.pages[0].extract_text()
    require(len(values) == 3 and len(set(values)) == 3 and
            "\n".join((*LOGINS, *values)) in cover and
            all(cover.count(value) == 1 for value in values),
            "Current guide does not match the approved demonstration card")
    g = Guide(Path(), "程序使用说明", "03", 6)
    _login(g, values)
    for page in (_loans, _configuration, _books, _readers, _retention):
        page(g)
    require(g.number == g.count, "Incomplete program manual")
    return g.c.getpdfdata()
