# 图语 · AI 电商内容工作台 可上线方案 v1.0

> 适用对象：本仓库（`apps/web` Next.js 15 + `apps/api` FastAPI）的后续开发与验收。
> 阅读方式：每节都分「现状（真实代码）」与「目标设计」，没写"现状"的就是还没做。

## 目录

| 章节 | 内容 |
|---|---|
| 第 0 部分 | 现状基线：已跑通能力、五处硬差距、技术栈调整理由、术语 |
| Part A（用户端） | A1 定位 · A2 信息架构 · A3 九个页面逐项 · A4 两条主流程 · A5 状态机 · A6 组件 · A7 接口 · A8 数据表 · A9 优先级 · A10 验收 |
| Part B（管理后台） | B1 定位 · B2 角色权限 · B3 菜单 · B4 十五个页面 · B5 任务排障 · B6 钱包退款 · B7 模型配置 · B8 模板提示词 · B9 内容合规 · B10 看板 · B11 告警 · B12 数据表 · B13 接口 · B14 优先级 · B15 验收 |
| Part C（落地） | C1 五个迭代 · C2 需要改动的文件 · C3 风险与对策 |

---

# 第 0 部分 现状基线（先对齐，不然方案落不了地）

## 0.1 已跑通的能力

| 能力 | 代码位置 | 现状 | 判断 |
|---|---|---|---|
| 账号 / 会话 | `app/api/routes/auth.py`、`app/services/auth_service.py` | 账号+密码+图形验证码，HttpOnly 不透明 token，已有 `role` 字段（user/admin） | ✅ 可直接复用 |
| 钱包 | `app/models/billing.py` `credit_accounts` | 只有 `balance` 一个余额字段 | ⚠️ 没有"冻结/可用"区分 |
| 流水 | `credit_ledger` | delta + reason + `idempotency_key` 唯一约束 | ✅ 幂等基础已有 |
| 下单 | `orders` + `POST /orders/{id}/mock-payment` | 三档套餐（4.99/19.99/49.99 元 = 100/500/1500 点），模拟支付 | ⚠️ 无真实支付、无对账 |
| 详情页生成 | `app/workflows/product_page/` | 10 点；视觉模型读图 → LLM 出结构化 JSON → 模板渲染 HTML → 导出单文件 | ✅ 已符合"不整页生图" |
| 数字人口播 | `app/services/job_service.py` | 20 点；`DIGITAL_HUMAN_PROVIDER=mock`，输出是占位视频，**不是真口型** | ❌ 真实能力未接入 |
| 异步执行 | `TASK_RUN_INLINE=true`，进程内 BackgroundTasks | 重启丢任务、无重试、无并发上限 | ❌ 必须换队列 |
| 幂等 | `ai_jobs(user_id, request_key)` 唯一索引 | 重复提交返回同一条任务 | ✅ 可沿用，需补 header 级幂等 |
| 管理端 | `/admin` 仅 4 个只读 JSON 列表（users/orders/ledger/jobs） | 无角色、无审计、无任何写操作 | ❌ 等于没有后台 |
| 素材 | `POST /uploads/images`、`/uploads/sources` 落本地磁盘 | 无合规校验、无过期清理、无签名 URL | ⚠️ 需换对象存储 |
| 前端页面 | `/dashboard /products /avatar /credits /billing /profile` | 可用，但任务列表与详情揉在创作页里 | ⚠️ 需拆出任务中心 |

## 0.2 与本方案的五处硬差距

1. **计费模型**：现在是"提交即扣、失败原额退"。要求是"预扣（冻结）→ 成功结算（多退少补）→ 失败退款"，钱包要能同时表达"可用"和"冻结"。
2. **状态机**：现在只有 `queued / processing / succeeded / failed` 四态，要求 11 态，且每个状态要能回答"能不能取消、会不会扣钱、能不能重试"。
3. **异步执行**：进程内跑模型 → 必须 Redis 队列 + 独立 worker + 幂等消费 + 并发上限。
4. **管理端**：只读列表 → 角色权限、任务排查时间线、退款审批、模型开关、审计日志。
5. **存储**：本地磁盘 → 对象存储 + 预签名直传 + 生命周期清理。

## 0.3 技术栈调整与理由

| 假设 | 是否调整 | 理由（直说） | 影响面 |
|---|---|---|---|
| PostgreSQL | **保留，且必须真正切过去** | 当前开发库是 SQLite。SQLite 会**静默忽略** `SELECT ... FOR UPDATE`（`billing_service.py` 里用了它），并发下两个请求同时读到 1000 点能各扣 1000，直接超扣。收款功能不能跑在 SQLite 上。 | `DATABASE_URL`、迁移脚本、`with_for_update` 生效 |
| Redis 队列 | **必须加** | 现在 `TASK_RUN_INLINE=true`，模型调用跑在 web 进程里：重启即丢、没有重试、没有并发上限、一个慢任务拖死接口。用 RQ 或 Celery + Redis，worker 单独进程部署。 | 新增 worker 服务、任务投递与消费、心跳 |
| 对象存储 | **必须加** | 本地磁盘无法多实例、不能发临时直传链接、用户视频（几十 MB）过 web 进程很浪费。用 S3 或自建 MinIO，浏览器预签名直传。 | 上传接口、导出接口、素材清理任务 |
| Next.js App Router | 保留 | 现有双端（3000/3001）按端口分面的方案可用，继续沿用。 | — |
| 状态查询方式 | 轮询（2s，指数退避到 10s） | MVP 不上 WebSocket：轮询实现成本低、断线自恢复、CDN/代理友好。任务平均 30–90 秒，轮询完全够。 | 前端 `useTaskPolling` |
| 任务表 | **拆表** | `ai_jobs` 一张表既存任务又存进度又存结果，管理端排查时拿不到素材、供应商调用、事件时间线。拆 `tasks / task_assets / task_results / task_events / provider_calls`。 | 迁移 + 兼容旧数据 |

## 0.4 术语（给非技术同事的大白话注解）

- **预扣（freeze / hold）**：先把你账上的点数额度"冻住"，不让你花超，但还不是最终扣款。
- **结算（settle）**：任务成了，按实际用量把冻结的额度正式扣掉，多冻的退回可用余额。
- **幂等键（idempotency key）**：同一个操作的唯一编号。网络抖动导致重复提交时，账上只生效一次。
- **provider_task_id**：外部模型厂商那边这条任务的编号，排查"到底谁挂了"必须靠它。
- **结构化渲染（template render）**：价格、规格、卖点用小字排版进模板，而不是让生图模型"画"出一整页——生图模型会写错价格、写错品牌名。
- **失败分类（failure class）**：把失败拆成"素材问题 / 模型问题 / 排队问题 / 积分问题"，因为四种的处置方式完全不同（改素材 / 重试 / 等 / 充值）。

---

# Part A 普通用户端

## A1 页面定位

### A1.1 核心价值
让一个不懂 AI 的电商运营，**从"有一张商品图或一段口播"到"有一份能直接发出去的成品"，全程不超过 3 次点击、不需要看任何参数**。用户买的是"结果"，不是"模型"。

### A1.2 第一次进入应该先做什么
按这个顺序，且**只给一个主行动**：

1. 余额为 0 的新账号：首页唯一主按钮是「领取演示点数 →」（现有 `credits` 页的演示额度逻辑复用），副按钮「先看一个成品示例」。
2. 有余额：主按钮「上传商品图，生成详情页 · 10 点」，次按钮「做一条口播视频 · 20 点」。
3. 已有历史任务：首屏顶部换成「继续上次的任务」，把未完成任务钉在最上面。
4. 不做的事：不做引导轮播、不做功能高亮气泡、不做"欢迎来到 XX"弹窗。

### A1.3 MVP 最应该避免的复杂功能

| 诱惑功能 | 为什么 MVP 不做 | 替代做法 |
|---|---|---|
| 模型/参数选择面板（步数、风格强度、采样器） | 目标用户不懂，选了只会制造"是我选错了吗"的甩锅空间 | 由后台 `model_configs` 路由，用户只选模板 |
| 自由 Prompt 输入框 | 用户写不出好 prompt，写坏了还要算他的错 | 只给"补充文字/卖点"这类业务字段 |
| 多图批量生成、批量导出 | 队列与计费复杂度翻倍，MVP 收益低 | 单任务串行，P1 再上批量 |
| 在线可视化编辑器（拖拽改排版） | 等于重做一个 Canva | 提供"换模板 + 局部重做 + 改文案"三件事 |
| 团队/子账号/共享链接权限 | 权限模型会拖垮整个后台设计 | 单账号，P2 再做团队 |
| 数字人"自定义形象训练" | 训练周期长、人脸合规重、失败率高 | 只支持"上传一段现有真人视频做口型替换" |
| 会员等级/优惠券/裂变 | 与"快速出结果"无关 | 只做套餐充值 |
| 实时流式视频预览 | 视频类模型没有真正流式输出 | 出片后播放器预览 |

---

## A2 信息架构

### A2.1 模块地图（左栏导航，四组）

```
工作台
  └ 总览            /dashboard              现有，需改造空状态
创作
  ├ 商品详情页       /products               现有，改造成"新建 + 我的详情页"
  └ 数字人口播       /avatar                 现有，改造成"新建 + 我的视频"
任务
  ├ 全部任务         /tasks                  新增（统一任务中心）
  └ 任务详情         /tasks/[id]             新增
资产
  ├ 素材库           /assets                 新增
  └ 作品库           /works                  新增（详情页 + 视频统一入口）
账户
  ├ 钱包与账单       /billing                现有
  ├ 点数明细         /credits                现有，与 billing 合并为 tab
  └ 个人资料         /profile                现有
帮助
  └ 帮助与反馈       /help                   新增
```

导航原则：
- 一屏最多 5 个一级项，超过就分组（现在 6 个已经是上限）。
- 每一项下面给 12px 灰色说明（"详情页：图 → 可发的商品页"），降低理解成本。
- **不出现任何供应商/模型名字**（GPU、Qwen、DeepSeek、Seedance 一律不进用户端）。

### A2.2 路由与现状对照

| 页面 | 路由 | 现状 | 动作 |
|---|---|---|---|
| 工作台 | `/dashboard` | 已有 | 改造：接真实任务状态、加失败卡片 |
| 新建详情页 | `/products` | 已有一页搞定上传+识别+生成 | 拆成"新建 / 我的"两个 tab |
| 新建数字人 | `/avatar` | 已有 | 同上 + 授权确认 |
| 任务列表 | `/tasks` | 无（揉在创作页里） | 新建 |
| 任务详情 | `/tasks/[id]` | 无（只有进度条） | 新建 |
| 素材库 | `/assets` | 无 | 新建 |
| 作品库 | `/works` | 部分（product pages 列表） | 新建，收拢两类产物 |
| 钱包账单 | `/billing`、`/credits` | 已有 | 合并为「余额 / 明细 / 充值」三 tab |
| 帮助 | `/help` | 无 | 新建静态页 + 反馈表单 |

---

## A3 每个页面的详细功能

> 统一按 12 项说明：目标 / 入口 / 用户操作 / 系统动作 / 必要字段 / 可编辑字段 / 必填校验 / 状态变化 / 失败处理 / 权限 / 扣费 / 重试退款复制。

### A3.1 工作台 `/dashboard`

1. **目标**：让用户在 3 秒内知道"钱够不够、上次的活干完没、下一步点哪个"。
2. **入口**：登录后默认落地页；左上 Logo 点击回此页。
3. **用户操作**：点主行动按钮；点未完成任务卡片（跳任务详情）；点失败卡片（跳失败原因）。
4. **系统动作**：并行拉 `GET /wallet`、`GET /tasks?status=active&limit=3`、`GET /tasks?status=failed&limit=1`、`GET /works?limit=3`；任一失败不整页报错，该模块显示"加载失败，点击重试"。
5. **必要字段**：可用点数、冻结点数、进行中任务数、最近 3 条任务、最近 3 个作品。
6. **可编辑字段**：无（纯展示）。
7. **必填校验**：无。
8. **状态变化**：无任务→空状态三步引导；有进行中→卡片显示进度；有失败→顶部一条黄色条"1 个任务失败，点数已退回"。
9. **失败处理**：接口 5xx 时模块级降级 + 重试按钮；不弹全屏错误。
10. **权限**：登录用户本人；`role=admin` 在用户端口也走这套（管理员也有自己的钱包）。
11. **扣费**：无。
12. **重试/退款/复制**：仅通过任务卡片跳转，不在此页直接操作。

### A3.2 新建商品详情页 `/products?tab=new`

1. **目标**：把"一张商品图"变成"可导出的详情页"，中间只有一次确认。
2. **入口**：工作台主按钮、左栏「商品详情页」、作品库「新建」。
3. **用户操作**：拖入/选择 1–9 张图 → 看图识别结果 → 补商品名/价格/规格/卖点（可留空让 AI 填）→ 选模板 → 点「生成详情页 · 10 点」→ 确认弹窗。
4. **系统动作**：上传拿预签名 URL → 直传对象存储 → 回调登记素材 → 触发识别（不扣费）→ 识别结果回填表单 → 提交建任务（预扣 10 点）→ 入队 → 轮询。
5. **必要字段**：主图（≥1 张）、商品名（可留空，由识别补）、模板 id。
6. **可编辑字段**：商品名、副标题、价格、规格键值对、卖点（3–6 条）、主题色、模板。
7. **必填校验**：至少 1 张图；单图 ≤5MB，jpg/png/webp；总图 ≤9 张；价格若填必须是正数且 ≤7 位；卖点每条 ≤40 字；未识别出商品名时必须由用户填写。
8. **状态变化**：空 → 上传中（进度条）→ 识别中（骨架屏 + "AI 正在看图"）→ 待确认（表单可编辑）→ 提交中（按钮 loading）→ 已提交（跳任务详情）。
9. **失败处理**：上传失败→单图重试；识别失败→提示"图片太模糊，换一张清晰的"，且允许"跳过识别，手填信息"；积分不足→弹窗直接给充值入口，**不跳走丢表单**；提交 409（重复）→ 直接跳已存在任务。
10. **权限**：登录用户；只能引用自己上传的素材（后端校验 `asset.user_id`）。
11. **扣费**：提交时预扣 10 点，成功结算 10，失败全额退；识别与预览不扣费。
12. **重试/退款/复制**：失败可在任务详情"用原素材重试"（重新预扣）；成功可"再生成一版"（复制任务，重新扣费）。

