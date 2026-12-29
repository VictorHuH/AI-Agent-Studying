# DeepSeek Harness（工程实践调研）

> 【2026-12-29】调研完成。**非学习路线节点，是工作中调研/试用中记录的工具调研**，归入「工程实践补充」。
> 衔接 [[05-Agent]] / [[07-Skill]] / [[10-多Agent与SubAgent]]：DeepSeek Harness 是把 Agent 循环、工具调用、子 Agent、审批、护栏等已学机制做进一个"一切皆插件"的开源 Agent 运行时——**harness 本体的产品级组装**。
> 关键词：DeepSeek Harness、dsh、harness、Cordis、插件化 Agent 运行时

---

## 核心认知
> **DeepSeek Harness（dsh）是 DeepSeek 开源的插件化 Agent 运行时：把 harness 的每个部件（Agent 循环、终端、子智能体、网页搜索、审批…）都做成可装可卸的插件，由 profile 配置组装成不同形态（桌面 / Web / headless / SDK），模型无关。**

---

## 一、问题：什么是 harness，三者怎么分工

**harness = 模型外面的那套驾驭装置**（原意是马的挽具）。裸模型只会文本补全，套上 harness 才能干活：

- 系统提示 + 工具定义
- **Agent Loop**：模型思考 → 调工具 → 看结果 → 再思考
- 上下文管理（压缩、检索、注入项目约定）
- 权限与沙箱（哪些命令能跑、哪些要审批）
- 会话持久化、UI、子 Agent、MCP 接入等

**Claude Code 本身就是 Anthropic 的 harness，Codex 是 OpenAI 的 harness**；DeepSeek Harness 是 DeepSeek 开源的 harness（2026 年 8 月发布，public preview，MIT，仓库 `deepseek-ai/deepseek-harness`）。

🎯 **本质**：harness 不做决策，负责"给模型配装备、跑循环、管权限"；模型做决策。

---

## 二、原理：一切皆插件（Cordis）+ profile

### 1. 一切皆插件（Cordis）

dsh 基于 Cordis 框架，**Agent 的组成部件全部是插件**，不是写死在程序里：

- 内置部件也有开关和配置：子智能体、网页搜索与获取、Agent 循环、终端、自动电脑操作
- "卸"：关掉终端插件，Agent 就失去执行命令的手；关掉 Agent 循环可换一套调度方式
- "装"：插件管理器添加插件 / 自定义插件索引
- "造"：Creator mode 在对话里让 AI 写新插件；`dsh plugin --profile <name> add <pkg>`
- 插件之间通过 Cordis 的服务和事件协作，**配置决定最终组装出什么**

### 2. profile：一份有序的插件组合

`profile` = 有序的插件包栈 + 你的覆盖配置，`dsh` 命令本质是"按 profile 启动一套组装"：

| profile | 用途 |
|---|---|
| `web`（`dsh web` 即别名） | 浏览器 UI，默认 127.0.0.1 仅本机监听 |
| `headless` | 跑一个任务、输出结果后退出，适合脚本/CI 自动化 |
| `sdk` / `sdk-minimal` | Python SDK 驱动用（`deepseek-harness-sdk`，stdio 上的 JSON-RPC） |

配置与凭据默认存在 `$DSH_HOME`（默认 `~/.dsh`）：`profiles/<name>/cordis.patch.yml` 存配置覆盖，`.credentials.yaml` 存 API Key。

### 3. 模型无关 + 互操作

- 默认 `deepseek-official` provider；也可挂 `llm-pi-ai` 配任意 OpenAI 兼容端点/模型
- 可委派给 **Claude Code / Codex** 当子 Agent（`subagent-claude-code` / `subagent-codex`）
- 读 `AGENTS.md` / `CLAUDE.md`（对应 [[27-CLAUDE.md]]），可桥接既有 hooks，也能当 MCP client（对应 [[06-MCP]]）

---

## 三、怎么跑的：安装与首次配置

### 三条安装路径

