"""Fields in SQL column order. Tuple entries follow the headings below."""
from collections import OrderedDict

HEAD = ("字段名", "数据类型", "可空", "默认值或生成", "含义与限制")
SCHEMA = OrderedDict({
    "BookCategories": [
        ("BookCategoryID", "int", "否", "自增", "图书类别主键"),
        ("CategoryName", "nvarchar(60)", "否", "无", "类别名称，唯一"),
    ],
    "Books": [
        ("BookID", "int", "否", "自增", "书目主键"),
        ("BookCategoryID", "int", "否", "无", "图书类别外键"),
        ("Title", "nvarchar(200)", "否", "无", "书名，必填"),
        ("Author", "nvarchar(120)", "否", "无", "作者署名文本"),
        ("Publisher", "nvarchar(120)", "是", "无", "出版社，未知可空"),
        ("ISBN", "varchar(13)", "是", "无", "书号，非空时唯一"),
    ],
    "BookCopies": [
        ("CopyID", "int", "否", "自增", "副本主键"),
        ("BookID", "int", "否", "无", "所属书目外键"),
        ("ShelfLocation", "nvarchar(80)", "否", "无", "存放位置"),
        ("IsBorrowed", "bit", "否", "0", "占用为 1，可借为 0"),
    ],
    "ReaderCategories": [
        ("ReaderCategoryID", "int", "否", "自增", "读者类别主键"),
        ("CategoryName", "nvarchar(60)", "否", "无", "类别名称，唯一"),
        ("MaxBorrowCount", "smallint", "否", "无", "最大在借量，正数"),
        ("BorrowPeriodDays", "smallint", "否", "无", "借期天数，正数"),
    ],
    "Readers": [
        ("ReaderID", "int", "否", "自增", "读者主键"),
        ("ReaderCategoryID", "int", "否", "无", "读者类别外键"),
        ("ReaderNumber", "nvarchar(32)", "否", "无", "读者编号，唯一"),
        ("DisplayName", "nvarchar(80)", "否", "无", "姓名或显示名"),
        ("IsActive", "bit", "否", "1", "为 1 时可申请新借"),
    ],
    "Accounts": [
        ("AccountID", "int", "否", "自增", "账户主键"),
        ("LoginName", "nvarchar(64)", "否", "无", "登录名，唯一"),
        ("RoleCode", "varchar(6)", "否", "无", "管理员或读者"),
        ("ReaderID", "int", "是", "无", "读者外键，非空唯一"),
        ("PasswordHash", "varchar(255)", "是", "无", "密码摘要，启用必填"),
        ("IsEnabled", "bit", "否", "0", "账户启用为 1"),
        ("AccountVersion", "rowversion", "否", "系统生成", "账户行版本"),
    ],
    "Loans": [
        ("LoanID", "int", "否", "自增", "借阅主键"),
        ("ReaderID", "int", "否", "无", "读者外键"),
        ("CopyID", "int", "否", "无", "副本外键"),
        ("LoanStatus", "varchar(9)", "否", "'BORROWED'", "借阅状态"),
        ("BorrowedAt", "datetime2(3)", "否", "SYSUTCDATETIME()", "借出时刻"),
        ("ReturnedAt", "datetime2(3)", "是", "无", "归还时刻"),
        ("CancelledAt", "datetime2(3)", "是", "无", "撤销时刻"),
        ("DueAt", "datetime2(3)", "否", "无", "应还时刻"),
        ("ReaderCategorySnapshot", "nvarchar(60)", "否", "无", "当次类别名"),
        ("BorrowPeriodDaysSnapshot", "smallint", "否", "无", "当次借期"),
    ],
})
NAMES = ("图书类别", "书目", "馆藏副本", "读者类别", "读者资料", "登录账户", "借阅记录")
KEYS = ("类别名称", "无", "无", "类别名称", "读者编号", "登录名", "无")
COLUMNS = sum(map(len, SCHEMA.values()))
assert COLUMNS == 38


def relations(report):
    rows = []
    for (table, fields), alt in zip(SCHEMA.items(), KEYS):
        all_fields = "、".join(col[0] for col in fields)
        rows.append((table, all_fields, alt))
    report.table("relations", "七个关系模式及主键以外的候选键", (36, 102, 26),
                 ("关系名", "属性（首项为主键）", "其他候选键"), rows, centered=(2,), padding=80)


def dictionary(report, first, last):
    for name, (table, fields) in zip(NAMES[first:last], list(SCHEMA.items())[first:last]):
        widths = (48, 33, 14, 29, 40) if table != "Loans" else (51, 26, 13, 41, 33)
        report.table("dict_" + table.lower(), name + "表（" + table + "）", widths, HEAD, fields,
                     centered=(2, 3), padding=55 if first == 3 else 65)
