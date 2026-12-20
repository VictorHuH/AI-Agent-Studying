# Multica 工程解读

> 面向二次开发的架构地图。读完应能回答三个问题：系统由哪些部分组成、一条任务如何跑完、改动应该落在哪里。
>
> 基于 `dev` 分支（上游 v0.7.x）整理。

---

## 0. 一句话定位

Multica **不是一个 Agent 框架，而是一个让 Agent 和人在同一个工作区里协作的产品系统**。

工程重心不在「如何调用大模型」，而在：

- 任务从哪里来、该不该派、派给谁；
- Agent 跑在哪台机器、用什么 CLI、如何准备执行环境；
- 执行过程如何流式回传、如何取消、如何中途插话；
- 结果如何进入看板、通知、审计和计费。

Agent CLI 本身只是被驱动的外部进程。

---

## 1. 仓库全景

pnpm workspace + Turborepo 的 monorepo：

```
my-platform/
├─ apps/
│  ├─ web        Next.js 16 App Router       Web 端
│  ├─ desktop    Electron（复用 views）      桌面端，同时托管本机 daemon
│  ├─ mobile     Expo / RN（独立实现）       移动端，不共用 views
│  ├─ docs       Fumadocs 文档站
│  └─ ui-lab     组件实验室
├─ packages/
│  ├─ core       无头逻辑：API client、Query hooks、WS、Zustand、schema
│  ├─ ui         纯 UI 原语（shadcn / Base UI）
│  ├─ views      Web/Desktop 共用的页面与业务组件
│  └─ plugin-sdk 插件协议
└─ server/       Go 后端 + CLI + daemon
```

依赖方向是硬约束：

```
apps/web ─┐
          ├─> packages/views ─> packages/core
apps/desktop ┘                 └> packages/ui
```

- `packages/views/` 里不许出现 `next/*` 或 `react-router-dom`；
- `packages/ui/` 不许有业务逻辑，也不许依赖 `@multica/core`；
- 平台能力（路由、存储、Electron API）通过 adapter 注入。

**这套设计的价值**：同一套业务页面，Web 用 Next 路由、Desktop 用内存路由，靠 `NavigationAdapter` / `StorageAdapter` 抹平差异。代价是抽象层多，收益是新增页面只写一份。

---

## 2. 后端：一个 Go 单体，按领域切得很细

启动链：

- `server/cmd/server/main.go`：组装依赖（DB pool、Redis、events、realtime、scheduler、integrations）；
- `server/cmd/server/router.go`：注册路由。

技术栈：Chi + pgx + sqlc + gorilla/websocket。没有 ORM，也没有依赖注入框架。

分层很朴素：

| 层 | 位置 | 职责 |
|---|---|---|
| handler | `server/internal/handler/`（100+ 文件） | HTTP 入参、鉴权、序列化 |
| service | `server/internal/service/` | 业务规则、任务准入、事务 |
| query | `server/pkg/db/queries/`（60+ `.sql`） | sqlc 生成 |
| domain | `server/internal/*` | daemon、scheduler、realtime、auth、skill… |

### 数据层规矩（重要）

见 `AGENTS.md`：

- **不用数据库外键、不用级联删除**，关系在应用层校验；
- 所有索引必须 `CREATE INDEX CONCURRENTLY`，且每个并发索引单独一个迁移文件；
- 条件跳过的迁移也要记录，后续 DDL 必须幂等。

迁移已有 **594 个版本号 / 1238 个 up+down 文件**（`server/migrations/`）。

这不是「设计漂亮」，而是长期线上演进后的形态：为了不停机迁移、为了多租户删除可控，放弃了外键带来的完整性便利。**二次开发时不要随手加外键或普通 `CREATE INDEX`，会破坏自托管升级路径。**

---

## 3. 领域模型：一切围绕 workspace

骨架见 `server/migrations/001_init.up.sql`：

```
user ── member ── workspace
                    ├─ agent            「AI 同事」
                    ├─ runtime          agent 跑在哪台机器 / 哪个 CLI
                    ├─ issue ── comment / label / project / dependency
                    ├─ agent_task_queue 整个系统的核心表
                    ├─ skill / squad / autopilot / inbox / channel
                    └─ activity_log
```

两个关键设计：

1. **多租户贯穿全局**：几乎所有查询都带 `workspace_id`；请求头 `X-Workspace-ID` 选工作区，成员关系做准入。
2. **指派者是多态的**：`assignee_type`（`member` | `agent`）+ `assignee_id`。人和 Agent 在数据模型里平级——「Agent 也是队友」落在 schema 上。

---

## 4. 核心链路：一条任务如何跑完

这是理解整个工程的主线：

