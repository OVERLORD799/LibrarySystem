# 课程报告生成与核验

本目录用于重做《图书管理系统设计及开发》。生成器不连接数据库，不启动业务服务。课程提交包只取同一次输出的 DOCX 和 PDF。工具、成员配置和逐页核验图留在工程侧。

## 输入与环境

- 在集成后的工程根目录执行。默认读取 `docs/06_testing/evidence/r5/database/` 下的 `schema.json`、`install.txt`、`backup.txt`、`restore.txt`、`screenshots.txt`、`service.txt`。在隔离工作树中用 `--db` 指向上述文件所在目录。数据库或服务结果变化时，应先复核正文实例。
- `report.py` 为六章正文，`schema.py` 为字段定义，`diagrams.py` 根据既有功能结构、实体关系和借阅流程重绘五张图。三层架构和状态图复用 `docs/06_testing/evidence/swarm/diagrams/` 中的 `layers.png`、`loan_state.png`。
- `--screens` 指向 13 张窗口原图所在目录。本机采集目录为 `build/verification/r5/screenshots`。若只有候选 DOCX，可用下方命令从文档提取原图并逐一校验 SHA-256。
- 实测 Windows、Python 3.12、python-docx 1.2.0、lxml 6.1.1、Pillow 13.0.0、pdfplumber 0.11.9、pypdf 6.10.0 及 Poppler 26.07.0。排版需要宋体、黑体、微软雅黑、Arial 和 Times New Roman。核验时 `pdftoppm` 应在 PATH 中。
- 导出依赖提供 `Word.Application` COM 接口的 WPS 文字。本次使用 WPS 12.1.0.29690。Windows PowerShell 在隐藏的空白编辑器会话中只读打开新生成的 DOCX 并导出 PDF。若接口返回已有文档的会话则停止。其他编辑器分页及字体可能不同，须重新核验。

## 重做文档

如需从已有 DOCX 提取截图，先在工程根目录运行下方命令。示例中将现有 DOCX 放在已忽略的 `build/r5/input` 内。

```powershell
python tools/course_report/extract_screens.py "build/r5/input/图书管理系统设计及开发.docx" build/r5/captures
```

下方命令使用新目录生成。如直接使用原始截图，将第一行的路径改为上述采集目录。

```powershell
$captures = "build/r5/captures"
python tools/course_report/build.py --screens $captures --out build/r5/rebuilt
python tools/course_report/verify.py build/r5/rebuilt/pass2 --screens $captures --render
```

第一轮导出确定分页。第二轮写回 Word 目录的页码缓存并重新导出，以最后显示的 `Outputs in` 目录为准。页码变化时再做一轮，无法稳定则停止。不得将 `first` 或 `--inspection` 产物当作正式报告。文件创建时间、导出器和字体子集会影响二进制哈希。

核验时保留 `manifest.json`。脚本检查元数据、DOCX 样式和字段、PDF 字形坐标、目录、图表、链接及原始截图。逐页查看 `rendered/page-*.png`，复核中文、行距、裁切、段落和图表。仅将同一输出目录中的 DOCX 和 PDF 一起放进新的候选目录，再核对交付清单和压缩包。

## 组员资料

未提供成员信息时，封面和第 1 章保留占位与待补清单。负责人确认后，可直接编辑 Word，或将仅供本地使用的 UTF-8 JSON 存于 `build/r5/team.local.json`。根对象中的 `class` 和 `date` 为班级及报告日期字符串，`members` 为 1 至 3 项数组。每项包含字符串 `name`、`id`、`work`、`rank`，对应姓名、学号、主要任务及成果、贡献排名或并列说明。姓名按正式组员顺序列出，学号保留前导零。

单人组也可使用 `build/r5/member.local.json` 简式配置，字段为 `class_name`、`name`、`student_id` 和 `date` 四个字符串。简式按已确认的单人分工列出需求、系统设计、数据库、程序、测试与报告，贡献排名为第 1 名。多人组或另有实际分工时使用上文完整格式。核验时必须传入同一份本地资料。不将成员信息写入审计摘要、日志、公开预览或提交历史。

```powershell
$team = "build/r5/member.local.json"
python tools/course_report/build.py --screens $captures --out build/r5/personalized --team $team
python tools/course_report/verify.py build/r5/personalized/pass2 --screens $captures --team $team --render
```

直接编辑 DOCX 后须更新全部域和目录、重新导出 PDF 再核对每页，原有清单哈希将失效。成员信息、报告、页面预览和临时文件不进 Git。