### A3.3 新建数字人口播 `/avatar?tab=new`

1. **目标**：上传一段真人视频 + 文案，得到一条口型对得上的成片。
2. **入口**：工作台次按钮、左栏「数字人口播」。
3. **用户操作**：上传真人视频（1 条）→ 选"输入文案"或"上传音频"（二选一）→ 勾选授权确认（默认不勾）→ 选画幅/时长 → 「生成口播视频 · 20 点」→ 确认弹窗。
4. **系统动作**：直传 → 素材校验（时长/大小/分辨率/人脸数）→ 口播稿校验（字数上限、敏感词）→ 预扣 20 → 入队 → worker 调供应商 → 轮询 → 出片转存 → 生成封面帧。
5. **必要字段**：视频文件、文案或音频、授权勾选。
6. **可编辑字段**：口播稿文本（生成前）、画幅（9:16 / 16:9）、语音（若用文案，可选音色）。
7. **必填校验**：视频 ≤100MB、时长 3–60 秒、分辨率 ≥480p、画面中检测到 1 张人脸；文案 10–500 字；音频 ≤20MB、≤60 秒；**授权勾选必选**（未勾选按钮禁用，并在按钮下方写清为什么）。
8. **状态变化**：空 → 上传中 → 校验中（"正在检查视频"）→ 待确认 → 提交中 → 已提交。
9. **失败处理**：
   - 素材问题（`asset_invalid`）：明确说"检测到 2 张人脸，请用单人出镜视频"，**不扣费、不进队列**。
   - 积分不足：弹窗充值，保留已上传素材（素材不消耗点数）。
   - 模型失败：任务详情显示分类原因 + 一键重试。
10. **权限**：登录用户；视频素材仅本人可见；下载走 5 分钟签名 URL。
11. **扣费**：预扣 20 → 成功结算 20；素材校验失败不产生任何账务记录。
12. **重试/退款/复制**：失败自动原路退，可"换文案重试"（重新扣费）；成功可"再生成一版"。

### A3.4 任务列表 `/tasks`

1. **目标**：一屏看清"哪些在跑、哪些失败、钱退了没"。
2. **入口**：左栏「全部任务」、工作台"全部"链接、任务详情返回。
3. **用户操作**：切 tab（全部/进行中/已完成/失败）、按类型筛、搜索标题、点卡片进详情、失败项点"重试"、运行项点"取消"。
4. **系统动作**：`GET /tasks?status=&kind=&cursor=` 游标分页（每页 20）；对 active 任务每 5 秒刷新一次列表。
5. **必要字段**：任务编号（短码）、类型、标题、状态、进度、创建时间、消耗点数、退款点数、缩略图。
6. **可编辑字段**：无。
7. **必填校验**：无。
8. **状态变化**：列表项状态随轮询更新；完成项右侧出现"查看 / 下载"。
9. **失败处理**：列表接口失败 → 保留上次数据 + 顶部提示；单项进度接口失败 → 该卡片降级为"状态未知，点击刷新"。
10. **权限**：只返回 `user_id = 当前用户` 的任务；管理员在用户端也只能看自己的。
11. **扣费**：无（展示已发生的账务）。
12. **重试/退款/复制**：失败→重试（重新预扣）；成功→复制任务；进行中→取消（见状态机）。

### A3.5 任务详情 / 预览 `/tasks/[id]`

1. **目标**：知道这条任务现在到哪一步、为什么失败、结果能不能用、下一步做什么。
2. **入口**：任务列表、工作台卡片、生成提交后自动跳转。
3. **用户操作**：看进度步骤条；成功后预览/编辑文案/局部重做/导出/再生成一版；失败后看原因/重试/申请人工复核；运行中取消。
4. **系统动作**：`GET /tasks/{id}` 返回状态、步骤、`failure` 结构（分类+文案+建议）、结果引用、账务摘要；前端 2s→10s 指数退避轮询，页面隐藏时暂停。
5. **必要字段**：任务号、类型、状态、进度步骤（上传→识别→文案→排版→完成）、预扣/实扣/退款、创建与完成时间、结果（页面 JSON 或视频 URL）。
6. **可编辑字段**：详情页的标题/副标题/卖点/规格/FAQ（保存为新版本）；数字人不可编辑（只能重做）。
7. **必填校验**：编辑保存时标题非空、价格数字格式、卖点 ≤6 条。
8. **状态变化**：`queued→running→succeeded` 或 `→failed→refunded`；成功后编辑产生新版本号。
9. **失败处理**：按 `failure.class` 给不同 UI——素材问题给"重新上传"、模型问题给"重试"、排队超时给"稍后重试"、积分问题给"充值"。
10. **权限**：仅任务所有者；分享/导出链接带签名且 10 分钟过期。
11. **扣费**：只读展示；局部重做另计（见 A4）。
12. **重试/退款/复制**：三种都有，且按钮文案明确说明是否再次扣费（"重试会再次预扣 10 点"）。

### A3.6 素材库 `/assets`

1. **目标**：不重复上传，能找到上次用过的图和视频。
2. **入口**：左栏「素材库」；上传组件里"从素材库选择"。
3. **用户操作**：按类型筛（图片/视频/音频）、看缩略图、重命名、删除、复用。
4. **系统动作**：`GET /assets?kind=&cursor=`；删除时软删 + 标记对象存储待清理；引用中的素材删除需二次确认（"该素材被 2 个任务使用"）。
5. **必要字段**：文件名、类型、大小、尺寸/时长、上传时间、被引用次数、缩略图。
6. **可编辑字段**：文件名、标签（P2）。
7. **必填校验**：重命名 ≤60 字。
8. **状态变化**：`uploading → ready → deleting → deleted`；`quarantined`（合规冻结，用户可见但不可用）。
9. **失败处理**：上传失败可重试；对象存储 404 时显示"文件已过期"并提供删除。
10. **权限**：仅本人；管理员后台只能查看元数据与做合规冻结，不能下载用户原始视频（除工单授权）。
11. **扣费**：存储不扣点（MVP），删除不返还。
12. **重试/退款/复制**：无退款概念；支持"用此素材新建任务"。

### A3.7 作品库 `/works`

1. **目标**：所有"能直接发出去的东西"集中在这里，方便二次下载与复制。
2. **入口**：左栏「作品库」；任务成功页"去作品库"。
3. **用户操作**：筛类型、预览、下载 HTML/MP4、复制到新任务、删除。
4. **系统动作**：聚合 `product_pages`（详情页）与已完成数字人任务；导出走 `GET /works/{id}/export`。
5. **必要字段**：封面、标题、类型、生成时间、来源任务、版本数、导出次数。
6. **可编辑字段**：标题（仅展示名，不影响产物）。
7. **必填校验**：无。
8. **状态变化**：`draft → published_to_works`（生成成功自动进入）；删除后进回收站 7 天。
9. **失败处理**：导出失败给"重试导出"，不重复扣费。
10. **权限**：仅本人。
11. **扣费**：导出不扣点。
12. **重试/退款/复制**：导出可重试；复制=新建任务（重新扣费）。

### A3.8 钱包与账单 `/billing`

1. **目标**：钱从哪来、花到哪去、退了多少，一页说清。
2. **入口**：左栏「账户」；积分不足弹窗直达。
3. **用户操作**：选套餐 → 支付（MVP 模拟）→ 看余额与流水 → 按类型筛流水 → 下载账单 CSV。
4. **系统动作**：`GET /wallet`、`GET /wallet/transactions?type=`、`POST /orders`、`POST /orders/{id}/pay`。
5. **必要字段**：可用点数、冻结点数、累计充值、累计消耗、累计退款；流水：时间、类型、变动、余额快照、关联任务/订单、备注。
6. **可编辑字段**：无。
7. **必填校验**：充值必须选套餐。
8. **状态变化**：`pending → paid → credited`；退款流水 `refunded`。
9. **失败处理**：支付失败保留订单为 `failed` 并可重新支付；余额查询失败不显示陈旧数字（显示"—"）。
10. **权限**：仅本人；管理员在后台只能看，不能改余额（走审批调账）。
11. **扣费**：只读。
12. **重试/退款/复制**：订单可重试支付；退款在后台发起，用户侧只看到结果。

### A3.9 帮助与反馈 `/help`

1. **目标**：用户卡住时能自己解决 80% 的问题，剩下 20% 能一键带上下文提交。
2. **入口**：左栏底部；失败弹窗"联系人工"。
3. **用户操作**：看 FAQ（点数怎么算 / 为什么失败 / 怎么退款 / 授权说明）、提交反馈（可自动附带任务号）。
4. **系统动作**：`POST /feedback`（带 `task_id`、页面路径、浏览器 UA）；写库 + 触发后台告警计数。
5. **必要字段**：问题类型、描述（≥10 字）、可选任务号、可选截图。
6. **可编辑字段**：全部。
7. **必填校验**：类型 + 描述必填。
8. **状态变化**：`open → triaged → resolved`（用户侧只显示"已收到"）。
9. **失败处理**：提交失败保留草稿到 localStorage。
10. **权限**：登录用户。
11. **扣费**：无。
12. **重试/退款/复制**：可重复提交（限流 5 次/小时）。

---

## A4 核心流程设计

### A4.1 商品详情页生成流程

| # | 步骤 | 用户看到 | 系统动作 | 接口 | 计费 | 失败分支 |
|---|---|---|---|---|---|---|
| 1 | 上传产品图 | 拖拽区 + 缩略图进度 | 申请预签名 URL，浏览器直传对象存储，登记 `task_assets(status=ready)` | `POST /assets/upload-url` → `POST /assets` | 无 | 传输失败→单图重试；类型/大小不合规→前端就地拒绝 |
| 2 | 解析素材 | 骨架屏"AI 正在看图（1/3）" | 视觉模型逐图抽取：品类、外观、颜色、可见文字、材质 | `POST /analysis` 返回 `analysis_id`，`GET /analysis/{id}` 轮询 | 无（识别免费，防止用户为失败付费） | 单图失败不中断整批，标记该图 `analysis_failed` 并提示"这张看不清" |
| 3 | 展示结构化需求 | 表单预填：商品名、卖点、规格、识别置信度 | 合并多图 facts，低置信字段标黄"AI 不确定，请确认" | `GET /analysis/{id}` | 无 | 全部失败 → 允许"跳过识别，手工填写" |
| 4 | 用户确认 | 可改字段 + 模板选择 | 前端校验（价格格式、卖点条数），不落库 | — | 无 | 校验失败就地红字 |
| 5 | 选择模板 | 3–6 个缩略图卡片（电商长图 / 极简 / 大促） | `GET /templates?type=product_page` | 无 | 模板不存在→降级默认模板 |
| 6 | 生成文案 | 任务详情页步骤条："文案撰写中" | 预扣 10 点 → 建任务 `submitted` → 校验 → `queued` → worker 调 LLM 产出**结构化 JSON**（标题/副标题/卖点/规格/FAQ/模块文案） | `POST /tasks/product-page`（幂等） | **预扣 10** | 402 积分不足→弹窗充值；409 重复→跳已有任务 |
| 7 | 生成排版 | "排版渲染中" | 服务端用模板函数把 JSON 渲染成 HTML（**不调生图模型**），关键字段二次校验（价格与用户输入一致、无 HTML 注入） | worker 内部 | 已预扣 | 渲染异常→`failed/model_error` 自动退款 |
| 8 | 预览 | 右侧 iframe 预览（桌面/手机切换） | 生成截图封面，写 `task_results` | `GET /tasks/{id}` | 已预扣 | 预览超时→显示"结果已生成，预览失败"可重试渲染（不扣费） |
| 9 | 局部重做 | 每个模块右上角"重写这段" | 只重生成指定 section，产生新版本，不重跑整条链路 | `POST /tasks/{id}/regenerate` `{section, instruction?}` | **预扣 2 点/次** | 失败不退款（已消耗推理），但允许免费重试 1 次 |
| 10 | 导出 | 下载面板：HTML（图片内嵌）/ 图片序列 / 复制文案 | 生成单文件 HTML 或 ZIP，签名 URL 10 分钟 | `POST /works/{id}/export` | 无 | 导出失败可重试，不重复扣费 |
| 11 | 结算 | 任务卡显示"已完成 · 消耗 10 点" | 结算：预扣 10 → 实扣 10，冻结清零，写 `wallet_transactions(settle)` | 内部 | 结算 10 | 结算失败→进补偿队列，任务仍算成功，账务 5 分钟内自愈 |

### A4.2 数字人口播生成流程