```
用户在 issue 上指派 Agent / 评论 @Agent
        │
        ▼
service 层做准入判断（权限、配额、运行时是否在线）
        │  产生 dispatch.ReasonCode
        ▼
写入 agent_task_queue (status = queued)
        │
        ▼
daemon 通过 WebSocket 保持连接、心跳、注册 runtime
        │  POST /api/daemon/tasks/claim（批量抢占）
        ▼
status = dispatched → daemon 准备执行环境
        │  （repo cache / worktree / skill bundle / MCP / prompt 文件）
        ▼
POST /tasks/{id}/start → status = running
        │
        ▼
agent.Backend.Execute() 拉起厂商 CLI（Claude Code / Codex / Cursor…）
        │  流式解析 stdout、进度、token 用量、取消、补充消息
        ▼
POST /complete 或 /fail
        │
        ▼
写 comment / activity / inbox，发 WebSocket 事件
        │
        ▼
Web / Desktop / Mobile 收到事件 → invalidate TanStack Query
```

对应代码：

| 关注点 | 位置 |
|---|---|
| 实时事件与任务状态 | `server/pkg/protocol/events.go` |
| 任务与 daemon 端点 | `server/cmd/server/router.go`（`/api/daemon` 段） |
| daemon 主循环 | `server/internal/daemon/daemon.go` |
| 跨厂商适配 | `server/pkg/agent/`（统一 `Backend` 接口，20+ backend） |
| 准入理由枚举 | `server/internal/dispatch/reason.go` |
| 定时任务 | `server/internal/scheduler/` |

几个值得注意的工程细节：

- **daemon 不是服务端的一部分**，是本机进程。桌面端在 `apps/desktop/src/main/daemon-manager.ts` 里用 `multica daemon start` 拉起并托管它，所以「装桌面端 = 这台机器成为运行时」。
- **任务状态不止 queued/running**：还有 `waiting_local_directory`、prepare lease、stale-dispatched 回收、批量 claim 部分失败等。调度核心的复杂度几乎都在这。
- **补充消息（supplement）**：Agent 运行时人可以插话，消息进入当前 turn。这需要各厂商 CLI 的差异化支持。
- **准入失败要可解释**：`dispatch.ReasonCode` 是稳定、可本地化的 code，不从错误字符串反推，也不泄露私有 Agent 是否存在。

---

## 5. 实时层与前端状态

- 服务端用 WebSocket 推送细粒度事件（`issue:*`、`task:*`、`inbox:*`…）；
- 多副本部署时通过 Redis stream relay 转发；
- 前端状态有明确分工：

| 状态类型 | 归属 |
|---|---|
| 服务端数据（issue、task、member…） | TanStack Query |
| 客户端状态（筛选、草稿、弹窗、布局） | Zustand |

- WS 事件只做两件事：**patch 或 invalidate Query cache**，绝不把服务端 payload 塞进 Zustand。

这套规则写在 `AGENTS.md` 里，而且和代码一致——说明它确实被当作约束在执行。

---

## 6. 周边子系统

| 子系统 | 作用 |
|---|---|
| autopilot | cron / webhook 驱动的自动化，由 scheduler + `sys_cron_executions` 支撑 |
| channel | Slack、飞书/Lark、钉钉、企业微信、Telegram 接入 |
| skill / squad | 技能复用、人和 Agent 混编小队 |
| plugin-sdk | 第三方插件在自己的 iframe 里调 Action API |
| usage / billing / entitlement / seat capacity | 计费、配额、席位 |
| self-host | Docker Compose / Helm，匿名部署快照可用 `DO_NOT_TRACK=1` 关闭 |

---

## 7. 工程质量

- 测试与实现同目录；Go 侧有 DB fixture（`server/internal/testutil`）；E2E 在 `e2e/`；
- `make check` = typecheck + TS tests + Go tests + Playwright；
- `make up / status / down` 管理本地环境；worktree 有独立数据库和端口；
- sqlc 生成、knip 死代码检查、UI 半径/导出检查等脚本化。

代价：**读代码门槛高**。100+ handler、594 个迁移、20+ Agent backend，任何全局理解都要靠文档和切片阅读，不能靠通读。

---

## 8. 关键设计取舍（适合对外讲的部分）

| 取舍 | 选择 | 原因 | 代价 |
|---|---|---|---|
| 数据完整性 | 应用层校验，不用外键 | 多租户删除可控、迁移不停机 | 依赖调用方自觉，需要测试兜底 |
| 前端复用 | views + adapter | Web/Desktop 共享业务页面 | 抽象层多，调试链路长 |
| 运行时 | 本机 daemon + 厂商 CLI | 代码不出门，不绑定厂商 | 受本机环境影响，版本/进程管理复杂 |
| 任务调度 | DB 队列 + 抢占 + 租约 | 简单、可恢复、多副本可用 | 状态机复杂，边界条件多 |
| 状态管理 | Query + Zustand 严格分工 | 避免两份服务端状态 | 需要团队纪律 |
| 失败表达 | ReasonCode 枚举 | 客户端可本地化、可解释 | 每加一种失败要同步协议 |

---

