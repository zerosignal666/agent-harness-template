# Harness 工程优化版：让 Agent 跨会话接续工作

这是一个语言无关的可复用 Agent Harness 模板，核心用途是**跨会话交接**：把项目状态、决策原因、工作记录和下一步留在仓库里，让新会话或接手的 Agent 能够继续工作。

当对话变长、上下文压缩、换一个 Agent，或者隔几天重新打开项目时，接手者需要快速回答：上一轮做到了哪里？为什么这样做？哪些还没完成？下一步应该先做什么？本模板通过功能清单、交接文档和历史日志共同保存这些信息，减少重复探索和上下文丢失。

适用于 JavaScript/TypeScript、Java、Go、Rust、C#、Python、桌面应用和混合仓库，同时提供项目身份检查、状态一致性检查、会话范围声明和基于内容哈希的变更记录门禁。

Harness 控制器由 Python 标准库实现，但这只是控制平面的运行时，不限制目标项目语言，也不要求项目使用 pip、pytest 或 Python 源码。所有项目工具链和检查命令均由 JSON 配置。

## 跨会话交接如何工作

| 文件 | 接手时要回答的问题 |
|---|---|
| `AGENTS.md` | 项目有哪些规则，应该从哪里开始？ |
| `feature_list.json` | 当前在做哪个功能，依赖和完成判据是什么？ |
| `progress.md` | 项目目前整体进展如何？ |
| `session-handoff.md` | 上一轮的目标、决策原因、风险和下一步是什么？ |
| `logs/YYYY-MM-DD.md` | 之前改了什么，为什么改，执行过哪些验证？ |
| `.harness/session.json` | 当前会话的目标、范围声明和内容基线是什么？ |

**结束一轮工作时**，把已完成、未完成、关键决策及原因、阻塞、验证情况和下一步写入交接文档，并在当日日志中说明本轮文件变化。下一步应具体到接手者能够直接开始执行的动作。

**开启新会话时**，先读取 `AGENTS.md`、功能清单、progress、handoff 和相关日志，再运行 `doctor`、`status` 核对当前状态；如果仍有活动会话，先明确继续它，或按现有流程 close/abort 后再启动下一轮。

目前交接正文和日志说明由使用者或 Agent 维护；控制器检查部分结构化状态和变更文件提及，不自动生成完整交接，也不校验所有叙述的完整性。跨会话会话链、日志精确路径匹配和独立交接命令是后续优先改进方向。

## 包含能力

- 仓库身份锁：项目 ID 必须与目录名一致。
- 单一功能状态源：`feature_list.json` 是功能状态权威来源。
- 会话范围合同：记录目标、允许范围、排除项、必需检查和内容基线。
- 内容级记录门禁：使用 SHA-256，不依赖 mtime。
- 配置化验证：编译、pytest、GUI 或其他命令都在 `.harness/project.json` 声明。
- 跨会话交接：用 handoff 保存决策原因和下一步，用 progress 展示当前摘要，用日志保留历史；两份文档的状态头必须与功能清单一致。
- 生命周期命令：`doctor / configure / start / status / check / records / close / abort`。
- 面向 Agent 的稳定错误码和修复指导。

## 接入新项目

模板交付时不包含 `.harness/session.json` 和 `.harness/verification-summary.json`。它们分别由首次 `start` 和首次完整 `check` 生成，避免把模板目录的内容哈希误带到目标项目。

1. 将本目录中的文件复制到项目根目录，不要覆盖已有业务文件。
2. 编辑 `.harness/project.json`：
   - `project_id` 改为项目根目录名称。
   - `edition` 填主版、macOS、Windows 等版本标识。
   - 将 `template_mode` 改为 `false`。
   - 按项目调整 `environment_checks`、`managed` 和 `checks`。
3. 编辑 `feature_list.json`，保留恰好一个 `in-progress` 功能。
4. 同步 `progress.md` 与 `session-handoff.md` 顶部状态行。
5. 安装项目依赖后运行：

```powershell
py -3 scripts/harness.py doctor
py -3 scripts/harness.py start --feature feat-001 --goal "初始化 Harness" --in-scope "Harness 文件" --out-of-scope "业务功能" --required-check "bash init.sh"
```

macOS/Linux 将 `py -3` 换为 `python3`。

完成记录同步后运行：

```bash
bash init.sh
```

Windows 没有 Git Bash 时可直接运行：

```powershell
.\init.ps1
```

## 配置任意技术栈

`.harness/project.json` 中每个检查使用参数数组，不通过 shell 拼接：

```json
{
  "name": "pytest",
  "command": ["npm", "test", "--", "--runInBand"],
  "env": {}
}
```

检查命令可以是 `npm test`、`cargo test`、`go test ./...`、`dotnet test`、`mvn test`、`gradlew test`、`pytest` 或任意本地可执行程序。可用占位符：`{harness_python}`、`{root}`。例如 Qt 离屏冒烟：

```json
{
  "name": "gui-smoke",
  "command": ["{harness_python}", "-m", "scripts.ui_smoke"],
  "env": {"QT_QPA_PLATFORM": "offscreen"}
}
```

## 模板自检

```powershell
py -3 -m unittest discover -s tests -p test_harness.py -v
py -3 scripts/harness.py doctor
```

完整原则、文件职责和错误码见 `docs/harness-guide.md`。
常见技术栈配置示例见 `examples/check-configs.md`。