| # | 步骤 | 用户看到 | 系统动作 | 接口 | 计费 | 失败分支 |
|---|---|---|---|---|---|---|
| 1 | 上传真人视频 | 上传进度 + 首帧缩略图 | 预签名直传，抽首帧做缩略图 | `POST /assets/upload-url` | 无 | 失败可续传/重试 |
| 2 | 上传音频或输入文案 | 二选一切换 | 文案侧做敏感词与长度校验；音频侧做时长/采样率探测 | `POST /assets` / 前端校验 | 无 | 文案超 500 字→提示拆分 |
| 3 | 素材校验 | "正在检查视频…"（3–8 秒） | 探测时长/分辨率/帧率；人脸检测（0 张/多张不合规）；可播性校验 | `POST /assets/{id}/validate` | 无 | `asset_invalid`：无人脸 / 多张脸 / 太暗 / 时长越界，逐条给具体建议 |
| 4 | 授权确认 | 勾选框（默认不勾）+ 一句人话说明 | 记录 `consent`（谁、何时、哪条素材、IP、UA），不可跳过 | `POST /assets/{id}/consent` | 无 | 未勾选→提交按钮禁用 |
| 5 | 模型配置 | **不给用户看**，只显示"画幅 9:16 / 预计 1–3 分钟" | 按 `model_configs` 权重选 provider，写入任务快照（便于事后追责） | 内部 | 无 | 无可用模型→任务直接 `failed/model_unavailable` 且不扣费 |
| 6 | 预扣积分 | 确认弹窗："本次 20 点，失败自动退回" | 事务内冻结 20，写 `wallet_transactions(pre_deduct)`，键 `task:{id}:pre` | `POST /tasks/digital-human` | **预扣 20** | 402→弹窗充值并保留表单；余额刚好不足→提示差额 |
| 7 | 提交生成 | 跳任务详情，步骤条 | 任务 `submitted→validating→queued`，投递队列（带 `task_id` 作为队列消息幂等键） | 同上（202） | 已预扣 | 队列不可用→`failed/queue_unavailable` 立即退款 |
| 8 | 轮询状态 | 步骤条：排队中 / 口型对齐中 / 合成中 | worker 调供应商 → 拿 `provider_task_id` → 轮询供应商 → 下载结果转存对象存储 | `GET /tasks/{id}` | 已预扣 | 供应商超时→按配置重试 2 次；仍失败 `provider_timeout` |
| 9 | 预览视频 | 播放器 + 下载按钮 + "音画是否同步"反馈入口 | 返回签名 URL（5 分钟）+ 封面 | `GET /tasks/{id}` | 已预扣 | 播放失败→重新签名 |
| 10 | 导出 | 下载 MP4 / 复制到作品库 | 转存副本，签名 URL | `POST /works/{id}/export` | 无 | 重试不扣费 |
| 11 | 结算或退款 | "已完成 · 消耗 20 点" 或 "失败 · 20 点已退回" | 成功 settle；失败 refund + 释放冻结 | 内部 | 结算 20 / 退款 20 | 结算或退款失败→补偿队列 + 后台告警"账务不平" |

---

## A5 状态机

### A5.1 状态定义

| 状态 | 含义 | 进入条件 | 可执行操作 | 是否扣费 | 可重试 | 可退款 | 前端展示文案 |
|---|---|---|---|---|---|---|---|
| `draft` | 草稿，未提交 | 用户开始填表但没点生成；或保存了未确认的需求 | 编辑、删除、提交 | 否 | — | — | 草稿 · 未提交 |
| `submitted` | 已受理，待校验 | 前端提交成功，后端已建任务行 | 取消 | 否（尚未冻结） | 否 | 否 | 已提交，正在校验 |
| `validating` | 校验素材与参数 | 服务端开始校验（尺寸、人脸、授权、敏感词） | 取消 | 否 | 否 | 否 | 正在检查素材 |
| `pre_deducted` | 已冻结点数，待入队 | 校验通过 + 冻结成功 | 取消（触发解冻） | **冻结**（非实扣） | 否 | 解冻 | 点数已冻结，即将开始 |
| `queued` | 排队中 | 消息已投递，worker 未取到 | 取消 | 冻结 | 否 | 解冻 | 排队中，预计 1–3 分钟 |
| `running` | 生成中 | worker 取到任务并开始调模型 | 取消（尽力而为，见下） | 冻结 | 否 | 视供应商标记 | 生成中 62% · 正在合成 |
| `succeeded` | 成功 | 结果落库、可访问 | 预览、编辑、导出、复制、删除 | **结算**（实扣） | — | 否 | 已完成 · 消耗 10 点 |
| `failed` | 失败（终态前） | 任一环节抛错且不再重试 | 重试、查看原因、申请复核 | 不扣（待退款） | 是 | 待退款 | 生成失败 · 点数退回中 |
| `cancelled` | 用户取消 | 用户在 pre_deducted/queued/running 取消 | 复制、重试 | 不扣（解冻/退款） | 是 | 是（若已冻结） | 已取消 · 点数已退回 |
| `refunded` | 已退款（终态） | 失败或取消后退款流水写入成功 | 重试（重新扣费）、查看流水 | 不扣 | 是 | 已退 | 已退款 10 点，2 分钟内到账 |
| `partial_success` | 部分成功 | 详情页多模块中部分模块生成失败，或数字人音轨成功但视频合成失败 | 查看可用部分、局部重做 | **按成功部分结算** | 是（仅失败部分） | 差额退 | 部分完成 · 已退回 4 点 |

### A5.2 状态迁移表

| 从 | 事件 | 到 | 副作用 |
|---|---|---|---|
| draft | 提交 | submitted | 建任务行 + 幂等键 |
| submitted | 校验开始 | validating | 写 `task_events` |
| validating | 校验通过 + 冻结成功 | pre_deducted | `wallet_transactions(pre_deduct)`，冻结额 +N |
| validating | 校验失败 | failed | `failure.class=asset_invalid`，无账务 |
| pre_deducted | 入队成功 | queued | 消息含 `task_id` |
| pre_deducted | 入队失败 | failed | 立即解冻 → `refunded` |
| queued | worker 领取 | running | 记录 `started_at`、`provider_task_id` |
| queued | 排队超过阈值（默认 30 分钟） | failed | `failure.class=queue_timeout` → 退款 |
| running | 成功 | succeeded | settle：冻结转实扣，多冻退回 |
| running | 失败且重试耗尽 | failed | 记录 `failure.code`、`provider_task_id` |
| running | 用户取消 | cancelled | 向供应商发 cancel；无法取消时按"已消耗"记账（见 A5.4） |
| failed | 退款成功 | refunded | `wallet_transactions(refund)`，冻结清零 |
| cancelled | 解冻/退款成功 | refunded | 同上 |
| succeeded | 用户删除 | succeeded（软删） | 不改账务（钱不退） |
| any(*) | 用户重复提交同一 `idempotency_key` | 原状态 | 返回原任务，不新建、不重复扣费 |

### A5.3 与现有代码的差距

现在 `ai_jobs.status` 只有 `queued / processing / succeeded / failed`。改造要点：
- `processing` 语义拆成 `validating / pre_deducted / queued / running`（进度条才能真实，不是假的百分比）。
- 新增 `failure` JSON：`{class, code, message, retryable, provider_task_id}`，前端按 `class` 出不同 UI，**不再把英文报错直接抛给用户**。
- 新增独立的 `refunded` 终态：现在失败退款后状态仍是 `failed`，导致"已退款"和"等退款"分不清。

### A5.4 取消的边界（必须写进代码注释）
- 供应商已开始计费的任务，取消后**按已发生成本**判定：能拿到供应商 cancel 确认的，全额退；拿不到确认的，标记 `partial_success`，退 50%（策略写在 `model_configs.cancel_policy`，可按 provider 配）。
- 取消请求必须幂等：重复点取消只生成一条取消事件。

---

## A6 UI 组件清单

| 组件 | 用途 | 关键 props | 内部状态 | 新建/复用 |
|---|---|---|---|---|
| `AssetUploader` | 拖拽/选择上传，预签名直传，断点重试 | `accept, maxSize, maxCount, onUploaded, purpose` | `idle/uploading/error/done`，单文件进度 | 改现有上传逻辑，抽成通用件 |
| `AssetThumbGrid` | 已上传素材缩略图、删除、排序（首图） | `assets, onRemove, onReorder` | 拖动排序 | 新建 |
| `ParsePreviewCard` | 展示识别结果，低置信字段高亮，"AI 不确定" | `facts, confidence, onEdit` | 展开/收起 | 新建 |
| `RequirementForm` | 商品名/价格/规格/卖点/主题 | `value, onChange, errors` | 字段级错误 | 复用现有表单样式 |
| `TemplatePicker` | 模板卡片选择，带效果缩略图 | `templates, value, onChange` | 选中态 | 新建 |
| `ConsentCheckbox` | 真人素材授权确认（视频/声音两类） | `type, checked, onChange` | 勾选后展开授权摘要 | 新建 |
| `CreditConfirmDialog` | 提交前确认扣费："本次 10 点，失败自动退回" | `amount, balance, onConfirm, onCancel` | 提交中禁用 | 新建（统一所有扣费确认） |
| `TaskCard` | 列表项：缩略图、状态徽标、进度、时间、点数 | `task, onRetry, onCancel` | 轮询态 | 新建 |
| `TaskProgressStepper` | 步骤条：上传→校验→排队→生成→完成 | `steps, current, failureAt` | 失败节点标红 | 新建（替代现在的假进度条） |
| `ProgressBar` | 线性进度 + 预计剩余时间 | `value, eta, indeterminate` | — | 复用 |
| `FailureDialog` | 失败原因：分类标题 + 人话原因 + 建议动作 | `failure, onRetry, onContact` | — | 新建（禁止直接显示后端英文） |
| `PagePreview` | 详情页 iframe 预览，桌面/手机切换、缩放 | `htmlUrl, device` | 设备切换、缩放 | 复用现有预览 |
| `SectionRegenerateButton` | 模块级"重写这段" | `sectionId, cost, onDone` | 悬浮态 + 二次确认 | 新建 |
| `DigitalHumanPlayer` | 视频播放、封面、下载、音画同步反馈 | `src, poster, onFeedback` | 播放态 | 新建 |
| `ExportPanel` | 导出格式选择（HTML/图片序列/MP4）+ 下载 | `work, formats, onExport` | 生成中 | 新建 |
| `WorkList` | 作品网格：封面、标题、时间、类型 | `works, onOpen, onDelete` | 筛选态 | 新建 |
| `WalletLedgerList` | 流水列表：类型、变动、余额、关联任务 | `items, filter, onFilter` | 分页 | 复用现有 billing |
| `EmptyState` | 空状态：一句话 + 一个主按钮 + 一个示例 | `title, action, hint` | — | 新建（统一 9 个页面的空态） |

设计约束（防止做成"AI 味"界面）：
- 状态色只用四档：进行中（brand 绿）、成功（深绿）、失败（红 50/700 现有 `.notice-error`）、冻结（muted）。
- 进度条不显示假的百分比：拿不到真实进度就显示不确定态动画 + 阶段名。
- 所有扣费点必须二次确认，且文案包含"失败自动退回"。

---

## A7 接口设计草案（用户端）

通用约定：
- 前缀 `/api/v1`；除登录注册外都要会话 Cookie。
- 幂等：写操作接受请求头 `Idempotency-Key: <uuid>`，服务端以 `(user_id, key)` 唯一索引去重。
- 错误结构沿用现有 `{"error":{"code","message","details?"}}`。
- 分页用游标：`?cursor=<opaque>&limit=20`，返回 `{items, next_cursor}`。
- 时间统一 ISO8601 UTC；金额用整数（点数为 int，金额为分）。

### A7.1 上传素材
`POST /assets/upload-url`
- 入参：`{filename, content_type, size_bytes, kind: image|video|audio}`
- 返回：`{asset_id, upload_url, method:"PUT", expires_in:600, max_size}`
- 错误：`415 unsupported_media_type`、`413 file_too_large`、`429 upload_rate_limited`
- 幂等：`Idempotency-Key`（同一 key 返回同一 asset_id）
- 权限：登录用户；`size_bytes` 与 `content_type` 在签发前校验，防止签出超大上传

`POST /assets`（确认落库）
- 入参：`{asset_id, checksum?}`
- 返回：`{id, kind, width, height, duration_ms, status:"ready", thumb_url}`
- 错误：`404 asset_not_found`、`422 asset_upload_incomplete`

### A7.2 查询解析结果
`POST /analysis` → `{analysis_id, status:"queued"}`
`GET /analysis/{id}` → `{status, facts:[{field, value, confidence}], warnings:[...], failed_assets:[...]}`
- 错误：`422 unsupported_asset`、`429 analysis_rate_limited`
- 幂等：同一 `asset_id` 集合 10 分钟内命中缓存，不重复调模型（省成本）
- 权限：素材必须属于当前用户

### A7.3 保存/确认需求
`PUT /drafts/{draft_id}/requirements`
- 入参：`{title, subtitle, price, specs:[{k,v}], selling_points:[...], theme, template_id}`
- 返回：`{draft_id, validated:true, estimated_cost:10}`
- 错误：`422 validation_error`（`details` 给字段级）、`404 template_not_found`
- 幂等：`PUT` 天然幂等
- 权限：草稿所有者

### A7.4 创建详情页任务
`POST /tasks/product-page`
- 入参：`{draft_id, asset_ids:[...], template_id, requirements:{...}, request_key}`
- 返回：`202 {task_id, status:"pre_deducted", cost:10, freeze_id, poll_after_ms:1500}`
- 错误：
  - `402 insufficient_credits`（`details.shortfall` 给差额）
  - `409 duplicate_request`（返回已有 `task_id`）
  - `422 asset_invalid` / `validation_error`
  - `429 task_rate_limited`（同一用户同时进行中任务上限 3 条）
- 幂等：`Idempotency-Key` + body `request_key` 双保险
- 权限：登录用户；素材归属校验

### A7.5 创建数字人任务
`POST /tasks/digital-human`
- 入参：`{video_asset_id, audio_asset_id?|script?, voice_id?, aspect:"9:16"|"16:9", consent_id, request_key}`
- 返回：`202 {task_id, status:"validating", cost:20, poll_after_ms:2000}`
- 错误：`402 insufficient_credits`、`422 consent_required`、`422 asset_invalid`（`details.reasons`：`no_face/multi_face/too_dark/too_long`）、`409 duplicate_request`
- 幂等：同上
- 权限：素材与授权记录必须属于当前用户