| 方式 | 命令 | 说明 |
|---|---|---|
| 桌面版 | 官网下载安装包 | 自带运行时，不用装 Node；关闭窗口后台任务继续跑 |
| npx（Web UI） | `npx @deepseek-ai/dsh web` | 需 Node.js（版本要求随版本变化，旧文档写 22+，新版要求 24.9+，以本机 `dsh --help` 为准） |
| 源码 | `git clone` + `pnpm install` + `pnpm run build` + `pnpm dsh web` | 读源码/改插件用 |

### 首次启动两步

1. **填模型 Key**：Settings → Models → 粘贴 DeepSeek API Key（或任意 provider）。Key 写入 `~/.dsh/.credentials.yaml`，保存后界面不再明文显示（写一次、只读不回显）。
2. **选 Workspace**：选一个本地文件夹作为 Agent 可读写的工作区；没选之前输入框是锁住的。

---

## 四、插件能力清单（桌面版实测截图）

**内置插件配置：**

| 插件 | 作用 |
|---|---|
| 子智能体 | 设置子智能体的递归层级、数量和模型 |
| 网页搜索与获取 | 选择网页搜索/获取的提供方 |
| Agent 循环 | 控制 Agent 派发工具调用的方式（循环本体可配置） |
| 终端 | 限制每条命令最多跑多久、最多输出多少内容 |
| 自动电脑操作 | 允许智能体直接操作电脑上的应用程序（**默认需留意权限**） |

**实验性插件：** 语音输入、语音朗读、自定义插件索引、**自动授权审查**（模型对照要求预审每次工具调用，批准即跑、其余等你审批）、**变更请求与工作树**（关联 GitHub PR/GitLab MR 看 diff 和审查意见）、**连接器**（查看/安装官方连接器）。

**其它界面能力：** 左侧「自动化任务」（定时/后台任务）、Trajectory 执行轨迹（看每次工具调用、上下文注入、子 Agent 事件）、多会话并存、Creator mode 造插件。

---

## 五、命令与模式

| 命令 | 作用 |
|---|---|
| `npx @deepseek-ai/dsh web` | 启动 Web UI（`--no-open` 不自动开浏览器；`--port 8080` 传给 web app） |
| `dsh --profile headless "跑一下测试"` | 单次任务，打印最终结果后退出 |
| `dsh plugin --profile <name> add <路径/包>` | 给某个 profile 装插件 |
| `dsh --help` | 以本机安装版本为准的 CLI 帮助 |

---

## 六、实测：试用记录（2026-12-29）

- 方式：用户已安装并打开桌面版，查看了「插件」页面（内置插件 5 项 + 实验性插件 6 项），左侧有默认工作区和会话「你好，你是什么模型」。
- 观察：内置插件区可配置、实验性插件都有独立开关；「自动电脑操作」当时是开启状态，「自动授权审查」未开。
- **没有做对照实验**，无自测数据（工具调研阶段，先了解定位）。

---

## 七、同类对比

| | Claude Code | DeepSeek Harness (dsh) | WorkBuddy |
|---|---|---|---|
| 定位 | Anthropic 的编程 Agent 成品 | DeepSeek 开源的插件化 Agent 运行时 | 腾讯的办公 AI 助手成品 |
| 形态 | 终端/IDE/桌面/Web | 桌面/Web/headless/SDK/源码 | 对话助手 + 连接器市场 |
| 核心 | 内建文件/Bash/搜索 + CLAUDE.md/Skill/MCP/Hooks/子 Agent | 一切皆插件（循环/终端/子 Agent/搜索/电脑操作…） | 办公对话 + 第三方连接器（MCP+Skill / CLI+Skill） |
| 模型 | Claude | 模型无关（默认 DeepSeek，可接兼容端点） | 腾讯自家模型 |
| 扩展方式 | 配置/插件/hooks（开发者向） | UI 装/卸/对话造/改源码 | 写连接器提交审核进市场 |
| 成熟度 | 闭源、成熟 | 开源、preview、API 会变 | 闭源产品 |
| 与已学连接 | Harness + Skill + MCP + Hooks | Harness 本体开源实现 | [[14-WorkBuddy连接器]] |

补充：Codex 也是同类成品 harness（OpenAI）；社区另有 `hao-harness` 等同名近似项目，注意区分，不是 DeepSeek 官方。

---

## 八、劣势与边界

