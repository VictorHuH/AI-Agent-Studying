# grill-me / grilling（工程实践调研）

> 2026-12-13 调研完成。**非学习路线节点，是工作中实测的工具调研**，归入「工程实践补充」。
> 衔接 [[07-Skill]] / [[03-Prompt-Engineering]]：grill-me 本身是 Skill 机制的典型样本——一行指令转发 + 声明式禁用自动触发 + 靠 Prompt 约束行为；它不改代码，只改"决策是否显性"。
> 关键词：grilling / 设计树 / 前沿 frontier / 轮 round / 事实与决策分权 / Matt Pocock

---

## 核心认知

> **它不是产品、不是代码，是一段会被加载进上下文的 Skill 指令文本；用"成轮提问"把模糊想法逼成一组显式决策，直到前沿清空、双方确认。**

一句话定位（治什么病）：**治 AI"替你做假设"的病**——你说个方向，它给你一份看起来完整、其实每处空白都是它替你猜的方案；grill-me 把这些隐藏假设一条条摆到桌面上，由**你**来拍板。

---

## 一、问题：AI Agent 的"替你做假设"病

| 症状 | 现场 |
|---|---|
| 方案看似完整 | 需求一句话进去，设计文档/计划直接出来，看不出哪里是它替你做的决定 |
| 假设被固化 | 计划一生成就自动执行，没被拍板的决策（失败怎么办、给谁看、重复了怎么处理）被写进代码 |
| 自信掩盖空白 | 越是不确定的地方，措辞越肯定；你不追问就永远发现不了 |

**根因**：LLM 的本能是补全空白并自信表达；对话里"我假设了 X"不会自动浮出水面。  
**本质**：缺的不是信息，是**决策显性化**的流程。 🎯 **没被说出来的决策，等于被模型替你做了。**

---

## 二、原理：设计树、前沿、轮

### 1. 设计树（design tree）

把要讨论的事建模成一棵树：每个**决策**下面挂着依赖它的子决策。

```
做团队日报
├─ 数据从哪来
├─ 给谁看
├─ 失败怎么办
│  ├─ 重试还是告警
│  └─ 补发会不会重复
└─ 什么时候算成功
```

### 2. 前沿（frontier）

树上**前置条件已经全部落定**的那些决策——即"现在不问、就只能靠猜"的问题集合。  
前沿是"这一轮能问的全部"，不是"这一轮想问的全部"。

**硬不变量**：同一轮里任何回答，都不可能让同轮另一个问题作废。  
判断标准不是"是不是同一主题"，而是"B 的答案会不会因为刚才答了 A 而改变"。会 → B 下沉到下一轮。

### 3. 轮（round）

一次性问完整个前沿，每题**编号 + 标题 + 正文 + `➡️` 推荐答案**，然后停下等你答。你按编号回：`1 同意，2 选 B，3 我不知道`。答完，前沿向外推进，重新计算下一轮。

为什么批量问：省掉来回引用问题的成本。**13 个问题通常 3 轮问完，而不是问 13 次。**

### 4. 事实 vs 决策（分权）

- **事实** = 技能的活：能查的（文件、代码、环境）它派 subagent 去查，**不许问你**。
- **决策** = 你的活：每个取舍都必须摆给你，**必须等你答**。
- 违反这条（自问自答）= 这次 run 是坏的，产出只是"agent 的意见"。

### 5. 结束条件

前沿清空 **且** 你说"共识达成"——它才准往下走。**"问完了"不等于"可以动手了"。**

---

## 三、怎么跑的：Skill 机制

### 1. 物理形态

`grill-me` 就是一个文件夹里的 `SKILL.md`：

```markdown
---
name: grill-me
description: A relentless interview to sharpen a plan or design.
disable-model-invocation: true
---

Call the Skill tool with "grilling".
```

- **frontmatter** 是元数据：`description` 是给模型看的"招牌"，`disable-model-invocation: true` 表示**只有用户能触发**，模型不会自己想起来用。
- **正文**只有一行转发——真正的逻辑全在 `grilling` 的 SKILL.md 里。

### 2. 家族结构

| 技能 | 角色 | 状态 |
|---|---|---|
| `grilling` | **引擎/原语**：定义设计树、前沿、轮的全部方法 | 唯一可被模型自动调用的（`triage`/`wayfinder` 等内部也用它） |
| `grill-me` | 用户入口，正文一行"调用 grilling" | 无状态：不读代码、不写文件、任何话题 |
| `grill-with-docs` | 带仓库入口，正文"调用 grilling + domain-modeling" | 有状态：读代码，写 `GLOSSARY.md` + ADR |
| `wayfinder` | 范围太大一个会话装不下时，先画决策地图，再逐块 grilling | 多会话 |

### 3. 有状态那条：grill-with-docs 写什么