### A7.6 查询任务状态
`GET /tasks/{id}`
- 返回：`{id, kind, status, progress, steps:[{key,label,state,at}], cost:{pre_deducted, settled, refunded}, failure?, result?, created_at, updated_at, eta_seconds?}`
- 错误：`404 task_not_found`、`403 forbidden`（他人任务）
- 幂等：GET
- 权限：任务所有者；管理员走 `/admin/tasks/{id}`

`GET /tasks?status=&kind=&cursor=&limit=`
- 返回：`{items:[{id, kind, title, status, progress, cost, thumb_url, created_at}], next_cursor}`

### A7.7 取消任务
`POST /tasks/{id}/cancel`
- 入参：`{reason?}`
- 返回：`200 {status:"cancelled", refund:20, refund_status:"processing"}`
- 错误：`409 not_cancellable`（已 succeeded/refunded）、`404`
- 幂等：重复取消返回同一结果，不重复退款（键 `task:{id}:cancel`）
- 权限：任务所有者

### A7.8 局部重做
`POST /tasks/{id}/regenerate`
- 入参：`{section:"selling_points"|"specs"|"faq"|"hero"|"whole_page", instruction?, request_key}`
- 返回：`202 {task_id: child_task_id, cost:2, parent_task_id}`
- 错误：`409 task_not_succeeded`、`402 insufficient_credits`、`422 section_not_found`
- 幂等：`Idempotency-Key`
- 权限：任务所有者；每日局部重做上限 50 次（防刷）

### A7.9 导出结果
`POST /works/{id}/export`
- 入参：`{format:"html_inline"|"zip_images"|"mp4"|"copy_text"}`
- 返回：`202 {export_id, status:"processing"}`；`GET /exports/{id}` → `{status, download_url, expires_at, size_bytes}`
- 错误：`409 export_in_progress`、`422 format_unsupported`、`410 asset_expired`
- 幂等：同格式 30 分钟内复用同一导出产物
- 权限：作品所有者

### A7.10 钱包与流水
`GET /wallet` → `{available, frozen, total_charged, total_refunded, currency:"credits"}`
`GET /wallet/transactions?type=topup|pre_deduct|settle|refund|adjust&cursor=` → `{items:[{id, type, delta, balance_after, task_id?, order_id?, reason, created_at}], next_cursor}`
- 错误：401/403
- 权限：仅本人；管理员看他人流水走后台接口（带审计）

---

## A8 数据库字段草案（用户端涉及的 10 张表）

> 类型按 PostgreSQL 写；现有 SQLite 字段名尽量保留，避免大改代码。

| 表 | 核心字段 | 类型 | 用途 |
|---|---|---|---|
| `users` | `id` / `email` / `password_hash` / `role` / `status` / `created_at` / `updated_at` | bigserial / varchar(320) unique / text / varchar(20) / varchar(20) / timestamptz | 现有表，加 `status`（active/frozen/deleted） |
| `wallets` | `user_id` PK / `available` / `frozen` / `lifetime_topup` / `lifetime_spend` / `updated_at` | bigint / int / int / int / int / timestamptz | 替代 `credit_accounts.balance`，拆可用与冻结 |
| `wallet_transactions` | `id` / `user_id` / `type` / `delta` / `balance_after` / `frozen_delta` / `task_id` / `order_id` / `reason` / `idempotency_key` UNIQUE / `created_at` | bigserial / bigint / varchar(24) / int / int / int / bigint / bigint / varchar(120) / varchar(120) / timestamptz | 替代 `credit_ledger`，不可变流水 |
| `tasks` | `id` / `user_id` / `kind` / `status` / `title` / `request_key` / `pre_deduct_amount` / `settle_amount` / `refund_amount` / `failure_class` / `failure_code` / `failure_reason` / `attempt_count` / `progress` / `provider_task_id` / `model_config_id` / `parent_task_id` / `created_at` / `started_at` / `completed_at` / `updated_at` | bigserial / bigint / varchar(24) / varchar(24) / varchar(200) / varchar(100) / int / int / int / varchar(24) / varchar(60) / text / int / int / varchar(120) / bigint / bigint / timestamptz… | 替代 `ai_jobs` 主表；`(user_id, request_key)` 唯一 |
| `task_assets` | `id` / `task_id` / `asset_id` / `role`(input/output) / `sort_order` / `meta` JSONB | bigserial / bigint / bigint / varchar(16) / int / jsonb | 任务与素材关联，支持多图 |
| `task_results` | `id` / `task_id` / `kind`(page/video/cover) / `payload` JSONB / `object_key` / `version` / `created_at` | bigserial / bigint / varchar(16) / jsonb / varchar(500) / int / timestamptz | 结构化结果 + 产物对象键 |
| `provider_calls` | `id` / `task_id` / `provider` / `model` / `purpose` / `provider_task_id` / `status` / `latency_ms` / `cost_units` / `cost_amount` / `request_digest` / `error_code` / `created_at` | bigserial / bigint / varchar(60) / varchar(80) / varchar(30) / varchar(120) / varchar(20) / int / numeric(12,4) / numeric(12,4) / varchar(64) / varchar(60) / timestamptz | 每次外部调用一行，成本核算与排障的唯一事实来源 |
| `refunds` | `id` / `task_id` / `user_id` / `amount` / `reason_code` / `reason_text` / `mode`(auto/manual) / `status` / `operator_id` / `idempotency_key` UNIQUE / `created_at` / `completed_at` | bigserial / bigint / bigint / int / varchar(40) / text / varchar(10) / varchar(16) / bigint / varchar(120) / timestamptz / timestamptz | 退款单据，自动与人工统一 |
| `templates` | `id` / `type` / `code` / `name` / `version` / `status`(draft/published/archived) / `schema` JSONB / `render_key` / `is_public` / `sort` / `created_at` | bigserial / varchar(24) / varchar(40) / varchar(80) / int / varchar(16) / jsonb / varchar(80) / bool / int / timestamptz | 详情页/封面模板 |
| `consents` | `id` / `user_id` / `asset_id` / `type`(face/voice) / `scope` / `ip` / `user_agent` / `created_at` | bigserial / bigint / bigint / varchar(10) / varchar(200) / inet / text / timestamptz | 真人/声音授权留痕（合规必需） |
| `audit_logs` | `id` / `actor_type`(user/admin/system) / `actor_id` / `action` / `target_type` / `target_id` / `detail` JSONB / `ip` / `created_at` | bigserial / varchar(10) / bigint / varchar(60) / varchar(30) / bigint / jsonb / inet / timestamptz | 用户端只记敏感动作；后台全量 |

索引建议：
- `tasks(user_id, created_at desc)`、`tasks(status, created_at)`、`tasks(user_id, request_key) unique`
- `wallet_transactions(user_id, created_at desc)`、`wallet_transactions(idempotency_key) unique`
- `provider_calls(task_id)`、`provider_calls(provider, created_at)`
- `refunds(task_id) unique`（一条任务只能有一条自动退款单）

---

## A9 MVP 开发优先级（用户端）

**P0（不上线不能收费）**
1. 钱包拆可用/冻结 + `pre_deduct → settle → refund` 全链路（含补偿队列）
2. 11 态状态机落地 + `failure{class,code,message,retryable}`
3. 任务中心（`/tasks`、`/tasks/[id]`）+ 轮询 + 失败分类 UI
4. 详情页：上传→识别→确认→生成→预览→导出（现有链路补状态与账务）
5. 数字人：上传→校验→授权→生成（**先接一个真实支持口型的 provider**，否则功能不能对外）
6. 统一扣费确认弹窗 + 积分不足弹窗
7. 取消任务 + 自动退款（含队列超时退款）

**P1（上线后 2–4 周）**
1. 局部重做（按模块，2 点/次）+ 版本管理
2. 素材库、作品库
3. Redis 队列 + 并发上限 + 供应商 fallback
4. 帮助/反馈 + 常见失败自查
5. 详情页模板库（3 套起）
6. 导出 ZIP / 图片序列

**P2（暂不做）**
- 团队与子账号、共享链接权限
- 批量任务与批量导出
- 在线可视化编辑器
- 自定义形象训练、声音克隆
- 会员等级、优惠券、推荐返利
- WebSocket 实时推送（轮询足够）

---

## A10 验收标准（用户端，可测试）

| # | 场景 | 前置 | 操作 | 期望 | 判定方式 |
|---|---|---|---|---|---|
| U1 | 正常生成详情页 | 余额 ≥10，1 张合规商品图 | 提交生成 | 202 返回 `pre_deducted`；60 秒内 `succeeded`；余额 -10；流水两条（pre_deduct 0 delta 变化 / settle -10）；结果可导出 | 接口 + DB `wallet_transactions` |
| U2 | 正常生成数字人 | 余额 ≥20，3–60s 单脸视频，已勾授权 | 提交生成 | `validating→queued→running→succeeded`；视频可播；余额 -20 | 接口 + 播放入口 |
| U3 | 素材不合规 | 双人出镜视频 | 提交 | 422 `asset_invalid`，`details.reasons=["multi_face"]`；**无冻结、无流水**；任务不入库或落 `failed/asset_invalid` 且 `pre_deduct_amount=0` | 接口 + DB 无冻结记录 |
| U4 | 模型失败 | mock provider 抛错 | 生成 | 任务 `failed`，`failure.class=model_error`；2 秒内 `refunded`；余额回到原值；流水 `refund` | 注入错误后查 DB |
| U5 | 用户取消 | 任务处于 `queued` | 取消 | 200；状态 `cancelled→refunded`；冻结清零；重复取消返回同结果且不重复退款 | 连续两次取消，流水仅一条 |
| U6 | 重复提交 | 同一 `Idempotency-Key` 连点两次 | 提交 | 第二次 409 或返回同一 `task_id`；只有一条任务、一次预扣 | DB 计数 |
| U7 | 积分不足 | 余额 5，提交 10 点任务 | 提交 | 402 `insufficient_credits`，`details.shortfall=5`；无任务、无冻结；前端停留原页面不丢表单 | 接口 + UI |
| U8 | 退款成功 | 任务失败 | 等退款 | `refunds` 一条 `auto`；`wallet_transactions.refund` 一条；余额准确；用户端显示"已退款" | DB + 页面 |
| U9 | 导出成功 | 详情页任务成功 | 导出 HTML | 202 → `completed`；下载 URL 10 分钟有效；文件内图片 base64 内嵌、价格与输入一致 | 下载文件校验 |
| U10 | 权限隔离 | A 任务存在 | B 用 A 的 task_id 请求 | 403/404；列表只返回自己的 | 双账号测试 |
| U11 | 管理员边界 | admin 登录用户端 | 访问 `/tasks`、`/wallet` | 只能看到自己（管理员账号）的数据；后台数据仅在 3001 端口可见 | 双端口测试 |
| U12 | 队列超时 | 队列堵塞模拟 | 任务排队 >30 分钟 | 自动 `failed/queue_timeout` 并退款，用户端文案"排队超时，点数已退回" | 调小阈值测试 |

---

# Part B 管理员后台

> 部署形态沿用现状：同一份 Next 构建，`ADMIN_PORT=3001` 才出后台，3000 上 `/admin` 直接 404。后端所有 `/api/v1/admin/*` 独立校验角色，不依赖前端隐藏。

## B1 管理员后台定位

### B1.1 核心问题
后台不是"给管理员看看数据"，而是回答四个只能由后台回答的问题：

1. **这笔钱对不对**：用户扣了多少、退了多少、供应商花了多少、毛利多少，能不能对上账。
2. **这个任务为什么失败**：是素材烂、模型挂、排队堵、还是没点数——四类的处置动作完全不同。
3. **这个内容能不能发**：真人素材有没有授权、有没有侵权、有没有违规表述。
4. **这个配置改了会不会炸**：模型换供应商、模板改版、提示词调优，都必须能一键回滚。

### B1.2 必须优先做（P0）
1. 任务台账 + 任务详情（含供应商调用、事件时间线、四类失败归因）
2. 钱包流水 + 自动退款记录 + 重复扣费排查
3. 模型配置开关（含密钥掩码、禁用即停）
4. 审计日志（所有写操作留痕）
5. 角色与权限（至少 admin / ops / finance / reviewer / readonly 五档）
6. 首页核心指标（任务量、失败率、消耗、退款、成本、毛利）

### B1.3 不能过早复杂化
| 功能 | 为什么先不做 | 替代 |
|---|---|---|
| 可视化工作流编排（拖节点） | 只有 2 条链路，写好代码即可，编排器是半年后的活 | 代码里定义 workflow，后台只配参数 |
| 多租户/组织架构 | 单商家场景，做了会拖慢权限模型 | 单账号 + 角色 |
| 自定义报表拖拽 | 指标固定 12 个，先做死指标 | 固定看板 + CSV 导出 |
| 实时大屏 | 无运营团队盯屏 | 5 分钟粒度刷新即可 |
| 工单系统 | 反馈量小 | 反馈表 + 告警，人工在群里处理 |
| 供应商账单自动对账 API | 各厂商接口不一 | 先手工月度录入 `cost_records` |

---

## B2 角色与权限矩阵

