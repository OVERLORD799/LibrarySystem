# 本地 Git 工作流

P1-10 / NFR-006 已批准。当前只使用本机仓库，禁止配置远程和推送。负责人独立审查前保留功能分支，主分支只接收经批准的结果。

## 1. 基线与分支

开始时 master 未有提交，无其他有效历史。先核对忽略规则、凭据和待纳入路径，保留原有 78 个文件，建立 `034df1a421320289bfb5a9e40166a7022c31dfc9`，再将 master 改名为 main，创建本地轻量标签 `v0.1.0` 并切换至 `feature/design-sync`。R2-A 文件变更均在该分支。不重复执行建基线、重命名或打标步骤。提交和验证证据见[交付报告](../06_testing/round2a_verification.md)。

R2-A 设计 `8b36559` 和报告 `42df81d` 已通过独立审查。按负责人授权从 main 以 `--no-ff` 合入 feature/design-sync，合并节点 `08ce2665e40bd8f190d5555103f01fad0bbae41f` 的树与审核版本一致，保留两个父节点。`main` 与轻量标签 `v0.2.0` 指向该节点。R2-B 从这里创建 `feature/auth`，本地分组提交后停留在本分支，待下一次审查与授权。

## 2. 每轮步骤

1. 核对负责人授权、Git 身份、当前分支、工作区和暂存差异。先识别并保留其他人员修改，遇到冲突不强制覆盖。需要新分支时，从经审查的 main 创建本轮实际使用的一个分支。
2. 以需求编号限定工作，先检查[设计决策](../02_architecture/design_decisions.md)与[追踪矩阵](../01_requirements/traceability_matrix.md)。公共接口、数据库和阶段校验清单共同演进，旧标签及历史证据固定。未知的接口实现保持 planned。
3. 执行[测试计划](../06_testing/test_plan.md)，检查未跟踪项、忽略规则、暂存差异与敏感信息。仅暂存本轮明确列出的路径。按授权本地提交，报告提交号、测试证据和剩余风险。不得为通过测试改写历史基线。
4. 停止并交负责人独立审查。收到明确合并授权后才将审查通过的版本合入 main，按需要另建阶段标签。未通过时留在原分支修正并重新验证。禁止以强制重置、清空或覆盖数据库排除冲突。

## 3. 后续建议顺序

| 分支 | 工作范围 | 当前状态 |
| --- | --- | --- |
| `main` | 可追溯的主线基线 | R2-A，指向 v0.2.0 |
| `feature/design-sync` | P1 同步、测试库演练、契约与回归 | R2-A 已合入，保留分支 |
| `feature/auth` | R2-B 凭据初始化、身份、会话与桌面工作区 | 当前分支，待审查 |
| `feature/book-categories` | 先用一个类别模块验证完整三层路径和下拉来源 | 未创建 |
| `feature/books` | 书目、副本、统一批次及 CSV | 未创建 |
| `feature/readers` | 类别规则、资料及原子开户 | 未创建 |
| `feature/loans` | 本人借还、撤销、历史、管理员只读 | 未创建 |
| `feature/testing` | 端到端复核、恢复演练和交付检查 | 未创建 |

各阶段都要执行相应测试。最后的 testing 分支承担综合验收。尚未创建的分支仅表示计划。

## 4. 审查命令

以下命令只读取本机版本库。R2-B 专项检查固定两个父节点、已审查的树、分支及受保护路径。旧 --r2a 仅适用合并前的历史分支结构。

```powershell
git status --short --branch --untracked-files=all
git branch -vv
git log --oneline --decorate --graph --all
git diff --stat v0.2.0 HEAD
git diff --check v0.2.0 HEAD
git tag --list
git remote
python tests/check_git.py --r2b
```

[检查脚本](../../tests/check_git.py)对候选路径、文本和 PPT 内 XML 做规则扫描，PNG 另行查看。扫描只输出可疑位置，不输出原值。扫描不能替代提交前的人工审查。
