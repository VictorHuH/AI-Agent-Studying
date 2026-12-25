# Repository Instructions

智能巡检Agent（patrol-agent）是工业视觉巡检与告警规则编排 Agent 平台的前端：SSO 登录后使用真实后端（单轨，无连接设置/演示双轨）；登录态是硬门槛，未登录跳登录页，后端不可达时任务列表为空，首页只读案例可离线浏览。本规范适用于所有在这个仓库中工作的编码 Agent。

## 范围与阅读顺序

- `CLAUDE.md`、`AGENTS.md` 仅导入这些规则。修改工作流或边界时，在同一变更中同步更新对应章节；不要在改动中加入事件时间线、依赖版本清单或重复规则。
- 涉及 CI 流水线、发布链路时，先读 [CI.md](CI.md)；涉及依赖、命令时以 `package.json` 为准。
- 涉及业务术语用词时先读 [GLOSSARY.md](GLOSSARY.md)。

## 规划与确认规则

- 写代码前先与用户对齐需求和预期行为，不要在未澄清的请求上直接动手；需求含糊时提问而不是假设。
- 非琐碎变更先给出简短计划（涉及的模块、文件、验证方式），经用户同意后再实现。
- UI 与交互变更先探索既有模式（tokens 语义变量、相似工作台的布局），与用户确认方案后再动手；与现有界面保持一致优先于新颖布局。

## Issue 工作流与验收

本仓库的每个需求遵循以下顺序：

1. **澄清** — 复述范围与预期行为，写代码前消除歧义；非琐碎变更先出计划。
2. **建 issue** — 先创建 GitLab issue，使用 `.gitlab/issue_templates/` 下的模板（Bug修复 / 功能开发），写入验收标准。
3. **对照 issue 验收** — 汇报完成前，重读 issue 的验收标准，逐条对照实际工作区（而非打算做的事）验证。逐条给出 pass/fail 及证据（命令输出、搜索结果、测试名）。在 issue 里勾选完成项，并附实现结果段落列出提交和所有未执行的检查及原因。
4. **确认后提交** — 完成并汇报工作，经用户确认后再 commit/push。

后续决策改变 issue 的范围、表述或例外时，同步更新 issue 描述，使其与最终行为一致。

## 提交与 MR

- 用户要求「切换到 `main`」时，默认包含拉取最新远端：切到 `main` 后执行 `git pull --ff-only`，并汇报更新范围。
- 默认走功能分支：从 `main` 拉 `feat/*`、`fix/*` 提交并推送，再创建 MR 合入 `main`。
- MR 描述使用 `.gitlab/merge_request_templates/` 模板，行首 `Closes #<n>` 关联 issue。
- 仅当用户明确要求「直接提交到 `main`、不建 MR」时才直推 `main`。不要先直推 `main` 再补建 MR（同提交的源分支与 `main` 无 diff，MR 会显示 `cannot_be_merged` 且只能关闭）。
- 如果确已直推 `main`，不要再补建 MR，在 issue 里记录提交即可。

## 模块边界

> 本表只记录稳定职责与约束；新增/重命名具体文件不需要改这里，只有职责边界变化才更新。

| 位置                   | 职责与约束                                                   |
| ---------------------- | ------------------------------------------------------------ |
| `apps/web/src/App.tsx` | 视图组装层：路由、工作台页签、把 store/hook 的 action 接到组件 props；不直接持有任务状态。工作台内容区由 `ErrorBoundary` 包裹（`resetKey` 为任务 + 页签），新增页签放在其内。 |
| `apps/web/src/state/`  | 状态层（Context Provider）：`taskStore` 任务/会话、`uiStore` 视图/路由/页签、`AuthContext` SSO 登录态（调用 `packages/api`；登录态是硬门槛，未登录跳登录页，启动校验失败区分鉴权/非鉴权两类；另有平台准入闸门：用户服务 `role` 含 `75`（`hasPlatformAccess`）才置 `loggedIn`，否则停在 `forbidden` 提示页、不清 token 不跳 SSO）、 |

## 开发与验证

要求 Node >= 22.13、pnpm 11（根 `package.json` 的 `packageManager` 锁定）。在仓库根目录运行：