1. **preview 阶段**：官方明确说核心插件和 API 会演化，有 breaking changes；文档易过时（Node 版本要求已变过），以安装版本 README / `--help` 为准。
2. **与日常主力重叠大**：只做"Claude Code 编码 + WorkBuddy 办公"的话，dsh 几乎不增加生产力，是第三个要维护的工具。
3. **权限面大**：自动电脑操作能直接操控本机应用；「自动授权审查」把人工审批交给模型预审——对照 [[25-护栏与AI安全]] 最小权限/硬防护原则，别盲目全开。
4. **本地服务仅 loopback**：UI 只绑定 127.0.0.1，这是安全默认，也意味着不能当团队共享服务。
5. **插件生态成熟度未知**：第三方插件质量、兼容性没有官方 benchmark，用了才知道。

---

## 九、适用场景判断（对用户）

| 场景 | 值不值得 |
|---|---|
| **学习样本：读开源 harness 源码**（Agent 循环、子智能体、审批插件都是独立可读模块） | ⭐ 最有用——和 [[12-应用层Benchmark评测]] 等方法一致：用真实产品对照已学概念 |
| 换模型对比实验（模型无关，控制变量） | 有用，接 [[26-Token上下文与成本]] 模型路由/评估 |
| 本地定时/后台任务 + 桌面操作（自动电脑操作） | 小众缝隙；Claude Code `claude -p` + cron 也能做，桌面操作是唯一独特项 |
| 日常编码 / 日常办公 | ❌ 与 Claude Code / WorkBuddy 重叠，不推荐当第三件套 |

**结论：定位为"装过、了解、需要时能用"，不是日常主力。**

---

## 十、收尾 + 连接到已学

带走 4 件事：

1. harness = 模型外的驾驭装置（系统提示+工具+循环+权限+UI）；Claude Code / Codex / dsh 都是 harness。
2. dsh = DeepSeek 开源的插件化 harness，"一切皆插件"+ profile 配置组装出桌面/Web/headless/SDK 形态。
3. 它把已学概念做成产品级组装，不引入新范式，真正的新机制只有 Cordis 插件体系和 profile/DSH_HOME 配置。
4. 对日常编码+办公的人价值不在替代，而在**读源码学 harness 内部机制**。

| 已学概念 | 在 dsh 里的体现 |
|---|---|
| [[04-Function-Calling]] / [[05-Agent]] | 「Agent 循环」插件；工具调用循环本体可配置 |
| [[06-MCP]] | 可当 MCP client；连接器插件 |
| [[07-Skill]] | 插件/Creator mode；读 `CLAUDE.md`/`AGENTS.md` |
| [[10-多Agent与SubAgent]] | 「子智能体」插件（递归层级、数量、模型）；委派 Claude Code/Codex |
| [[09-LangGraph]] HITL | 「自动授权审查」：批准即跑、其余等审批 |
| [[25-护栏与AI安全]] | 最小权限/沙箱边界；终端超时与输出上限 |
| [[26-Token上下文与成本]] | 子智能体指定模型、effort；Trajectory 看上下文注入 |
| [[13-CLI]] | headless profile、`--help` 契约、CLI 自动化 |
| [[24-部署服务化]] / Python SDK | SDK 走 stdio JSON-RPC；sdk profile |

---

## 参考资料

- [DeepSeek Harness 官网](https://www.deepseek.com/en/harness/)
- [GitHub: deepseek-ai/deepseek-harness](https://github.com/deepseek-ai/deepseek-harness)
- [PyPI: deepseek-harness-sdk](https://pypi.org/project/deepseek-harness-sdk/)
- [DeepInfra 评测：Agent Loop & Plugin Architecture](https://deepinfra.com/blog/deepseek-harness-review)
- [SpringBrand: DeepSeek Harness vs Claude Code vs Codex](https://springbrand.ai/deepseek-harness)
- [dsh 命令与配置参考](https://agenticcontrolplane.com/blog/deepseek-harness-dsh-commands-reference)
- [安装走查（AuspiaAI）](https://auspia.ai/blog/how-to-install-deepseek-harness)
- [安装指南（OrcaRouter）](https://www.orcarouter.ai/blog/how-to-install-deepseek-harness)
