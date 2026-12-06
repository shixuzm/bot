# Bot 项目文档与开发入口

## 项目文档

- [界面参考原型](../local-ai-bot-ui-mockup.html) — 本地 AI Bot 界面设计参考

- [根目录使用说明](../README.md) — 环境初始化、本地配置、自检命令、测试入口与当前实现边界
- [项目总计划书（PRD）](PRD.md) — 产品愿景、范围、功能/非功能需求、项目级验收与发布策略
- [PRD-00 产品基础设定与架构边界](PRD-00.md) — 长期产品边界、架构和技术决策
- [PRD-01 Python 项目骨架交付记录](PRD-01.md) — PRD-01 实际交付与验证记录
- [PRD-02 Provider 接入与本地凭据存储](PRD-02.md) — Provider 接入、本地凭据存储切片与验收标准

## 文档分工

根目录 `README.md` 是首次运行和自检入口；PRD.md 是项目总需求、阶段索引和依赖路线；PRD-00.md 记录长期架构约束；PRD-01.md 记录已完成的骨架交付事实；PRD-02.md 规划 Provider 接入与本地凭据存储实现。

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
│   ├── README.md
└── local-ai-bot-ui-mockup.html
└── python/
    ├── requirements-lock.txt
    ├── requirements-dev.txt
    ├── scripts/
    │   └── checks/
    │       ├── agent_mcp_check.py
    │       ├── config_store_check.py
    │       └── provider_contract_check.py
    ├── src/
    │   ├── config.py
    │   ├── config_repo.py              # 旧导入兼容入口
    │   ├── credential_backend.py      # 旧导入兼容入口
    │   ├── hello_agent.py
    │   ├── mcp_server_demo.py
    │   ├── models.py                  # 旧导入兼容入口
    │   ├── paths.py                   # 旧导入兼容入口
    │   ├── secure_store.py             # 旧导入兼容入口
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
| `docs/` | 产品需求、阶段计划与交付记录 |
| `local-ai-bot-ui-mockup.html` | 仓库根目录的界面设计参考原型 |
| `python/src/` | Python Agent 运行时代码及旧导入兼容入口 |
| `python/scripts/checks/` | 开发与 CI 使用的独立自检脚本，不进入运行时包 |
| `python/src/bot/core/` | 应用级基础设施与环境配置 |
| `python/src/bot/domain/` | 与外部服务和基础设施无关的领域模型 |
| `python/src/bot/storage/` | Profile 仓库、凭据后端、本地加密与跨平台路径 |
| `python/src/providers/` | Provider 统一接口、请求/响应契约、凭据类型和错误模型 |
| `python/tests/unit/` | 自动化单元测试；按测试类型分组 |
| `python/requirements-lock.txt` | 运行依赖版本锁定 |
| `python/requirements-dev.txt` | 开发辅助依赖；测试使用内置 unittest |

### Storage 迁移与兼容入口

存储正式实现位于 `python/src/bot/storage/`。根目录下的 `config_repo.py`、`credential_backend.py`、`secure_store.py` 和 `paths.py` 仅保留旧导入路径兼容转发；新代码应统一从 `bot.storage` 子模块导入。迁移不改变现有配置文件格式、数据目录、加密密钥位置或凭据回滚语义。

### 当前 Provider 实现边界

当前 `python/src/providers/` 只包含 PRD-02.1 的内部契约与兼容数据归一化。以下能力**尚未实现**，因此不属于当前目录结构：

- Provider Registry 与 Adapter 注册发现。
- OpenAI Chat HTTP/SSE 网络 Adapter。
- Provider Factory。
- 模型目录获取、缓存与规范化。
- 能力解析与用户覆盖管理。

后续实现时，按 PRD-02 的阶段计划增量创建对应目录和文件，并在代码实际落地后同步更新本目录树；不要仅因计划中出现目录就将其描述为已存在。

## 自检入口

Python Agent 骨架：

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
- PRD-02：PRD-02.1 契约开发中；本地凭据存储实验性实现存在；整体 Provider 能力与存储边界待验收。

## 开发规则

按 PRD.md 中的阶段顺序和依赖推进。当前为 PRD-02.1 契约开发；Registry、Adapter、Factory、目录和能力解析在后续切片实现。正式开发只进入 `main`；按照需求更新 GitHub PRD。
