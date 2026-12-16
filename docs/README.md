# Bot 项目文档与开发入口

## 项目文档

- [界面参考原型](../UI.html) — 本地 AI Bot 界面设计参考

- [根目录使用说明](../README.md) — 环境初始化、本地配置、自检命令、测试入口与当前实现边界
- [项目总计划书（PRD）](PRD.md) — 产品愿景、范围、功能/非功能需求、项目级验收与发布策略
- [PRD-00 产品基础设定与架构边界](PRD-00.md) — 长期产品边界、架构和技术决策
- [PRD-01 Python 项目骨架交付记录](PRD-01.md) — PRD-01 实际交付与验证记录
- [PRD-02 Provider 接入与本地凭据存储](PRD-02.md) — Provider 接入、本地凭据存储切片与验收标准
- [ADR-001：PydanticAI 原生 Provider 主路径](ADR-001-pydanticai-native-provider.md) — Agent 唯一模型执行路径、凭据/路由/资源边界与未完成验收门槛
- [PRD-03 任务与人工审查](PRD-03.md) — TaskPackage 版本、任务状态机、审批授权、事件持久化与恢复计划
- [PRD-04 Worker 执行](PRD-04.md) — 同进程串行 Worker、有限执行轮次、暂停/恢复与结果回传计划
- [PRD-04.5 Worker 进程隔离](PRD-04.5.md) — 子进程执行后端、工作区隔离、资源限制、取消与崩溃恢复
- [PRD-05 内部协作消息](PRD-05.md) — Agent/Worker 身份、频道、消息路由、投递、认领与幂等
- [PRD-06 结果汇聚与证据](PRD-06.md) — Artifact/Evidence、验收评估、冲突处理和最终报告
- [PRD-07 桌面应用](PRD-07.md) — 本地工作台、审批/运行/结果视图、备份、升级与迁移
- [PRD-08 远程 Worker](PRD-08.md) — 节点身份、安全通信、远程隔离、租约和结果验证
- [PRD-09 底层自我迭代进化引擎](PRD-09.md) — 经验记忆、诊断、改进提案、隔离实验、策略发布与回滚
- [PRD-10 底层知识库引擎](PRD-10.md) — 文档/网页/项目知识、版本化存储、全文/混合检索、权限与来源引用
- [开源项目调研与复用决策](OPEN_SOURCE_RESEARCH.md) — 多平台候选项目、许可证初筛、架构借鉴和复用准入标准
- [开源项目参考内容库](OPEN_SOURCE_REFERENCE.md) — 用户指定/确认的参考项目档案、横向对照和后续源码审查清单

## 文档分工

根目录 `README.md` 是首次运行和自检入口；PRD.md 是项目总需求、阶段索引和依赖路线；PRD-00.md 记录长期架构约束；PRD-01.md 记录已完成的骨架交付事实；PRD-02.md 规划 Provider 接入与本地凭据存储实现；ADR-001-pydanticai-native-provider.md 记录已选定的 PydanticAI 原生 Provider 主路径及其生产验收门槛；PRD-03.md 规划任务版本、持久化和人工审查；PRD-04.md 规划同进程串行 Worker 执行；PRD-04.5.md 规划 Worker 子进程隔离；PRD-05.md 规划内部协作消息；PRD-06.md 规划结果汇聚与证据验收；PRD-07.md 规划桌面工作台与升级迁移；PRD-08.md 规划后置远程 Worker；PRD-09 规划独立于 Agent Runtime 的底层进化引擎；PRD-10 规划独立于 Agent Runtime 的底层知识库；OPEN_SOURCE_RESEARCH.md 记录跨平台开源调研、证据与采用决策；OPEN_SOURCE_REFERENCE.md 记录用户指定/确认项目的参考档案和横向对照。两份开源文档均为参考资料，不自动授权复制代码或引入依赖。

## 当前仓库目录结构

以下结构根据当前 `main` 分支实际文件整理。它描述的是**已经存在的目录和文件**，不是未来规划；尚未实现的 Registry、Factory、Adapter、模型目录等不会提前列入当前结构。