| 角色 | 可见页面 | 可操作动作 | 禁止动作 | 审批要求 | 日志要求 |
|---|---|---|---|---|---|
| **超级管理员** `super_admin` | 全部 | 全部（含角色分配、密钥管理、调账） | 无（但仍不可直接改历史流水与已完成任务结果） | 调账 >500 点需二次确认+填原因；密钥变更需重新输入登录密码 | 全量审计，含查看密钥掩码动作 |
| **运营** `ops` | 看板、用户、任务、模板、提示词、内容审核（只看）、活动、公告 | 重试任务、发布/回滚模板与提示词、看用户详情、发公告 | 退款、调账、改模型、改角色、看密钥 | 模板发布需 1 名审核人复核 | 模板/提示词变更全量审计 |
| **财务** `finance` | 看板（财务口径）、钱包与账务、退款、订单 | 人工退款、调账申请、导出对账单 | 改任务、改模板、改模型、看用户素材内容 | 退款 >200 点或 >3 次/日需超级管理员审批 | 退款/调账逐笔审计，含原因码 |
| **审核** `reviewer` | 内容审核、素材与版权、任务（只读）、告警 | 通过/驳回/冻结素材与作品、处理申诉 | 退款、调账、改配置、下载用户原始视频（除工单授权） | 冻结需填规则依据；解冻需第二人复核 | 每次判定记录规则、依据、耗时 |
| **技术支持** `support` | 任务、任务详情、用户（只读脱敏）、模型状态（只读）、告警 | 重试任务、取消卡死任务、创建工单备注 | 退款（只能发起申请）、改配置、看密钥明文、改用户角色 | 重试同一任务 ≤3 次/小时 | 重试与取消动作审计 |
| **只读分析** `analyst` | 看板、任务（脱敏）、账单（脱敏）、报表 | 导出报表、查指标 | 任何写操作、查看用户手机号/邮箱明文 | 导出含用户标识需脱敏 | 导出动作审计（导出内容与行数） |

实现方式（贴合现有代码）：
- `users.role` 现在只有 `user/admin`。新增 `admin_roles` 表 + `users.admin_role` 字段，或独立 `admin_users` 表（推荐后者，用户体系与后台账号解耦，后台账号可强制 2FA）。
- 权限判定统一走 `require_admin(roles=[...])` 依赖，**逐接口声明所需角色**，不做"登录即全权"。
- 前端按接口返回的 `permissions` 数组隐藏按钮，但**隐藏不是权限**，后端必须再校验一次。

---

## B3 后台菜单地图

```
总览看板        /admin                 核心指标 + 异常待办
用户管理        /admin/users           列表 / 详情 / 冻结 / 调账入口
任务管理        /admin/tasks           列表 / 详情（排障主战场）
钱包与账务      /admin/finance         流水 / 订单 / 退款 / 对账
模型配置        /admin/models          路由配置 / 开关 / 熔断
供应商监控      /admin/providers       调用量 / 失败率 / 额度 / 延迟
模板管理        /admin/templates       详情页模板、封面模板、版本
提示词管理      /admin/prompts         版本、灰度、A/B、回滚
内容审核        /admin/reviews         待审队列 / 判定 / 申诉
素材与版权      /admin/assets          素材台账 / 授权记录 / 冻结 / 删除请求
运营活动        /admin/campaigns       套餐、公告位、赠送点数（P1）
系统日志        /admin/audit           审计日志 / 登录日志
帮助与公告      /admin/notices         公告、FAQ 维护
设置            /admin/settings        角色、开关、限额、webhook
```

---

## B4 每个后台页面的详细功能

> 每条 10 项：使用角色 / 目标 / 搜索筛选 / 列表字段 / 操作按钮 / 审批 / 权限校验 / 敏感数据 / 日志 / 异常处理。

### B4.1 总览看板 `/admin`

1. **角色**：全部（按角色裁剪卡片）。
2. **目标**：5 秒回答"今天有没有出问题、钱有没有对不上"。
3. **搜索筛选**：时间范围（今日/昨日/近 7 日/自定义）、任务类型、模型。
4. **列表字段**：12 个指标卡（见 B10）+ 异常待办列表（失败率超标、退款异常、审核积压、密钥失效）。
5. **操作按钮**：点指标卡下钻到对应列表（带筛选参数）；导出日报。
6. **审批**：无。
7. **权限**：`analyst` 以上；财务口径卡片（成本/毛利）仅 `finance/super_admin` 可见。
8. **敏感数据**：不展示用户邮箱/手机号，仅展示用户 ID 与昵称尾号。
9. **日志**：看板查询不记审计（避免噪声），导出记审计。
10. **异常处理**：指标计算失败显示"—"并标注"数据延迟"，不显示 0（0 会被误读成没业务）。

### B4.2 用户管理 `/admin/users`

1. **角色**：super_admin、ops（只读+冻结申请）、support（只读脱敏）、finance（看余额/流水）。
2. **目标**：找到人、看清他的钱和任务、能冻结滥用账号。
3. **搜索筛选**：用户 ID、账号（精确/模糊）、注册时间、余额区间、累计消耗区间、状态（正常/冻结/删除）、是否有失败任务。
4. **列表字段**：ID、账号（脱敏 `d***@aistudio.com`）、角色、注册时间、可用/冻结点数、累计消耗、累计退款、最近活跃、状态。
5. **操作按钮**：查看详情、冻结/解冻、发起调账（跳财务审批）、查看其任务、导出（脱敏）。
6. **审批**：冻结需填原因，>24 小时冻结需复核；调账进入 B6 审批流。
7. **权限**：逐个按钮校验角色；`support` 看不到邮箱明文（展示掩码）。
8. **敏感数据**：邮箱默认掩码，点击"查看完整"需二次确认并记审计；不展示密码哈希、会话 token。
9. **日志**：查看完整账号、冻结、解冻、调账申请全部写入 `audit_logs`。
10. **异常处理**：用户不存在给空态；冻结已冻结账号返回 409 并提示当前状态。

### B4.3 任务管理 `/admin/tasks`

1. **角色**：全部（`analyst` 脱敏只读）。
2. **目标**：**排障主入口**。按任意维度定位一批任务，点进详情看全链路。
3. **搜索筛选**：任务 ID、用户 ID、类型、状态、失败分类、失败码、模型/provider、时间范围、耗时区间、是否已退款、是否有重试。
4. **列表字段**：任务号、类型、用户 ID、状态、失败分类、预扣/实扣/退款、排队时长、生成时长、重试次数、创建时间。
5. **操作按钮**：查看详情、人工重试、取消卡死任务、批量导出（脱敏）。
6. **审批**：人工重试 ≤3 次/小时/任务，超过需 ops 复核；取消需填原因。
7. **权限**：`support` 可重试与取消，`analyst` 全只读。
8. **敏感数据**：列表不展示 prompt 原文与素材缩略图（防止越权看内容），详情页按角色放开。
9. **日志**：重试、取消写审计（含操作前后状态）。
10. **异常处理**：重试时任务已 succeeded → 409 `not_retryable`，并提示"该任务已成功，请用用户端'再生成一版'"。

### B4.4 任务详情 `/admin/tasks/[id]`（排障核心，详见 B5）

### B4.5 钱包与账务 `/admin/finance`

1. **角色**：finance、super_admin；ops/analyst 只读汇总。
2. **目标**：对账 + 处理异常账务。
3. **搜索筛选**：用户 ID、流水类型、时间范围、关联任务/订单、金额区间、幂等键、是否异常。
4. **列表字段**：流水 ID、时间、用户、类型（topup/pre_deduct/settle/refund/adjust）、变动、余额快照、关联任务、幂等键、操作人。
5. **操作按钮**：查看关联任务、发起退款（跳退款单）、发起调账、导出对账单 CSV、一键跑"重复扣费扫描"。
6. **审批**：退款 >200 点或单日 >3 笔 → super_admin 审批；调账一律审批。
7. **权限**：`finance` 可退款不可改任务；`ops` 不能退款。
8. **敏感数据**：账号掩码；金额精确到分。
9. **日志**：所有写操作 + 导出。
10. **异常处理**：审批中的退款单在列表标"待审批"，超时 24 小时提醒。

### B4.6 模型配置 `/admin/models`

1. **角色**：super_admin（改）、ops/support（只读状态）。
2. **目标**：换供应商、关掉坏模型、调权重与并发，且能回滚。
3. **搜索筛选**：用途（chat/vision/image/video/tts）、provider、启用状态。
4. **列表字段**：见 B7 字段表（密钥只显示掩码与状态）。
5. **操作按钮**：编辑、启用/禁用、测试连通性、查看最近调用、回滚到上一版本。
6. **审批**：禁用默认模型需二次确认（会影响线上）；改并发/权重需填变更说明。
7. **权限**：写操作仅 super_admin；support 只能"测试连通性"。
8. **敏感数据**：密钥只显示 `sk-****9f3a`、最近使用时间、额度状态；永不返回明文，日志也不记明文。
9. **日志**：每次配置变更存一条 `model_config_versions`（含 diff），可回滚。
10. **异常处理**：测试失败显示具体错误码（401/429/超时）；启用但无密钥 → 保存时拒绝并提示。

### B4.7 供应商调用监控 `/admin/providers`

1. **角色**：ops、support、super_admin、analyst（只读）。
2. **目标**：判断"是供应商在挂还是我们在挂"。
3. **搜索筛选**：provider、用途、时间范围（分钟级）、状态码。
4. **列表字段**：provider、模型、调用量、成功率、P50/P95 延迟、429/5xx 数量、额度剩余、当前并发、最近错误。
5. **操作按钮**：下钻到失败任务、临时禁用、查看熔断状态。
6. **审批**：临时禁用走模型配置审批（同一条链路）。
7. **权限**：只读为主；禁用需 super_admin。
8. **敏感数据**：不显示请求体（可能含用户素材 URL 与 prompt）。
9. **日志**：禁用操作审计。
10. **异常处理**：无数据时显示"该时间段无调用"，不显示 0% 成功率。

### B4.8 模板管理 `/admin/templates`

1. **角色**：ops（编辑发布）、reviewer（复核）、super_admin。
2. **目标**：管理详情页/封面模板的版本与可见性。
3. **搜索筛选**：类型、状态、关键词、是否公开。
4. **列表字段**：模板编码、名称、类型、当前版本、状态、使用量（近 7 日）、失败率、创建人、更新时间。
5. **操作按钮**：新建版本、预览（渲染样例数据）、发布、下架、回滚、复制。
6. **审批**：发布需 1 名 reviewer 复核（双人规则）。
7. **权限**：编辑 ops，复核 reviewer，不可同人复核自己发布的版本。
8. **敏感数据**：无。
9. **日志**：版本创建/发布/回滚全审计，保留 diff。
10. **异常处理**：模板 schema 校验失败拒绝发布；旧版本任务仍引用旧版本（不回改历史渲染）。

### B4.9 提示词管理 `/admin/prompts`

1. **角色**：ops、super_admin。
2. **目标**：改提示词不炸线上，能灰度、能 A/B、能回滚。
3. **搜索筛选**：用途、状态、灰度比例、创建人。
4. **列表字段**：编码、用途、版本、状态（draft/canary/active/archived）、灰度 %、近 7 日使用量、成功率、平均 token 成本。
5. **操作按钮**：编辑新版本、设灰度、发布全量、回滚、查看样本输出（脱敏）。
6. **审批**：全量发布需第二人复核；灰度 ≤10% 可单人操作。
7. **权限**：写操作 ops 以上。
8. **敏感数据**：样本输出脱敏（去手机号、地址）。
9. **日志**：每次变更记 diff 与操作人。
10. **异常处理**：A/B 组样本量不足时指标显示"样本不足"，不给结论。

### B4.10 内容审核 `/admin/reviews`

1. **角色**：reviewer、super_admin。
2. **目标**：拦住不能发的内容，且不误杀正常商家。
3. **搜索筛选**：待审/已通过/已驳回/已冻结/申诉中、风险类型、任务类型、提交时间、用户。
4. **列表字段**：审核 ID、任务号、用户、风险类型（敏感词/夸大宣传/价格异常/高风险类目/侵权/成人暴力）、命中规则、置信度、等待时长。
5. **操作按钮**：通过、驳回（填原因与规则依据）、冻结（同时下架作品）、转人工复核、查看上下文。
6. **审批**：冻结需第二人复核；解冻需 super_admin。
7. **权限**：reviewer 可判定；不可下载原始视频（仅看审核专用截图）。
8. **敏感数据**：审核页展示内容为业务必需，需记"谁在何时看了哪条"。
9. **日志**：判定动作 + 依据规则 + 耗时全部审计。
10. **异常处理**：自动规则服务不可用时任务进"人工兜底队列"，不直接放行。

### B4.11 素材与版权 `/admin/assets`

1. **角色**：reviewer、support（只读）、super_admin。
2. **目标**：素材台账、授权留痕、侵权冻结、删除请求处理。
3. **搜索筛选**：素材 ID、用户、类型、上传时间、授权状态、是否被引用、是否冻结。
4. **列表字段**：素材 ID、类型、大小、时长/尺寸、上传时间、授权记录（人脸/声音/无）、被引用任务数、状态。
5. **操作按钮**：查看元数据、冻结（禁止再被引用）、删除（软删+对象清理）、导出授权记录、处理删除请求。
6. **审批**：删除需填原因；批量删除需复核。
7. **权限**：只有 reviewer 能冻结；support 只读。
8. **敏感数据**：默认只显示首帧模糊缩略图；查看原图需"合规查看"理由并审计。
9. **日志**：查看原图、冻结、删除逐条审计。
10. **异常处理**：删除时若被运行中任务引用 → 409 并列出任务号。

### B4.12 运营活动 `/admin/campaigns`（P1）

1. **角色**：ops、super_admin。
2. **目标**：发套餐、发公告、送点数（不直接改余额）。
3. **搜索筛选**：状态、时间。
4. **列表字段**：活动名、类型（套餐/赠送/公告）、时间窗、预算点数、已发放、领取人数。
5. **操作按钮**：新建、暂停、结束、导出名单。
6. **审批**：赠送点数总额 >1000 点需 super_admin。
7. **权限**：ops 建草稿，super_admin 上线。
8. **敏感数据**：名单脱敏。
9. **日志**：创建、发放、暂停全审计。
10. **异常处理**：预算耗尽自动暂停并告警。

