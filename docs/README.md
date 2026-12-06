# Bot 项目文档与开发入口

## 项目文档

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
├── README.md                          # 根目录快速使用说明：环境、配置、自检与边界
├── .github/
│   └── workflows/
│       └── python.yml                 # Python 自动化测试与边界检查
├── .env.example                       # 本地开发环境变量示例（不含真实凭据）
├── .gitignore                         # 忽略本地密钥、环境文件、缓存和构建产物
├── docs/
│   ├── PRD.md                         # 项目总计划书与阶段索引
│   ├── PRD-00.md                      # 产品基础设定与架构边界
│   ├── PRD-01.md                      # Python 项目骨架交付记录
│   ├── PRD-02.md                      # Provider 接入与本地凭据存储实施计划
│   ├── README.md                      # 文档入口、当前目录结构和自检说明
│   └── local-ai-bot-ui-mockup.html    # 桌面应用界面参考稿（非正式应用实现）
└── python/
    ├── requirements-lock.txt          # 锁定的运行依赖
    ├── requirements-dev.txt           # 开发与测试依赖
    ├── src/
    │   ├── agent_mcp_check.py         # Agent 与 MCP 工具链路自检
    │   ├── config.py                  # 早期环境变量配置读取
    │   ├── config_repo.py             # Provider Profile 与凭据仓库
    │   ├── config_store_check.py      # 本地配置/加密存储边界自检
    │   ├── credential_backend.py      # 凭据后端抽象与加密文件实现
    │   ├── hello_agent.py             # Agent 最小运行自检入口
    │   ├── mcp_server_demo.py         # FastMCP 示例服务
    │   ├── models.py                  # Provider Profile、模型元数据和能力模型
    │   ├── paths.py                   # 跨平台配置与缓存路径
    │   ├── provider_contract_check.py # Provider 契约边界自检
    │   ├── secure_store.py            # Fernet 本机加密存储
    │   └── providers/
    │       ├── __init__.py            # Provider 契约包入口
    │       ├── base.py                # ModelClient / ProviderAdapter 协议
    │       ├── compat.py              # 默认 OpenAI Chat 兼容数据归一化
    │       ├── contracts.py           # 请求、响应、流事件与生命周期契约
    │       ├── credentials.py         # 与 Profile 分离的运行时凭据模型
    │       └── errors.py              # Provider 内部统一异常类型
    └── tests/
        ├── test_config_repo.py        # Profile、凭据仓库与回滚测试
        └── test_provider_contracts.py # Provider 请求和流事件契约测试
```

### 目录职责

| 路径 | 职责 |
| --- | --- |
| `.github/workflows/` | CI 工作流；当前运行单元测试和存储/Provider 边界检查 |
| `docs/` | 产品需求、阶段计划、交付记录和界面参考资料 |
| `python/src/` | Python Agent 内核及基础配置、存储和 Provider 契约源码 |
| `python/src/providers/` | Provider 统一接口、请求/响应契约、凭据类型和错误模型 |
| `python/tests/` | 自动化单元测试 |
| `python/requirements-lock.txt` | 运行依赖版本锁定 |
| `python/requirements-dev.txt` | 开发辅助依赖；测试使用内置 unittest |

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
cd python && .venv/bin/python src/agent_mcp_check.py
```

本地配置与加密存储自检：

```bash
cd python && .venv/bin/python src/config_store_check.py
```

Provider 契约自检：

```bash
cd python && .venv/bin/python src/provider_contract_check.py
```

单元测试：

```bash
cd python && python -m unittest discover -s tests -v
```

## 当前技术基线与状态

- 首期语言：Python。
- Agent 起步框架：pydantic-ai；其他框架按实际需求评估。
- MCP：作为外部工具挂载通道。
- PRD-00、PRD-01：已完成。
- PRD-02：PRD-02.1 契约开发中；本地凭据存储实验性实现存在；整体 Provider 能力与存储边界待验收。

## 开发规则

按 PRD.md 中的阶段顺序和依赖推进。当前为 PRD-02.1 契约开发；Registry、Adapter、Factory、目录和能力解析在后续切片实现。正式开发只进入 `main`；按照需求更新 GitHub PRD。
