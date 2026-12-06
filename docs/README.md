# Bot 项目文档与开发入口

## 项目文档

- [项目总计划书（PRD）](PRD.md) — 产品愿景、范围、功能/非功能需求、项目级验收与发布策略
- [PR 路线图与状态总表](PR-ROADMAP.md) — 阶段依赖、状态、执行顺序和 Git 规则
- [PR-00 基础设定与架构边界](PR-00-foundation.md) — 长期产品边界、架构和技术决策
- [PR-01 Python 项目骨架交付记录](PR-01-project-skeleton.md) — PR-1 实际交付与验证记录
- [PR-02 Provider 实施计划](PR-02-provider-plan.md) — Provider 接入层切片与验收标准

## 文档分工

PRD 定义整个产品要解决的问题和验收目标；PR-00 记录长期架构约束；PR-1 记录已经完成的骨架交付事实；PR-2 规划当前下一阶段的 Provider 接入实现。阶段状态以 PR-ROADMAP 为准。

## 目录

- `python/` — Python Agent 内核、依赖清单和源码
- `.env.example` — 高级用户命令行兜底模板；真实 `.env` 不提交版本库

## 自检入口

Python Agent 骨架：

```bash
cd python && .venv/bin/python src/hello_agent.py
```

MCP 工具链路：

```bash
cd python && .venv/bin/python src/agent_mcp_check.py
```

本地配置与加密存储自检：

```bash
cd python && .venv/bin/python src/config_store_check.py
```

## 当前技术基线与状态

- 首期语言：Python。
- Agent 起步框架：pydantic-ai；其他框架按实际需求评估。
- MCP：作为外部工具挂载通道。
- PR-00、PR-1：已完成。
- PR-2：计划已整理，待开发。
- PR-2b：相关实验性代码存在，尚待独立正式验收。

## 开发规则

按 [PR 路线图](PR-ROADMAP.md) 顺序推进。当前下一步为 PR-02.1；开始编码前先审查现有源码和 PR-2b 兼容性。正式开发只进入 `main`；不要求创建 GitHub PR。