```text
bot/
├── README.md
├── .github/workflows/python.yml
├── .env.example
├── .gitignore
├── docs/
│   ├── PRD.md
│   ├── PRD-00.md
│   ├── PRD-01.md
│   ├── PRD-02.md
│   ├── PRD-03.md
│   ├── PRD-04.md
│   ├── PRD-04.5.md
│   ├── PRD-05.md
│   ├── PRD-06.md
│   ├── PRD-07.md
│   ├── PRD-08.md
│   ├── PRD-09.md
│   ├── PRD-10.md
│   ├── OPEN_SOURCE_RESEARCH.md
│   ├── OPEN_SOURCE_REFERENCE.md
│   └── README.md
├── UI.html
└── python/
    ├── requirements.in
    ├── requirements-lock.txt
    ├── requirements-dev.txt
    ├── scripts/
    │   └── checks/
    │       ├── agent_mcp_check.py
    │       ├── config_store_check.py
    │       └── provider_contract_check.py
    ├── src/
    │   ├── hello_agent.py
    │   ├── mcp_server_demo.py
    │   ├── bot/
    │   │   ├── __init__.py
    │   │   ├── core/
    │   │   │   ├── __init__.py
    │   │   │   └── config/
    │   │   │       ├── __init__.py
    │   │   │       └── settings.py
    │   │   ├── domain/
    │   │   │   ├── __init__.py
    │   │   │   └── models.py
    │   │   └── storage/
    │   │       ├── __init__.py
    │   │       ├── config_repo.py
    │   │       ├── credential_backend.py
    │   │       ├── paths.py
    │   │       └── secure_store.py
    │   └── providers/
    │       ├── __init__.py
    │       ├── base.py
    │       ├── compat.py
    │       ├── contracts.py
    │       ├── credentials.py
    │       └── errors.py
    └── tests/
        ├── __init__.py
        └── unit/
            ├── __init__.py
            ├── test_config_repo.py
            ├── test_provider_contracts.py
            └── test_storage_imports.py
```

### 目录职责

| 路径 | 职责 |
| --- | --- |
| `.github/workflows/` | CI 工作流；当前运行单元测试和存储/Provider 边界检查 |
| `docs/` | 产品需求、阶段计划、交付记录与开源调研 |
| `UI.html` | 项目根目录的界面参考原型 |
| `python/src/` | Python Agent 运行时代码与规范包入口 |
| `python/scripts/checks/` | 开发与 CI 使用的独立自检脚本，不进入运行时包 |
| `python/src/bot/core/` | 应用级基础设施与环境配置 |
| `python/src/bot/domain/` | 与外部服务和基础设施无关的领域模型 |
| `python/src/bot/storage/` | Profile 仓库、凭据后端、本地加密与跨平台路径 |
| `python/src/providers/` | Provider 统一接口、请求/响应契约、凭据类型和错误模型 |
| `python/tests/unit/` | 自动化单元测试；按测试类型分组 |
| `python/requirements.in` | 直接运行依赖声明；保持依赖范围与实际代码用途一致 |
| `python/requirements-lock.txt` | 由 pip-tools 生成的完整运行依赖锁定；CI 会校验锁文件并安装此文件 |
| `python/requirements-dev.txt` | 开发辅助依赖说明；测试使用内置 unittest |

### 标准包入口与旧文件清理

`python/src/bot/` 是唯一规范包入口。配置、领域模型和存储实现分别从 `bot.core.config`、`bot.domain.models` 与 `bot.storage` 导入；旧的顶层兼容转发文件已清理。迁移不改变现有配置文件格式、数据目录、加密密钥位置或凭据回滚语义。

### 当前 Provider 实现边界

当前 `python/src/providers/` 只包含 PRD-02.1 的内部契约与兼容数据归一化。以下能力**尚未实现**，因此不属于当前目录结构：

- Provider Registry 与 Adapter 注册发现。
- OpenAI Chat HTTP/SSE 网络 Adapter。
- Provider Factory。
- 模型目录获取、缓存与规范化。
- 能力解析与用户覆盖管理。