| 范围     | 检查                                                         |
| -------- | ------------------------------------------------------------ |
| 类型     | `pnpm typecheck`（逐包 `tsc --noEmit`）                      |
| 静态检查 | `pnpm lint`（含模块依赖方向检查；0 error 通过，既有 warning 不新增） |
| 单元测试 | `pnpm test`（逐包 vitest）                                   |
| 构建     | `pnpm build`（构建 web + ui-lab，合并输出根 `dist/`）        |

- 迭代时先跑最窄的有效检查，风险扩大时再扩展；如实汇报实际运行了什么、跳过了什么。
- `packages/domain/src/utils/` 的行为修复必须带"先失败后通过"的回归测试。
- 纯文档/文案变更可用链接检查 + `git diff --check`，并注明未运行代码测试。

## 状态与渲染规则

- 组件渲染路径中禁止 `Date.now()` / `Math.random()` 等副作用；一次性 id 生成放在事件回调或 effect 中。
- 任务与会话状态只活在 `apps/web/src/state/taskStore.tsx`；视图/路由状态只活在 `apps/web/src/state/uiStore.tsx`。组件通过 props 接收切片，不复制状态；新业务逻辑先找 `apps/web/src/hooks/` 是否已有归属，再考虑新建 hook。
- 派生数据（分组、过滤、统计）用 `useMemo` 从 props 派生，不新增平行 state。
- 跨 hook/定时器闭包调用最新函数时用 ref 镜像（先例：`useChatActions` 的 `dispatchRef`/`stopRef`）。

## UI 规则

- 主视觉：控制台冷灰蓝（面板 `#F3F5FC` / 描边 `#D8DBE6` / 正文 `#515667`），品牌主色 `--accent`（浅色 `#3569F4` / 深色 `#5D87F6`），每屏主 CTA ≤ 1 个；深色主题是冷炭底，不是纯黑。
- 新增颜色/阴影/圆角必须走 `packages/ui/src/styles/tokens.css` 语义变量，且浅色/深色两套同步（`tokens.test.ts` 会校验，违反会挂 CI）。
- 目标可视区是 **1280×920**：新增布局先在该尺寸下核对不出现横向滚动、页签/按钮不被推出可视区；工作台宽度按视口钳制（`uiStore.tsx` 的 `workspaceWidthCap` / `fitWorkspaceWidth`，会话列优先保 420px），新增页签要保证「首页 + 7 个页签」在 1280 下可一次显示。
- 产品文案为简体中文，英文术语（Workflow / VLM / ROI / Agent）保持原样。
- 描述文案默认省略，不复述标题/按钮动作；只对非显而易见的约束、后果或下一步写帮助文本，每个事实只出现一次。

## 变更与交付规则

- 保持变更聚焦；复用既有模式与组件，能力已存在时不建平行实现；新建 store/组件/工具函数前先说明既有方案为何不适用。
- 一个任务只关注一件事：无关变更（功能修复夹带重构、样式夹带结构调整）拆成独立提交。
- 删除整个功能前必须先向用户确认范围：永久删除（代码、测试、文档、i18n 全清）还是临时隐藏（保留实现、统一收口入口、加 `// TODO: Re-enable in vX.X`）。
- 提交遵循原子 conventional commits（`feat` / `fix` / `docs` / `refactor` / `chore`）。
- 新增或变更功能时同步更新对应文档（README、CI.md）；文档必须与实现行为一致。
- main 是保护分支，不允许 force push；改完已推送的提交只能追加新提交。

## CI 与发布

- 流水线只有 test 阶段（typecheck / lint / unit-test 并行）；发布（zip 归档、Docker 镜像推送）已从 CI 移除，镜像改为手工构建。详见 [CI.md](CI.md)。
- Runner 由项目变量 `RUNNER_TAG`（默认 `patrol-agent`）选择。

## Agent skills

### Issue tracker

Issue 在本仓库的 GitLab 项目里，使用 `.gitlab/issue_templates/` 模板。

### 分诊标签

Issue 模板尾部固定 `/label ~needs-triage ~bug` 或 `~needs-triage ~feature`；如需扩展标签体系，先在本文件登记再使用。

### Domain docs

单上下文布局：根 `GLOSSARY.md` + `docs/adr/`。详见 `docs/agents/domain.md`。