### B4.13 系统日志 `/admin/audit`

1. **角色**：super_admin、analyst（只读）。
2. **目标**：任何"谁改了什么"都能查到。
3. **搜索筛选**：操作人、动作、对象类型/ID、时间、IP、结果（成功/失败）。
4. **列表字段**：时间、操作人（角色）、动作、对象、变更摘要（diff）、IP、结果。
5. **操作按钮**：查看详情 diff、按对象反查（如某用户全部被操作记录）、导出。
6. **审批**：无。
7. **权限**：只读；不可删除（表只追加）。
8. **敏感数据**：diff 中的密钥/密码字段自动打码。
9. **日志**：查询本身不记，导出记。
10. **异常处理**：日志写入失败不得阻塞业务（异步写 + 失败落本地文件兜底）。

### B4.14 帮助与公告 `/admin/notices`

1. **角色**：ops、super_admin。
2. **目标**：维护用户端 FAQ 与首页公告条。
3. **搜索筛选**：状态、发布时间。
4. **列表字段**：标题、类型（公告/FAQ）、状态、发布时间、阅读量。
5. **操作按钮**：新建、编辑、发布、下线。
6. **审批**：公告上线需 ops 以上，直接生效（低风险）。
7. **权限**：写操作 ops 以上。
8. **敏感数据**：无。
9. **日志**：发布/下线审计。
10. **异常处理**：发布失败保留草稿。

### B4.15 设置 `/admin/settings`

1. **角色**：super_admin。
2. **目标**：角色分配、限额、开关、webhook。
3. **搜索筛选**：无（表单页）。
4. **列表字段**：管理员账号列表（角色、最近登录、2FA 状态）。
5. **操作按钮**：新增管理员（邀请码）、改角色、停用、重置 2FA、配置限额（单用户并发任务数、每日上限）。
6. **审批**：新增 super_admin 需现有 super_admin 二次确认。
7. **权限**：仅 super_admin。
8. **敏感数据**：不显示密码；重置 2FA 走邮件/短信验证。
9. **日志**：全部审计（含角色变更前后）。
10. **异常处理**：不允许把最后一个 super_admin 降级（返回 409）。

---

## B5 任务监控设计（任务详情页）

### B5.1 页面结构：4 个区块

**区块 1 · 概览头**
任务号、类型、状态徽标、用户（ID + 掩码账号 + 链接）、创建/开始/完成时间、总耗时分解（排队 + 校验 + 生成）。

**区块 2 · 链路字段表**

| 字段 | 说明 | 来源 |
|---|---|---|
| 用户 ID | 谁的任务 | `tasks.user_id` |
| 任务 ID | 内部编号（同时给短码供客服引用） | `tasks.id` |
| 任务类型 | product_page / digital_human | `tasks.kind` |
| 模板 | 用了哪版模板（含版本号） | `tasks.template_id` + `templates.version` |
| 模型 / 供应商 | 实际调用的模型与 provider（任务快照，不是当前配置） | `tasks.model_snapshot` |
| 供应商任务 ID | 厂商侧编号，报障必填 | `provider_calls.provider_task_id` |
| 状态 | 11 态之一 | `tasks.status` |
| 排队时长 | queued→running 的间隔 | `task_events` |
| 生成时长 | running→完成 | `task_events` |
| 重试次数 | 已重试次数 / 上限 | `tasks.attempt_count` |
| 失败码 | 机器码，如 `PROVIDER_TIMEOUT_5XX` | `tasks.failure_code` |
| 失败原因 | 人话原因 + 分类 | `tasks.failure_reason` / `failure_class` |
| 预扣积分 | 提交时冻结 | `tasks.pre_deduct_amount` |
| 实扣积分 | 结算 | `tasks.settle_amount` |
| 退款积分 | 退回 | `tasks.refund_amount` |
| 输入素材 | 缩略图 + 元数据（按角色决定是否可见原图） | `task_assets` |
| 输出结果 | 预览 / 播放器 / 对象键 | `task_results` |
| 完整事件时间线 | 见 B5.2 | `task_events` |

**区块 3 · 事件时间线（关键）**
按时间升序，每条带 `actor`（user/system/worker/provider/admin）、耗时、状态迁移前后值。

示例（真实排障要能读出这个节奏）：
```
10:00:01  user       submitted            任务已创建
10:00:02  system     validating→pre_deducted  冻结 20 点
10:00:02  system     pre_deducted→queued      入队，队列位置 3
10:00:47  worker     queued→running           领取任务（排队 45s）
10:00:49  provider   call#1 vision ok         1.8s
10:01:30  provider   call#2 video timeout     41s   ← 问题在这
10:01:31  worker     retry 1/2                 
10:02:15  provider   call#3 video 502         44s
10:02:16  worker     running→failed           PROVIDER_UPSTREAM_5XX
10:02:17  system     refund created            20 点
10:02:19  system     failed→refunded           退款到账
```

**区块 4 · 操作区**（按角色显示）
人工重试、取消、发起退款、冻结素材、查看用户、复制任务号、加备注（只在后台可见）。

### B5.2 失败归因四分类（必须互斥且穷尽）

| 分类 | 典型 code | 判定依据 | 是否自动退款 | 用户端文案 | 后台处置 |
|---|---|---|---|---|---|
| `asset_invalid` 素材问题 | `NO_FACE` `MULTI_FACE` `TOO_DARK` `TOO_LONG` `AUDIO_DECODE` | 校验阶段失败，未调模型 | 无需退款（未冻结）或全额退 | 「这段视频没检测到人脸，换一段单人出镜的试试」 | 引导用户重传；累计同一用户 3 次触发素材质量提示 |
| `model_error` 模型问题 | `PROVIDER_5XX` `PROVIDER_TIMEOUT` `OUTPUT_PARSE_FAIL` `SAFETY_BLOCKED_BY_PROVIDER` | 已调模型且失败 | 全额退 | 「生成时模型出错了，点数已退回，可重试」 | 看重试是否成功；同 provider 10 分钟内失败率 >20% 触发熔断 |
| `queue_timeout` 排队问题 | `QUEUE_WAIT_EXCEEDED` | 排队超过阈值（默认 30 分钟） | 全额退 | 「排队超时，点数已退回，稍后重试会更快」 | 扩 worker、查积压 |
| `billing` 积分问题 | `INSUFFICIENT_CREDITS` `FREEZE_FAILED` `SETTLE_FAILED` | 冻结/结算失败 | 不产生扣费 | 「点数不足，充值后继续」 | 账务补偿队列 |

补充一类 `policy_blocked`（内容违规）：不退款（已产生推理成本）+ 明确告知违规点，后台可申诉复议。

### B5.3 排查路径（写进后台，别靠口口相传）
1. 看 `tasks.status` 与 `failure_class` → 决定走哪条线。
2. 若是 model 类 → 打开 `provider_calls` 看每次调用的延迟与状态码 → 对比 `provider_task_id` 到供应商后台确认。
3. 若是 asset 类 → 看 `task_assets.meta` 的探测结果（时长、分辨率、人脸数）。
4. 若是 queue 类 → 看同时间段队列深度与 worker 数（`/admin/providers` 的排队曲线）。
5. 若是 billing 类 → 看 `wallet_transactions` 与 `refunds` 是否成对。
6. 最后看 `task_events` 时间线，确认没有"状态跳变但没有事件"（说明有代码路径漏写事件，属 bug）。

---

## B6 钱包与退款设计

### B6.1 六种账务动作的定义

| 动作 | 触发 | 账务写法 | 幂等键 |
|---|---|---|---|
| 充值 `topup` | 订单支付成功 | `available += credits`，写一条 `topup` | `order:{id}:credit` |
| 预扣 `pre_deduct` | 任务提交 | `available -= X`，`frozen += X`，写一条 `pre_deduct`（delta 记 0，另记 `frozen_delta=+X`） | `task:{id}:pre` |
| 结算 `settle` | 任务成功 | `frozen -= X`，`available += (X - actual)`，写 `settle`（`delta=-actual`） | `task:{id}:settle` |
| 自动退款 `refund(auto)` | 任务失败/取消 | `frozen -= X`（或 `available += X` 若已结算），写 `refund` | `task:{id}:refund` |
| 人工退款 `refund(manual)` | 财务操作 | `available += X`，写 `refund` + `refunds` 单据 | `refund:{refund_id}` |
| 调账 `adjust` | 财务主管审批后 | `available += ±X`，写 `adjust` | `adjust:{approval_id}` |

**硬规则**：
- 流水表只追加，任何"改余额"必须同时写一条流水，且 `balance_after` 必须等于变动后余额（可校验）。
- 所有写余额的语句必须在同一数据库事务内，且对 `wallets` 行加 `SELECT ... FOR UPDATE`（PostgreSQL 下才有效）。

### B6.2 如何避免五类事故

| 事故 | 根因 | 防线（三层） |
|---|---|---|
| 重复提交 | 用户连点 / 网络重试 | ① 前端按钮提交即禁用；② 请求头 `Idempotency-Key` + 表唯一索引；③ 队列消息以 `task_id` 为键，重复消息直接 ack 丢弃 |
| 重复扣费 | 冻结接口被调用两次 | ① `task:{id}:pre` 唯一键；② 结算前校验 `pre_deduct_amount` 已存在且未结算；③ 每日跑扫描：同一 task 出现 >1 条 pre_deduct 即告警 |
| 重复退款 | 失败回调重复 / 人工重复点 | ① `refunds(task_id) unique`；② `task:{id}:refund` 唯一键；③ 退款前校验任务 `refund_amount=0` |
| 任务成功但退款 | 竞态：结算与退款并发 | ① 状态机 CAS：只有 `running` 能进 `succeeded`，只有 `failed/cancelled` 能进 `refunded`；② 结算与退款都在事务内先锁 `tasks` 行再锁 `wallets` 行（固定顺序防死锁）；③ 成功后禁止任何退款接口（除人工审批，需写明"已成功仍退"理由） |
| 任务失败但扣费 | 结算先于失败判定 / 异常吞掉 | ① 先写 `failed` 再退款，退款失败进补偿队列；② 每小时对账：`settle_amount>0 且 status in (failed,cancelled)` 立即告警；③ worker 最外层 `try/finally`，异常必落 `failed` |

### B6.3 人工退款流程（含审批）
1. 财务在任务详情点"发起退款"→ 选原因码（见 B6.4）+ 填说明 + 输入金额（默认=实扣额，可部分退）。
2. 金额 ≤200 点且当日 ≤3 笔：即时执行。
3. 超阈值：生成 `refund_requests(status=pending)`，super_admin 审批（同意/驳回 + 理由）。
4. 执行时校验：任务未退款过、任务非 `succeeded` 或已附"成功仍退"说明、用户未被冻结。
5. 执行后：写 `refunds` + `wallet_transactions`，通知用户（站内消息，P1）。

### B6.4 退款原因码（固定枚举，便于统计）

| 码 | 含义 | 是否默认退全额 |
|---|---|---|
| `TASK_FAILED` | 任务失败自动退 | 全额 |
| `QUEUE_TIMEOUT` | 排队超时 | 全额 |
| `DUP_CHARGE` | 重复扣费 | 重复部分 |
| `QUALITY_REJECT` | 成片质量不可用（人工认定） | 全额或 50% |
| `POLICY_MISMATCH` | 生成内容违规被驳回且非用户主观恶意 | 全额 |
| `SERVICE_DOWN` | 平台故障 | 全额 |
| `GOODWILL` | 客诉补偿 | 由财务定 |
| `OTHER` | 其他（必填说明） | 手动 |

### B6.5 对账视图（`/admin/finance/reconcile`）

三列对齐的日报：
```
日期 | 用户侧：充值点数 / 消耗点数 / 退款点数 | 平台侧：供应商成本(元) / 收入(元) | 差异
```
- `消耗点数` 必须等于 Σ`settle`（按任务聚合）。
- `退款点数` 必须等于 Σ`refunds.status=completed`。
- `供应商成本` 来自 `provider_calls.cost_amount`，与 `cost_records` 月度账单核对，差异 >5% 告警。
- 任何一天出现"消耗 >0 但无对应 provider 调用"→ 说明结算逻辑有假成功，直接告警。

---

## B7 模型配置管理

### B7.1 字段表（`model_configs`）

| 字段 | 类型 | 说明 | 是否前端可见 |
|---|---|---|---|
| `id` | bigserial | — | 是 |
| `name` | varchar(80) | 内部名，如 `vision-primary` | 是 |
| `purpose` | varchar(24) | chat / vision / image / video / tts / lip_sync | 是 |
| `provider` | varchar(60) | deepseek / dashscope / volc / 其他 | 是 |
| `endpoint` | varchar(300) | 网关地址（不含密钥） | 是 |
| `model_name` | varchar(120) | 厂商模型标识 | 是 |
| `api_key_ref` | varchar(120) | **只存密钥引用**（环境变量名或 KMS 键），不存明文 | 否（只显示掩码状态） |
| `key_status` | varchar(20) | valid / invalid / expired / missing | 是（状态） |
| `key_masked` | varchar(40) | `sk-****9f3a` | 是 |
| `key_last_used_at` | timestamptz | 最近一次成功调用 | 是 |
| `quota_remaining` | numeric(14,2) | 供应商额度（人工录入或接口拉取） | 是 |
| `enabled` | bool | 是否参与路由 | 是 |
| `weight` | int | 同用途多模型的分流权重 | 是 |
| `fallback_model_id` | bigint | 失败切换目标 | 是 |
| `timeout_ms` | int | 单次调用超时 | 是 |
| `max_concurrency` | int | worker 侧并发上限 | 是 |
| `retry_policy` | jsonb | `{max_attempts, backoff_ms, retry_on:[429,500,502,504]}` | 是 |
| `input_limits` | jsonb | `{max_image_mb, max_images, max_video_sec, max_prompt_chars}` | 是 |
| `output_limits` | jsonb | `{max_tokens, formats:[mp4,html]}` | 是 |
| `cost_unit` | varchar(20) | token / image / second / call | 是 |
| `cost_per_unit` | numeric(12,4) | 单价（元） | 是 |
| `credits_price` | int | 用户侧扣点数 | 是 |
| `cancel_policy` | varchar(20) | full / half / none | 是 |
| `version` | int | 配置版本号 | 是 |
| `created_at` / `updated_at` | timestamptz | — | 是 |

