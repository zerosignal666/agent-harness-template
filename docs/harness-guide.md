# Harness v2 工程规范

## 六类工件

| 工件 | 职责 |
|---|---|
| `.harness/project.json` | 项目身份、受管路径、工具链探测和验证命令 |
| `feature_list.json` | 功能、依赖、状态、验证命令、证据 |
| `.harness/session.json` | 当前会话目标、范围和内容基线 |
| `progress.md` | 用户可读当前摘要 |
| `session-handoff.md` | 决策原因、风险和下一步 |
| `logs/YYYY-MM-DD.md` | 追加式历史记录 |

## 生命周期

1. `doctor`：确认项目身份、路径、解释器、依赖和状态一致性。
2. `start`：为唯一活动功能声明目标、范围和必需检查，保存内容基线。
3. `check`：运行配置化检查和内容记录门禁。
4. `close`：完整检查通过后关闭会话。
5. `abort`：记录阻塞原因，不伪装完成。

## 状态不变量

- `project_id` 必须等于项目根目录名。
- 必须恰好有一个 `in-progress` 功能。
- 非完成项必须提供 `verification`，完成项必须提供 `evidence`。
- 活动功能的依赖必须全部完成，依赖图不得有环。
- progress 与 handoff 的状态行必须和活动功能一致。
- active session 必须属于当前项目和活动功能。
- 验证摘要只在内容 digest 与当前受管树相同时为 fresh。

## 内容记录门禁

`start` 对所有受管文件计算 SHA-256。`records` 比较当前内容与基线，并要求当日日志提及每个变化文件的 basename。复制文件、修改时区或 touch 文件不会改变判断。

progress、handoff、日志、session 和 verification-summary 不进入代码 digest，避免记录自身导致递归失效；它们由结构化状态和内容提及规则单独约束。

## 验证配置

模板与目标语言解耦。核心控制器仅使用 Python 标准库；目标项目可以使用任意语言和构建系统。每项检查由 `.harness/project.json` 声明：

Python 3 是 Harness 自身的控制平面依赖，类似项目使用的 CI Runner；它不参与目标程序构建，也不要求目标仓库包含 Python 业务代码。如果团队不愿安装该运行时，可以按同一 JSON 契约重写控制器，而不改变状态文件和生命周期。

- `name`：稳定名称。
- `command`：参数数组，支持 `{harness_python}` 与 `{root}`。
- `env`：可选环境变量。

不接受 shell 命令字符串，避免转义差异和命令注入。命令可以调用 npm、pnpm、cargo、go、dotnet、Maven、Gradle、CMake、pytest 或其他本地工具。项目可按风险添加 lint、类型检查、集成测试、GUI 冒烟、打包和真实平台验证。

## 错误码

| 范围 | 含义 |
|---|---|
| H100-H149 | 身份、Schema、功能与交接状态 |
| H200-H239 | 环境、会话与记录 |
| H300 | 配置化执行检查失败 |

错误必须同时说明失败原因和修复方法。重复出现的人工审查意见应优先转化为测试或机械规则，而不是不断扩充 `AGENTS.md`。

## 能力边界

Harness 能证明命令执行结果、状态一致性和记录覆盖，不能证明叙述必然诚实，也不能用模拟环境替代真实设备、网络、权限、签名或公证验证。