| 产物 | 触发条件 | 落点 |
|---|---|---|
| 术语 | **某个词谈定的一瞬间就写**（不是收尾批量写） | 仓库根 `GLOSSARY.md`（多上下文仓库按 `GLOSSARY-MAP.md` 分目录） |
| ADR | 决策**同时**满足三门槛：难以撤销 + 没有背景会显得意外 + 真实取舍 | `docs/adr/` |
| 其余所有决策 | 不写 | 只存在于对话上下文 |

大多数会话 **ADR 为 0 或很少**，这是设计如此；术语表才是主产物。`GLOSSARY.md` 不是规格，要规格得同一会话接 `to-spec`。

🔗 **呼应 [[07-Skill]]**：这正是 Skill 的渐进式披露——L0 description 常驻、L1 正文触发后加载、L2 references 按需；只不过这里 L1 是"一行转发"，把真正的 L1 内容放在另一个 Skill 里复用。

---

## 四、命令与模式

### 安装

```bash
# 在 Claude Code 中
/plugin marketplace update claude-plugins-official
/plugin install mattpocock-skills@claude-plugins-official
```

安装后斜杠命令带插件前缀：`/mattpocock-skills:grill-me`、`/mattpocock-skills:grilling`、`/mattpocock-skills:grill-with-docs`。  
**坑**：`grill-me` 单独装不工作——它依赖 `grilling`；`grill-with-docs` 还依赖 `domain-modeling`。装整套最省事。

### 下游链（全是手动触发）

```
grill-me / grill-with-docs → to-spec → to-tickets → implement → code-review → retro
```

`to-spec`、`to-tickets`、`implement` 的 frontmatter 都是 `disable-model-invocation: true`——因为都有外部副作用（发 issue、建工单、改代码），模型不能"觉得差不多了"就自己触发。**必须同一会话连续调**：`to-spec` 的正文明确"不要访谈，只综合已有讨论"，靠的就是当前上下文。

### 可配置项（写进 CLAUDE.md）

```text
When grilling, ask one question at a time.
```
（改回一次一问；阅读慢、非母语用户常用）

```text
未经我确认，不得开始实现。
```
（弱模型常跳过 confirmation gate）

### 与 superpowers 的定位对照

| | superpowers `brainstorming` | mattpocock `grilling` |
|---|---|---|
| 提问方式 | **一次一问**，开放式，让人用自己的话描述 | **一轮一批**，编号 + 每题推荐答案 |
| 目标 | 搞清"你到底想要什么、为什么"（问题还没成形） | 决策空间已知，穷尽取舍、消隐含假设 |
| 产物 | 设计文档 → `writing-plans` | 共识（可选 `to-spec`） |
| 结束 | 设计确认 | 前沿清空 + 用户确认 |
| 触发 | 模型自动（superpowers 全部技能可自动调用 + SessionStart hook 注入"必须先调用技能"） | 手动（38 个技能里 26 个 `disable-model-invocation`） |

**串行三道门，不是二选一**：

```
brainstorming（定义问题）→ grill-me（拍板决策）→ writing-plans（拆任务）→ 自动执行
```

superpowers 的设计文档回答"为什么、要什么"，不负责穷尽"接口挂了怎么补、通知发给谁"；而这些决策一旦进了 plan 就会被自动执行固化。grill-me 补的正是这段缝。

---

## 五、实测：2026-12-13 的真实会话

**场景**：团队日报失败处理（每天 8 点生成，接口挂掉就整天没日报，10 人小团队）。

**第 1 轮输出**：5 个前沿问题，互不依赖——

| 题 | 主题 | 它给的推荐 |
|---|---|---|
| Q1 | 运行/投递链路（WorkBuddy 定时任务 vs 自建服务） | 按 WorkBuddy 形态假设，要求用户在 Q1 纠正 |
| Q2 | 什么算失败：L1 全失败 / L2 部分缺失 / L3 投递失败 / L4 静默劣质 | 四类都算，用"输出契约"判定（最少条数/必填字段/日期当天/链接可解析） |
| Q3 | 日报保质期（几点后补没意义） | 12:00 硬窗口；18:00 后只记录事故+通知"今日无日报" |
| Q4 | 通知分层（谁、在哪、几次） | 负责人告警层 + 团队结果层；一次事故最多 3 条消息 |
| Q5 | 重复补发 vs 漏发 | 生成可重跑、投递必须幂等：按「日期+渠道+接收范围」建账本，先查账再发 |

**行为观察（正常工作信号）**：

- 它**先查了本地 `News/` 目录**，发现只有 WorkBuddy 日报、没有团队日报实现 → 明确标注"按常见形态假设，你在 Q1 里纠正"——**事实自己查，推断亮出来**。
- 5 题同轮，但互不构成因果依赖 → 符合前沿定义。
- 推荐答案具体度很高（L1–L4 分类、输出契约、硬窗口、幂等账本），不是空泛话术。
- 答完后等下一轮，没有擅自开始写代码。

**学习场景的第二个实测**：用它来比较 superpowers 与 mattpocock 两套技能。grilling 把"对比"从一个开放问题收敛成三个决策（插入位置 / 触发门槛 / 下游归属），最终落成规则写进全局 CLAUDE.md。**这正是它擅长的：问题已经成形，缺的是拍板。**

