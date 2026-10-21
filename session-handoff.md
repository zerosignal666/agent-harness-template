# Session Handoff

> 机器状态来自 `feature_list.json`；本文件记录决策原因、风险和下一步。

**Last Updated:** 2026-09-25 **Active Feature:** feat-001 初始化项目 Harness（in-progress）

## Current Objective

- Goal：将模板复制到真实项目并完成首次配置。
- Current status：模板文件已创建，尚未针对具体项目配置。

## Decisions

- 功能清单是状态唯一权威来源。
- 检查命令使用参数数组，不使用 shell 字符串拼接。
- 会话内容基线使用 SHA-256，不依赖修改时间。
- progress 与 handoff 保留机器可读状态行，但不重复拥有功能状态。

## Next Steps

1. 修改 `.harness/project.json`。
2. 修改功能清单和两份状态行。
3. 运行 doctor。
4. 运行 start 建立会话合同。
5. 同步当日日志后运行完整门禁。