后续实现时，按 PRD-02 的阶段计划增量创建对应目录和文件，并在代码实际落地后同步更新本目录树；不要仅因计划中出现目录就将其描述为已存在。

## 自检入口

旧版 `.env` 配置读取自检（不创建 SDK 客户端、不发起模型请求）：

```bash
cd python && .venv/bin/python src/hello_agent.py
```

MCP 工具链路：

```bash
cd python && PYTHONPATH=src .venv/bin/python scripts/checks/agent_mcp_check.py
```

本地配置与加密存储自检：

```bash
cd python && PYTHONPATH=src .venv/bin/python scripts/checks/config_store_check.py
```

Provider 契约自检：

```bash
cd python && PYTHONPATH=src .venv/bin/python scripts/checks/provider_contract_check.py
```

单元测试：

```bash
cd python && python -m unittest discover -s tests -t . -v
```

## 当前技术基线与状态

- 首期语言：Python。
- Agent 起步框架：pydantic-ai；其他框架按实际需求评估。
- MCP：作为外部工具挂载通道。
- PRD-00、PRD-01：已完成。
- PRD-02：`main` 当前仍保留已验收的内部契约基线；`testing` 已实现 PRD-02.2 不可变 Adapter Registry、方案 A/ADR-001、ModelRoute/ModelRouter/ResolvedModel、`bot.integrations.pydantic_ai_runtime.ProviderRuntime` 和应用层 `bot.application.agent_runtime.AgentRuntime/AgentSession`。CI #478 已通过固定路由、工具/流式、共享 Client 租约与取消兄弟会话隔离检查；CLI/Worker/服务入口接线、持久化 Route/Gateway 目标和完整生命周期压力回归仍待完成。HTTP Adapter、模型目录与能力解析也未完成。PRD-09 与 PRD-10 已完成架构计划，均尚无运行时代码。

## 开发规则

1. 按 `PRD.md` 中的阶段顺序和依赖推进；未到对应阶段的能力不得提前实现。当前优先完成 PRD-02.1 完整验收；本地凭据安全专项的近期实现与 CI 检查已通过，但 PRD-02 整体仍未验收，跨资源恢复边界、缓存隔离和迁移审查仍待完成。随后依序推进 PRD-02.2 Adapter Registry、PRD-02.3-A PydanticAI/固定路由 Spike，再实施 HTTP Adapter、Factory、模型目录和能力解析。PRD-09 与 PRD-10 已完成架构计划，均尚无运行时代码。
2. **分支规则：** `main` 是正式主线，`testing` 是长期测试专用分支；所有测试验证在 `testing` 进行，验收通过后再按明确步骤更新 `main`。不得擅自创建、删除或改名分支；尤其不得删除 `testing`。每次 Git 写入前必须合并执行自检与项目审查。
3. **优先利用可用的开源成果加快开发。** 开发过程中可以直接调研、选用、复用或集成 GitHub、Gitee 等平台上可用的开源仓库、库、组件、协议实现、工具和工程方案，避免重复造轮子，缩短开发周期。
4. 复用开源内容前，必须核实项目来源、维护状态、许可证及其适用条件、版本兼容性、安全风险、依赖和供应链风险。遵守对应许可证及版权要求；按要求保留版权声明、许可证文本和 NOTICE，并记录来源仓库、版本/提交、许可证及本项目中的使用位置。
5. 不得直接引入许可证不明、来源不可信、存在已知严重安全问题或与项目授权/分发方式冲突的代码。不能因为代码公开可见就默认其允许复制、修改或再分发。
6. 引入的开源实现必须经过适配和审查，符合本项目 PRD、模块职责、依赖方向、Provider 契约、配置与凭据安全边界；不得为了复用而破坏既有架构、数据格式或兼容性。
7. 开源复用不替代项目自检、代码审查、自动化测试和 Git 前验收。对引入或修改的代码必须执行与影响范围相匹配的验证，并记录必要的来源与改动。
