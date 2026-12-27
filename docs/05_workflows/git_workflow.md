# 本地 Git 工作流

P1-10 / NFR-006 已批准。当前只使用本机仓库，禁止配置远程和推送。负责人独立审查前保留功能分支，主分支只接收经批准的结果。

## 1. 基线与分支

开始时 master 未有提交，无其他有效历史。先核对忽略规则、凭据和待纳入路径，保留原有 78 个文件，建立 `034df1a421320289bfb5a9e40166a7022c31dfc9`，再将 master 改名为 main，创建本地轻量标签 `v0.1.0` 并切换至 `feature/design-sync`。R2-A 文件变更均在该分支。不重复执行建基线、重命名或打标步骤。提交和验证证据见[交付报告](../06_testing/round2a_verification.md)。

R2-A 设计 `8b36559` 和报告 `42df81d` 已通过独立审查。按负责人授权从 main 以 `--no-ff` 合入 feature/design-sync，合并节点 `08ce2665e40bd8f190d5555103f01fad0bbae41f` 的树与审核版本一致，保留两个父节点。当时 `main` 与轻量标签 `v0.2.0` 指向该节点。R2-B 从这里创建 `feature/auth`，本地分组提交到 da78bd0。业务阶段从该交付点建立 integration/business。

R5 合并前先用 `--business` 在 78fb1f1 核对原历史。按授权在 main 以 `--no-ff` 合入该提交，实测父节点依次为 08ce266、78fb1f1，文件树 b97929ef 与后者一致。随后在 5f2cb1c 建立轻量标签 `v1.0.0`，从这里创建发布分支及配套工作树。`--business` 和原版 `--r2b` 固定旧 main，保留历史断言，现用 `--release` 与本地标签读取原阶段。见[合并前后记录](../06_testing/evidence/r5/baseline.txt)。

## 2. 每轮步骤

1. 核对负责人授权、Git 身份、当前分支、工作区和暂存差异。先识别并保留其他人员修改，遇到冲突不强制覆盖。按本轮授权的基线建分支，以 Git worktree 隔离暂存区。
2. 以需求编号限定工作，先检查[设计决策](../02_architecture/design_decisions.md)与[追踪矩阵](../01_requirements/traceability_matrix.md)。公共接口、数据库和阶段校验清单共同演进，旧标签及历史证据固定。未知的接口实现保持 planned。
3. 执行[测试计划](../06_testing/test_plan.md)，检查未跟踪项、忽略规则、暂存差异与敏感信息。仅暂存本轮明确列出的路径。按授权本地提交，报告提交号、测试证据和剩余风险。不得为通过测试改写历史基线。
4. 停止并交负责人独立审查。收到明确合并授权后才将审查通过的版本合入 main，按需要另建阶段标签。未通过时留在原分支修正并重新验证。禁止以强制重置、清空或覆盖数据库排除冲突。

## 3. 本机保留的分支

| 分支 | 工作范围 | 当前状态 |
| --- | --- | --- |
| `main` | 可追溯的主线基线 | 已审 R4，指向 v1.0.0，R5 未合入 |
| `feature/design-sync` | P1 同步、测试库演练、契约与回归 | R2-A 已合入，保留分支 |
| `feature/auth` | R2-B 凭据初始化、身份、会话与桌面工作区 | 固定 da78bd0，独立工作树只读复查 |
| `integration/business` | R2-C 至 R4 公共修正、业务集成、测试及验收 | 78fb1f1，已审核合入，保留分支 |
| `feature/books` | 图书类别、书目、副本、统一批次及 CSV | 已集成，保留 library_system_books |
| `feature/readers` | 类别规则、资料及原子开户 | 已集成，保留 library_system_readers |
| `feature/loans` | 本人借还、撤销、历史、管理员只读 | 已集成，保留 library_system_loans |
| `test/business` | 独立 A 至 H、跨页及跨身份响应检查 | 已集成，保留 library_system_testing |
| `integration/release` | R5 公共改动、集成与交付 | 当前根工作树，等待最终审查 |
| `release/database` | 正式库与回放 | 已集成，保留 library_system_r5_database |
| `release/distribution` | 启停及运行库 | 已集成，保留 library_system_r5_distribution |
| `docs/course-report` | 设计报告和排版检查 | 已集成，保留 library_system_r5_report |
| `test/release` | 黑盒、部署、独立验收 | 已集成，保留 library_system_r5_qa |
| `review/release` | 课程打分、代码与实物审查 | 已集成，保留 library_system_r5_review |

R4 四棵开发工作树从统一节点 8ad6ef5 建立，快进接收 f4c5c29 的 Unicode 测试修正。测试分支还快进到已集成后端的 c6a425b。应用程序与 PDB 位于各工作树自己的 build 下。见[看板](swarm_board.md)。

## 4. 审查命令

以下命令仅检查本机版本库。当前检查保护 main、原标签、feature/auth、历史材料与候选路径。R2-B 使用专门的原提交工作树复查，不能用集成树冒充原始交付树。

```powershell
git status --short --branch --untracked-files=all
git branch -vv
git log --oneline --decorate --graph --all
git diff --stat v0.2.0 HEAD
git diff --check v0.2.0 HEAD
git tag --list
git remote
git worktree list
git diff --check da78bd0 HEAD
git diff --check v1.0.0 HEAD
python -B tests/check_git.py --release
python -B tests/check_swarm.py --check-baseline
python -B tests/check_release.py
```

[检查脚本](../../tests/check_git.py)对候选路径、文本和 PPT 内 XML 做规则扫描，PNG 另行查看。扫描只输出可疑位置，不输出原值。扫描不能替代提交前的人工审查。