> 无官方 benchmark（这是流程类工具，没有标准数据集可测）；实测建议看"行为证据"：是否分轮、是否带推荐、是否查事实、是否停在你确认之前。

---

## 六、劣势与边界

| 边界 | 说明 / 处理 |
|---|---|
| **无状态，不产文件** | 关掉会话只剩你的记忆；要落地就在同一会话接 `to-spec`，或当场要求整理成 Markdown |
| **前沿靠判断，不靠计算** | 它可能把两个实际有依赖的问题放进同一轮；发现后直接指出，下一轮重开该分支 |
| **弱模型会跳 gate** | 问几句就开始写代码。CLAUDE.md 加"未经确认不得实现" |
| **技能点名技能不保证加载** | `grill-with-docs` 要点两个，翻车率最高。信号：**所有问题一口气来、没有 `➡️`**；处理：直接问"你加载 grilling 和 domain-modeling 了吗" |
| **不适合"需求未成形"** | 连问题是什么都没定，前沿根本不存在 → 先用 brainstorming |
| **不适合"不可拷问"问题** | 页面长什么样、交互手感如何——谈不出来，只能 prototype：做一版弃用的，看一眼，一句话回答 |
| **不适合范围过大** | 会问出两百个问题，并滑进上下文塞满的"变笨区" → 先拆小，或 wayfinder |
| **题量无上限是故意的** | 用自然语言收口（"收敛一下，剩余按现状接受"），不设机械上限 |

🎯 **判据**：*"如果我现在只有一张白纸，不能看任何东西，能把这个答案想清楚吗？"* 能 → grilling；不能 → prototype，回来再答。

---

## 七、类似工具对比

| 工具 | 定位 | 与本工具差异 |
|---|---|---|
| superpowers `brainstorming` | 一次一问，探测需求 | 解决"不知道要什么"；grilling 解决"知道要什么、决策没定" |
| plan mode | 让 agent 产出实现计划 | 会催模型"快点给计划"；grilling 要它**继续问**，所以用时要关掉 plan mode |
| `prototype`（同家族） | 做弃用版回答视觉/手感问题 | grilling 的互补面：谈不了的问题交给它 |
| `to-questionnaire`（同家族） | 把问题整理成问卷去问**别人** | 决策在别人脑子里时用；grilling 决策在你脑子里 |
| `wayfinder`（同家族） | 多会话的大工程决策地图 | 单会话装不下时先用它，地图里每块再 grilling |
| `domain-modeling`（同家族） | 领域术语表 + ADR | `grill-with-docs` 的写文件那一半 |

---

## 八、收尾 + 连接到已学

**带走 5 件事**：

1. grill-me 是**一段 Skill 指令**，不是程序；grill-me 转发 grilling，逻辑在后者。
2. 核心三词：**设计树（决策的依赖结构）/ 前沿（现在能问的）/ 轮（一次问完前沿）**。
3. **事实归它，决策归你**；违反分权 = 这次 run 坏了。
4. 结束靠**你确认**，不靠它问完。
5. 它在流程里的位置：**brainstorming 之后、writing-plans 之前**，只在"多决策 / 高代价 / 不可逆或对外"时插入。

| 已学概念 | 在 grill-me 里的体现 |
|---|---|
| [[07-Skill]] | SKILL.md + frontmatter；description 触发；渐进式披露；手动触发（`disable-model-invocation`）；技能转发技能 |
| [[03-Prompt-Engineering]] | 整套访谈规则就是一份 Prompt：角色（拷问者）、格式约束（❓/➡️）、Rule（事实 vs 决策、结束 gate） |
| [[05-Agent]] | 上下文即状态；subagent 查事实；"自问自答"是 Agent 越权 |
| [[08-LangChain]] / [[09-LangGraph]] | 与 superpowers 的 `writing-plans`/`executing-plans` 串成链；grilling 是链上的"决策节点" |
| [[11-Ponytail]] | 同属"用 Prompt/hook 约束 Agent 行为"的工程层；Ponytail 管代码膨胀，grilling 管决策膨胀 |
| [[13-CLI]] | 安装与调用都走插件/斜杠命令；所有下游步骤手动触发，因为都有外部副作用 |

**价值定位**：没引入新范式，是已学 Skill（07 站）+ Prompt Rule（03 站）+ Agent 上下文管理（05 站）的产品级组装；唯一增量是**把"决策显性化"做成可重复的流程**。归工程实践，非学习路线。

---

## 参考资料

- 仓库：<https://github.com/mattpocock/skills>（v1.3.1；`skills/productivity/grill-me`、`grilling`；`skills/engineering/grill-with-docs`）
- 官方说明：<https://aihero.dev/skills-grill-me> / <https://aihero.dev/skills-grilling> / <https://aihero.dev/skills-grill-with-docs>
- 相关：superpowers 插件（`brainstorming`、`writing-plans`、`executing-plans`）
