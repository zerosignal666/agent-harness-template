# Harness 工程优化版

这是一个语言无关的可复用 Agent Harness 模板，适用于 JavaScript/TypeScript、Java、Go、Rust、C#、Python、桌面应用和混合仓库。它解决五类问题：打开错误仓库、状态文件互相矛盾、会话范围失控、只凭感觉宣布完成、记录可被时间戳伪造。

Harness 控制器由 Python 标准库实现，但这只是控制平面的运行时，不限制目标项目语言，也不要求项目使用 pip、pytest 或 Python 源码。所有项目工具链和检查命令均由 JSON 配置。

## 包含能力

- 仓库身份锁：项目 ID 必须与目录名一致。
- 单一功能状态源：`feature_list.json` 是功能状态权威来源。
- 会话范围合同：记录目标、允许范围、排除项、必需检查和内容基线。
- 内容级记录门禁：使用 SHA-256，不依赖 mtime。
- 配置化验证：编译、pytest、GUI 或其他命令都在 `.harness/project.json` 声明。
- 结构化交接：progress 与 handoff 的状态头必须与功能清单一致。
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