### B7.2 密钥处理规则（写死）
- 数据库只存 `api_key_ref`（如 `env:VOLC_ARK_KEY`），真实密钥在环境变量/KMS。
- 接口返回永不含明文；掩码由后端生成 `sk-****` + 末 4 位。
- "测试连通性"由后端代发一次最小请求，只返回 `ok/fail + http_code + latency`，不返回响应体原文。
- 更换密钥走"密钥轮换"流程：写入新引用 → 测试 → 切流量 → 旧引用保留 24 小时 → 清理。全过程审计。

### B7.3 变更与回滚
- 每次保存写 `model_config_versions`（完整快照 + diff + 操作人 + 原因）。
- 回滚 = 用历史快照生成新版本（不物理回退，保证审计链完整）。
- 禁用生效时机：新任务不再路由到该模型；进行中任务继续（除非 `force_cancel_running=true`，需二次确认）。

### B7.4 路由规则（MVP 简化但要写清）
1. 按 `purpose` 取 `enabled=true` 的模型，按 `weight` 加权随机。
2. 失败且错误码在 `retry_policy.retry_on` 内 → 指数退避重试，最多 `max_attempts`。
3. 重试耗尽 → 切 `fallback_model_id`（仅 1 层，不做链式 fallback，避免雪崩）。
4. 全部不可用 → 任务 `failed/model_unavailable`，**不扣费**，并触发"全模型不可用"告警。
5. 熔断：某 provider 近 5 分钟失败率 >50% 且样本 ≥20 → 自动标记 `degraded`（只降权不禁用），后台红点提示。

---

## B8 模板与提示词管理

### B8.1 模板

| 维度 | 设计 |
|---|---|
| 类型 | `product_page`（详情页）、`cover`（封面）、`dh_script`（口播稿骨架）、`title`（标题句式） |
| 字段 | `code`（稳定标识）、`name`、`schema`（JSON：槽位定义 + 必填 + 长度 + 顺序）、`render_key`（服务端渲染函数名）、`preview_sample` |
| 槽位 | 每个槽位声明 `key / label / type(text|list|kv|price) / required / max_len / fallback` |
| 版本 | 只追加：模板每次发布生成新 `version`，任务记录 `template_version`，历史渲染不受影响 |
| 发布状态 | `draft → review → published → archived`（review 需第二人） |
| 是否可见 | `is_public`，用户端只出 published 且 public 的模板 |
| 与模型绑定 | `template.allowed_model_purposes`，防止图片模板绑到只有文本能力的模型 |
| 效果统计 | 使用量、生成成功率、平均耗时、用户"再生成一版"率（越高说明模板越不满意） |

### B8.2 提示词

| 维度 | 设计 |
|---|---|
| 版本 | `draft / canary / active / archived`，同一用途同时只能有 1 个 active |
| 灰度 | `canary_percent` 0–100，按 `hash(user_id) % 100` 稳定分桶（同一用户看到同一版本，避免抖动） |
| A/B | 两组各 50%，指标：结构校验通过率、用户复制率、再生成率、平均 token 成本；样本 <30 不显示结论 |
| 回滚 | 一键把上一版设为 active，旧 canary 置 archived |
| 变量 | 提示词模板只允许白名单变量（`{{title}}`、`{{price}}` 等），禁止自由拼接用户输入以外的内容，防注入 |

---

## B9 内容安全与合规

### B9.1 自动规则（任务成功后、导出前必过一道）

| 规则 | 检测对象 | 判定 | 动作 |
|---|---|---|---|
| 敏感词 | 标题/卖点/FAQ/口播稿 | 词库命中（分级：拦截/警告） | 拦截 → `policy_blocked`；警告 → 进人工队列 |
| 夸大宣传 | 文案 | 禁用词：最、第一、国家级、绝对、100%、治疗、根治 | 拦截并要求改文案（提示具体词） |
| 价格异常 | 结构化字段 | 价格为 0 / 负数 / 超同类 10 倍 / 与原文不一致 | 警告 + 人工确认 |
| 高风险类目 | 商品品类 + 文案 | 医疗、药品、保健、金融理财、教育培训承诺、烟草、成人用品 | 强制人工审核，未过不放行导出 |
| 侵权提示 | 图片 + 品牌词 | 识别到知名品牌 logo 而用户未声明授权 | 警告 + 人工确认 |
| 成人/暴力/政治 | 图片、视频帧 | 内容安全模型打分超阈值 | 直接冻结，不允许导出 |

原则：**自动规则只做"拦"和"转人工"，不做"自动放行高风险内容"**。

### B9.2 素材合规

| 项 | 要求 | 落库 |
|---|---|---|
| 真人视频授权 | 上传后必须勾选"我拥有该视频中人物的肖像使用授权"，否则不能提交 | `consents(type=face)` 记录 IP/UA/时间/素材 |
| 声音克隆授权 | 若用音频驱动，需单独勾选声音授权（与人脸分开） | `consents(type=voice)` |
| 图片版权 | 用户声明"我有权使用该图"；批量上传时统一勾选 | `assets.copyright_declared` |
| 删除请求 | 用户可申请删除素材与产物，7 个工作日内完成；被任务引用需先解除引用 | `asset_deletion_requests` |
| 存留期 | 原始视频 90 天自动清理（可配），产物按用户删除意愿保留 | 定时任务 |

### B9.3 人工审核流程

```
提交 → 自动规则
        ├ 通过 → published（可直接导出）
        ├ 警告 → pending_review（人工）
        └ 拦截 → rejected（用户可改后重提，不扣费重跑）

pending_review → approved / rejected(填规则依据) / frozen(涉侵权或违法)
rejected → 用户申诉 → appealing → 复核（换人）→ approved / 维持 rejected
frozen → 仅 super_admin 可解冻
```

SLA：待审队列 P95 < 30 分钟；超时告警；同一审核员 24 小时内不得复核自己判过的单。

---

## B10 数据看板（指标定义必须写死口径，否则每个管理员算出不同数）

### B10.1 今日核心卡（12 个）

| 指标 | 口径 | 数据来源 |
|---|---|---|
| 今日任务数 | `tasks.created_at::date = today` 全部状态 | `tasks` |
| 成功数 | 状态 `succeeded`（含 partial_success 计入成功但单列） | `tasks` |
| 失败数 | 状态 `failed` + `refunded` 中由失败触发的 | `tasks` |
| 失败率 | 失败数 / 已结束任务数（**分母不含进行中**，否则早高峰失败率永远偏高） | 计算 |
| 平均生成时长 | `running → completed` 的 P50/P95（毫秒） | `task_events` |
| 平均排队时长 | `queued → running` 的 P50/P95 | `task_events` |
| 预扣积分 | Σ`pre_deduct` 的冻结额（当日） | `wallet_transactions` |
| 实扣积分 | Σ`settle` 的实扣额（当日） | `wallet_transactions` |
| 退款积分 | Σ`refunds.completed`（当日，含自动与人工） | `refunds` |
| 单任务平均成本 | Σ`provider_calls.cost_amount` / 成功任务数（元，保留 4 位） | `provider_calls` |
| 模型调用成本 | 按 provider/purpose 分组的当日成本（元） | `provider_calls` |
| 毛利 | 收入（实扣点数 × 点单价）− 模型成本 − 支付手续费（MVP 先不计） | 计算 |

> **点数单价**：由套餐反推，如 4.99 元 / 100 点 ≈ 0.0499 元/点。必须存成配置项，不写死在代码里，否则调价就要发版。

### B10.2 三个下钻表（每张都能导出 CSV）

| 表 | 维度 | 列 |
|---|---|---|
| 失败原因分布 | 按 `failure_class` × `provider` × `model` | 次数、占比、平均耗时、是否自动退款 |
| 模板使用量 | 按 `template_id` + `version` | 使用次数、成功率、再生成率、平均成本 |
| 用户消耗排行 | 按 `user_id` | 用户（掩码）、任务数、消耗点数、退款点数、失败率、最近活跃 |

### B10.3 看板读取规则
- 指标一律"近实时"（5 分钟聚合缓存），页面上必须标"数据截至 HH:mm"，避免管理员拿 10:00 的数字质疑 10:30 的账。
- 成本类指标仅 `finance/super_admin` 可见（避免运营看到成本后去和用户谈价）。

---

## B11 告警机制

| 告警 | 触发条件（默认值，可配） | 级别 | 通知 | 处置动作 |
|---|---|---|---|---|
| 模型失败率超标 | 某 provider 近 15 分钟失败率 >20% 且样本 ≥20 | P1 | 站内 + 邮件 | 后台红点；自动降权；值班人确认是否熔断 |
| 排队时间过长 | P95 排队 >10 分钟持续 10 分钟 | P1 | 站内 | 提示扩容 worker；必要时暂停接单（返回 503 友好提示） |
| 供应商额度不足 | `quota_remaining` < 当日预估消耗 ×1.5 | P1 | 邮件 + 站内 | 提醒充值；接近 0 时自动降权并启用 fallback |
| API Key 无效 | 连续 3 次 401/403 | P0 | 电话/IM | 自动禁用该模型 + 切 fallback + 告警 |
| 退款异常 | 1 小时内退款笔数 > 日常均值 3 倍，或单笔 >500 点 | P0 | 财务 + super_admin | 冻结自动退款？否——先人工核查是否被刷 |
| 重复扣费风险 | 扫描发现同一 task 多条 pre_deduct，或 `settle` 但无 `pre_deduct` | P0 | 财务 + 技术 | 立即人工核账，暂停该任务相关结算 |
| 用户大量投诉 | 1 小时内 `feedback` 同类型 ≥5 条 | P1 | 运营 | 关联任务批量排查 |
| 内容审核积压 | `pending_review` 数量 >50 或最老单 >30 分钟 | P1 | 审核组 | 加人；临时提高自动通过阈值（谨慎） |
| 账务不平 | 日报对账差异 ≠ 0 | P0 | 财务 + super_admin | 出对账差异报告，人工逐笔 |
| 任务状态停滞 | `running` 超过 30 分钟无事件 | P1 | 技术 | 触发看门狗：查 provider 状态，必要时置 failed 并退款 |

告警实现 MVP 做法：一个定时任务（每 5 分钟）跑规则，写 `alerts` 表，后台顶部红点 + 邮件（SMTP）。不做 PagerDuty 集成。

---

## B12 数据库字段草案（后台 13 张表）

| 表 | 核心字段 | 用途 | 索引建议 |
|---|---|---|---|
| `admin_users` | `id`, `email` unique, `password_hash`, `role_id`, `status`(active/disabled), `two_factor_secret`, `last_login_at`, `created_at` | 后台账号与前台 users 解耦 | `email` unique；`role_id` |
| `admin_roles` | `id`, `code`(super_admin/ops/finance/reviewer/support/analyst), `name`, `description` | 角色定义 | `code` unique |
| `admin_permissions` | `id`, `role_id`, `resource`(task/finance/model…), `action`(read/write/approve), `scope`(all/own) | 权限矩阵落库，接口按此校验 | `(role_id, resource, action)` unique |
| `model_configs` | 见 B7.1 全字段 | 模型路由与开关 | `(purpose, enabled)`；`provider` |
| `model_config_versions` | `id`, `model_config_id`, `version`, `snapshot` jsonb, `diff` jsonb, `operator_id`, `reason`, `created_at` | 配置快照与回滚 | `(model_config_id, version)` unique |
| `provider_endpoints` | `id`, `provider`, `base_url`, `region`, `auth_type`, `key_ref`, `key_masked`, `key_status`, `quota_remaining`, `quota_updated_at`, `enabled` | 供应商接入点（多个 endpoint 可共用 provider） | `provider`；`(provider, enabled)` |
| `task_events` | `id`, `task_id`, `seq`, `event_type`(status_change/provider_call/refund/note), `from_status`, `to_status`, `actor_type`, `actor_id`, `payload` jsonb, `created_at` | 全链路时间线，排障核心 | `(task_id, seq)`；`(created_at)` |
| `cost_records` | `id`, `provider_call_id`, `task_id`, `purpose`, `units`, `unit_price`, `amount`, `currency`, `billing_period`(YYYY-MM), `created_at` | 成本归集与月度对账 | `(billing_period, provider)`；`task_id` |
| `refund_records` | `id`, `task_id`, `user_id`, `amount`, `reason_code`, `reason_text`, `mode`(auto/manual), `status`(pending/approved/rejected/completed), `requested_by`, `approved_by`, `idempotency_key` unique, `created_at`, `completed_at` | 退款单据 + 审批链 | `(task_id)` unique(auto)；`(status, created_at)` |
| `audit_logs` | `id`, `actor_type`, `actor_id`, `actor_role`, `action`, `resource`, `resource_id`, `before` jsonb, `after` jsonb, `ip`, `user_agent`, `result`, `created_at` | 追加型审计，不可删 | `(actor_id, created_at)`；`(resource, resource_id)`；`(created_at)` |
| `templates` | `id`, `type`, `code`, `name`, `version`, `status`, `schema` jsonb, `render_key`, `is_public`, `allowed_model_purposes` text[], `created_by`, `created_at` | 模板定义 | `(code, version)` unique；`(type, status)` |
| `prompt_versions` | `id`, `purpose`, `code`, `version`, `content` text, `variables` text[], `status`, `canary_percent`, `ab_group`, `created_by`, `created_at` | 提示词版本 | `(code, version)` unique；`(status)` |
| `content_reviews` | `id`, `task_id`, `result_id`, `risk_types` text[], `rule_hits` jsonb, `auto_score`, `status`(pending/approved/rejected/frozen/appealing), `reviewer_id`, `reason`, `reviewed_at`, `created_at` | 审核队列 | `(status, created_at)`；`task_id` |
| `asset_licenses` | `id`, `asset_id`, `user_id`, `type`(face/voice/copyright), `scope`, `declared_at`, `ip`, `evidence_object_key`, `revoked_at` | 授权留痕（与用户端 `consents` 合并实施即可） | `asset_id`；`(user_id, type)` |

补充：`alerts`（`id, rule_code, level, payload, status, created_at, acked_by, acked_at`）与 `feedback`（`id, user_id, task_id, type, content, status, created_at`）两张小表，P0 也要。

---

## B13 API 草案（后台）

通用：前缀 `/api/v1/admin`；全部要求 `admin` 会话 + 角色校验；写操作必须带 `X-Admin-Reason`（变更原因，写审计）；返回错误沿用 `{"error":{code,message,details}}`。

| 接口 | 权限 | 输入 | 输出 | 错误码 | 审计字段 |
|---|---|---|---|---|---|
| `GET /tasks` | 全部角色 | `status, kind, user_id, failure_class, provider, from, to, cursor, limit` | `{items:[...], next_cursor, aggregates:{count, failed, refunded}}` | 403/422 | 记查询条件（批量导出才记） |
| `GET /tasks/{id}` | 全部角色（脱敏分级） | — | 任务全字段 + `events[]` + `provider_calls[]` + `assets[]` + `accounting{}` | 404 | 查看原始素材记审计 |
| `POST /tasks/{id}/retry` | support/ops/super | `{reason, reuse_assets:true}` | `{new_task_id, status}` | 409 `not_retryable`、429 `retry_rate_limited` | before/after 状态、reason |
| `POST /tasks/{id}/cancel` | support/ops/super | `{reason}` | `{status, refund}` | 409 `not_cancellable` | 同上 |
| `POST /refunds` | finance/super | `{task_id, amount, reason_code, reason_text}` | `{refund_id, status}` | 402 `exceeds_paid`、409 `already_refunded`、403 | 金额、原因码、审批人 |
| `POST /refunds/{id}/approve` \| `/reject` | super | `{comment}` | `{status}` | 409 `already_decided` | 决定与理由 |
| `GET /wallet/transactions` | finance/analyst/super | `user_id, type, from, to, cursor` | `{items, next_cursor, totals}` | 403 | 导出记审计 |
| `POST /wallet/adjust` | super（>500 需二次确认） | `{user_id, amount, reason_code, note}` | `{transaction_id, balance_after}` | 409 `adjust_requires_approval`、422 | 全额记录 |
| `POST /models/{id}/toggle` | super | `{enabled, reason}` | `{id, enabled, version}` | 409 `no_valid_key` | 前后值 |
| `POST /models/{id}/test` | super/support | — | `{ok, http_code, latency_ms}` | 424 `provider_unreachable` | 记一次测试 |
| `POST /models/{id}/rollback` | super | `{to_version, reason}` | `{id, version}` | 404 | 前后版本 |
| `POST /templates` \| `/{id}/publish` \| `/{id}/rollback` | ops（发布需复核） | `{code, type, schema, ...}` | `{id, version, status}` | 422 `schema_invalid`、409 `already_published` | diff |
| `POST /prompts/{id}/canary` | ops/super | `{version_id, percent}` | `{status, percent}` | 422 `percent_range` | 灰度值 |
| `POST /reviews/{id}/decide` | reviewer（冻结需复核） | `{decision:approve|reject|freeze, reason, rule_refs[]}` | `{status}` | 409 `already_decided` | 判定 + 依据 |
| `DELETE /assets/{id}` | reviewer/super | `{reason, notify_user:true}` | `{status:"deleted"}` | 409 `referenced_by_running_task` | 引用任务列表快照 |
| `GET /reports/daily?date=` | finance/analyst/super | `date` | `{metrics, by_provider[], by_template[], by_user[]}` | 404 `no_data` | 导出记行数与文件名 |
| `GET /audit-logs` | super/analyst | `actor, action, resource, from, to, cursor` | `{items, next_cursor}` | 403 | 只读 |

约定补充：
- 所有列表接口返回 `aggregates`（当前筛选条件下的汇总），管理员不必导出后才看总数。
- 所有写接口在响应里回传 `audit_id`，便于前端显示"本次操作已记录"。
- 删除类接口一律软删 + `deleted_at`，30 天内可恢复。

---

## B14 MVP 优先级（后台）

**P0（没有就不能上线）**
1. 角色权限（5 档）+ 逐接口校验 + 审计日志
2. 任务列表 + 任务详情（时间线、供应商调用、四类失败归因）
3. 钱包流水 + 自动退款记录 + 重复扣费扫描
4. 人工退款（含原因码与审批阈值）
5. 模型启用/禁用（含密钥掩码与状态）
6. 首页 12 个指标（先固定口径）
7. 告警的 4 条 P0 规则（Key 失效、退款异常、重复扣费、账务不平）

**P1（上线后 1 个月）**
1. 模板版本管理 + 提示词灰度 A/B
2. 内容审核队列 + 申诉
3. 素材与版权台账（冻结/删除请求）
4. 供应商监控页（失败率、延迟、额度）
5. 日报导出 + 对账视图
6. 完整告警 10 条

**P2（后期）**
1. 运营活动、预算与赠送
2. 自助式报表拖拽
3. 多租户/组织
4. 供应商账单自动 API 对账
5. 工单系统
6. 大屏

---

## B15 验收标准（后台，可测试）

| # | 验收项 | 操作 | 期望 | 判定方式 |
|---|---|---|---|---|
| A1 | 按任务 ID 查全链路 | 输入任务号 | 展示状态链路、每次 provider 调用（含 `provider_task_id`、延迟、错误码）、预扣/实扣/退款三联、输入素材与输出结果 | 页面 + 接口 `GET /admin/tasks/{id}` 字段完整 |
| A2 | 能判断重复扣费 | 构造同 task 两条 `pre_deduct` | "重复扣费扫描"识别并列出，标红并提供"冲正"操作 | 扫描接口返回命中项 |
| A3 | 能手动退款并记录原因 | 财务对已失败任务退款 | 生成 `refund_records`（mode=manual, reason_code）；余额 +N；流水一条；审计一条；超额时进入待审批 | DB 三表联动检查 |
| A4 | 超额退款需审批 | 退 300 点（阈值 200） | 返回 `pending`，super_admin 审批后才执行 | 状态与余额变化时机 |
| A5 | 能禁用模型 | 禁用 vision 主模型 | 新任务不再路由到它；`model_config_versions` 新增一条；如无 fallback，任务 `failed/model_unavailable` 且**不扣费** | 提交任务验证 + 配置页版本号 |
| A6 | 能回滚模板 | 发布 v3 后回滚 v2 | 新任务使用 v2；v3 任务渲染不受影响 | 提交任务看 `template_version` |
| A7 | 能查看 Key 状态但不暴露密钥 | 打开模型配置 | 只看到 `sk-****9f3a`、`valid`、最近使用时间、额度；接口响应全文检索不到完整密钥 | 抓接口响应断言不含明文 |
| A8 | 能冻结侵权素材 | 审核页冻结某视频 | 素材 `quarantined`；引用它的作品下架；用户端不可再用；审计记录 | 双端口 + DB 状态 |
| A9 | 能导出日报 | 点导出 | 生成 CSV，含 12 指标 + 三张下钻表；导出动作审计（行数、文件名） | 文件+审计 |
| A10 | 管理员操作有日志 | 执行重试/退款/禁用 | `audit_logs` 有对应记录：actor、action、before/after、reason、ip | DB 查询 |
| A11 | 普通用户无法访问后台接口 | 用普通用户 Cookie 调 `GET /api/v1/admin/tasks` | 403 `admin_required`；用 ops 调退款接口 → 403 `forbidden_role` | 接口直测 |
| A12 | 端口隔离 | 普通端口访问 `/admin` | 404（已实现，回归测试） | 3000/3001 双端口 |
| A13 | 账务不平告警 | 手工制造"settle 但无 pre_deduct" | 5 分钟内产生 P0 告警并出现在待办 | 告警表 + 页面红点 |
| A14 | 只读角色不能写 | analyst 调任意 POST | 403；页面按钮不可见 | 接口 + UI |

---

# Part C 落地路线（按仓库现状排，可直接开 issue）

## C1 五个迭代

| 迭代 | 周期 | 目标 | 关键产出 | 验收 |
|---|---|---|---|---|
| **I1 账务与状态机地基** | 1.5 周 | 把"收费"这件事做对 | PG 迁移；`wallets` 拆可用/冻结；`wallet_transactions` 替代 `credit_ledger`；`tasks` 拆表；11 态状态机；`failure` 结构；补偿队列 | U1/U4/U5/U6/U7/U8 通过 |
| **I2 异步执行** | 1 周 | 不再在 web 进程跑模型 | Redis + RQ worker；任务投递/消费幂等；并发上限；超时与重试；看门狗 | U2/U12 通过；压测 20 并发不丢任务 |
| **I3 用户端闭环** | 1.5 周 | 任务中心可用 | `/tasks`、`/tasks/[id]`、失败分类 UI、扣费确认弹窗、取消与重试、导出面板 | U1–U11 全通过 + 截图验收 |
| **I4 后台 P0** | 2 周 | 能排障、能退款、能关模型 | 角色权限、任务详情时间线、财务页、退款审批、模型开关、审计、看板 12 指标 | A1–A14 通过 |
| **I5 合规与运营** | 1.5 周 | 上线前最后一公里 | 授权留痕、内容审核队列、素材冻结、模板/提示词版本、告警 10 条 | A6/A8 + 审核流程演练 |

**上线前必须解决的一个真问题**：数字人当前 `DIGITAL_HUMAN_PROVIDER=mock`，输出不是真口型。上线前必须接入一个支持 lip-sync 的真实供应商（国内可选火山/阿里/硅基等，需确认其"视频+音频→口型替换"接口与商用授权条款），否则这个功能应当**在用户端隐藏**，只保留详情页一条线。这是产品诚实性问题，不是技术问题。同理，详情页当前没有"场景图/模特图"生成，MVP 不要宣传有。

## C2 需要改动/新增的文件（对照现有仓库）

**后端**
- 改：`app/models/billing.py`（`CreditAccount` → `Wallet`，加 `frozen`）、`app/services/billing_service.py`（拆 `freeze/settle/refund`）、`app/models/ai_job.py`（拆 `tasks` 等）、`app/services/job_service.py`、`app/workflows/product_page/workflow.py`（接入新状态与失败分类）
- 新增：`app/models/task.py`、`app/models/asset.py`、`app/models/provider.py`、`app/models/audit.py`、`app/services/task_service.py`、`app/services/queue.py`（Redis 投递）、`app/workers/`（worker 入口）、`app/api/routes/tasks.py`、`app/api/routes/assets.py`、`app/api/routes/admin/*.py`、`alembic/versions/*`
- 配置：`app/core/config.py` 增 `redis_url`、`queue_name`、`worker_concurrency`、`queue_wait_timeout_seconds`、`point_unit_price`

**前端**
- 改：`app/(workspace)/dashboard`、`products`、`avatar`、`billing`、`credits`、`components/workspace-shell.tsx`（导航分组）
- 新增：`app/(workspace)/tasks/page.tsx`、`tasks/[id]/page.tsx`、`assets/page.tsx`、`works/page.tsx`、`help/page.tsx`、`components/{asset-uploader,task-card,task-progress-stepper,failure-dialog,credit-confirm-dialog,export-panel}.tsx`、`lib/use-task-polling.ts`
- 管理端（3001）：`app/admin/{tasks,users,finance,models,providers,templates,prompts,reviews,assets,audit,settings}/page.tsx` + `components/admin/*`

**基础设施**
- `docker-compose.yml`：postgres + redis + api + worker + web + minio
- 迁移脚本：SQLite → PG（一次性脚本，全量搬 `users/orders/product_pages`，`credit_ledger` 转 `wallet_transactions`）

## C3 主要风险与对策

| 风险 | 影响 | 对策 |
|---|---|---|
| 从"提交即扣"改成"预扣结算"，历史流水口径变了 | 对账对不上、用户余额看起来变了 | 迁移时把历史 `spend` 视为"已结算"，余额不变；上线当天出对账说明 |
| SQLite 上做的测试通过、切 PG 后行为不同（锁、事务隔离） | 并发扣费 bug 只在生产出现 | I1 完成后立刻在 PG 上跑并发压测（50 并发同账号扣费） |
| worker 与 web 双写状态竞态 | 任务卡在 running、退款不执行 | 状态迁移用条件更新 `UPDATE ... WHERE status = 'x'`（CAS），不看内存状态 |
| 数字人供应商无真口型能力 | 功能不可用却对外宣传 | 上线前跑 20 条真实素材验收；不达标就隐藏入口 |
| 合规审核没人 | 违规内容流出 | 自动规则先做拦截类（成人/暴力/政治），人工队列只在警告类启用；SLA 写清 |
| 成本失控 | 毛利为负 | 每次 provider 调用都写 `cost_records`；单任务成本 > 其点数价值 ×0.7 时告警 |
