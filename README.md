# 图语 · 内容工作台

面向商家的 AI 内容工作台：图做详情页，语做口播视频。包含账号登录、点数计费与模拟支付、数字人视频任务、商品详情页生成。商品详情页已接入真实多模态与文案模型：上传商品图后由视觉模型读图，再由大模型产出中文结构化文案，并渲染成可直接交付的详情页。

> 支付为**模拟支付**，仅用于演示和内部测试，不会真实扣款。数字人当前为演示 provider，不产出真实视频。

## 目录

```text
apps/
  api/     FastAPI + SQLAlchemy + Alembic + Celery
  web/     Next.js 15 App Router + Tailwind
infra/     Docker Compose（可选）
```

## 已实现的能力

- **账号体系**：注册 / 登录 / 退出 / 当前用户，账号名以字符串保存（可填邮箱或自定义账号）。密码使用 Argon2id，会话为服务端不透明 token，浏览器只保存 HttpOnly Cookie。登录与注册需先通过图形验证码（`CAPTCHA_ENABLED` 开关，默认开启）。
- **点数与订单**：`starter / creator / studio` 三档套餐；下单、模拟支付成功/失败、余额与不可变流水；生成任务按次扣点，失败自动退款。
- **商品详情页**：最多 9 张商品图上传；视觉模型逐张识别并合并事实；大模型输出标题、副标题、卖点、亮点、规格、FAQ 与分模块文案；支持结构化编辑、版本保存、预览与独立 HTML 导出（图片以 base64 内嵌，单文件可直接发送）。
- **数字人**：形象、画幅、口播稿校验，任务进度与历史、失败退款。当前 `MULTIMODAL`/数字人视频 provider 为演示实现，结果会明确标注为 demo。
- **任务与后台**：统一任务状态、步骤日志、进度、provider 记录；管理员可查看用户、订单、流水与任务。管理端与用户端按端口分离，只有管理端口能打开后台，用户端连同侧边栏入口一起没有。

## 技术栈

- 后端：FastAPI、SQLAlchemy 2、Pydantic 2、Alembic、Celery、Pillow、httpx
- 前端：Next.js 15、React 19、Tailwind CSS
- 数据库：本地默认 SQLite，可切换 PostgreSQL
- 模型：DeepSeek `deepseek-chat`（文案）+ 阿里云百炼 `qwen3-vl-plus`（视觉）

## 本地启动（SQLite，最快路径）

前置：Python 3.12+、Node.js 20+。无需 Docker、无需 PostgreSQL。

```powershell
# 1. 配置环境变量
Copy-Item .env.example .env
# 编辑 .env：填入 DEEPSEEK_API_KEY 与 DASHSCOPE_API_KEY
# 本地可直接使用 DATABASE_URL=sqlite:///./ai_studio.db

# 2. 后端
cd apps/api
py -3.14 -m pip install -e ".[dev]"
py -3.14 -m app.cli init-db
py -3.14 -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3. 前端（另开终端）
cd apps/web
npm install
npm run dev
```

打开 <http://localhost:3000>。Next.js 会把 `/api/v1/*` 代理到 `http://127.0.0.1:8000`，前后端同源，Cookie 可直接使用；需要时用 `API_INTERNAL_URL` 覆盖代理目标。

### 管理端（独立端口）

后台管理只在管理员端口出现，用户端 3000 上 `/admin` 直接 404，侧边栏也没有入口。两个端口跑的是同一份构建，按访问端口区分界面，所以启动命令只多一个进程：

```powershell
cd apps/web
npm run dev:admin     # 开发模式，管理端 http://localhost:3001
npm run start:admin   # 生产模式，管理端 http://localhost:3001
```

- 端口由 `.env` 的 `ADMIN_PORT` 决定（默认 `3001`），改端口后两个进程都要重启。
- 管理端入口：<http://localhost:3001/admin>，未登录会跳 `/admin/login`。
- 首次使用在 <http://localhost:3001/admin/register> 注册管理员，需要填 `.env` 里的邀请码 `ADMIN_INVITE_CODE`（默认 `tuyu-admin-2026`）。**上线前务必改成自己的值。**
- 管理员登录同样要过图形验证码；普通账号在管理端登录会被拒（403 `admin_required`）。
- 登录 / 注册页右上角有「用户端 / 管理端」切换，两个端口直接互跳；浏览器里残留普通账号时会显示是哪个账号登录着，并可一键退出。

### 导入示例商品（可选）

仓库自带 9 张商品图和 7 个 SKU 清单，运行一次即可生成 7 个示例详情页，并创建演示账号：

```powershell
cd apps/api
py -3.14 -m app.cli seed-showcase
```

- 演示账号：`demo@aistudio.com` / `Demo123456`
- 每个详情页消耗 10 点；余额不足 100 点时脚本会自动补 1000 点
- 已存在的 SKU 会跳过，可重复执行
- 图片会复制到 `apps/api/uploads/{user_id}/`，原始素材在 `apps/api/seed/showcase/`

## 真实模型配置

在根目录 `.env` 中配置：

```dotenv
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-...
DEEPSEEK_MODEL=deepseek-chat

MULTIMODAL_PROVIDER=dashscope
DASHSCOPE_API_KEY=sk-...
DASHSCOPE_VL_MODEL=qwen3-vl-plus
```

- 缺少密钥时，服务会自动回退到显式标注的 Mock provider，并在启动日志告警，不会静默伪装成真实生成。
- `GET /api/v1/providers` 可查看当前实际生效的 provider 及是否为 live。
- 换模型只需改 `.env`，无需改代码；任何 OpenAI 兼容的 Chat Completions 服务都可通过 `ChatCompletionsLLMProvider` 接入。

## 主要接口

所有业务接口位于 `/api/v1`，除注册/登录外均需会话 Cookie。

| 接口 | 作用 |
|---|---|
| `POST /auth/register`、`POST /auth/login`、`POST /auth/logout`、`GET /auth/me`、`GET /auth/captcha` | 账号与会话 |
| `POST /auth/admin-register`、`POST /auth/admin-login` | 管理员注册（需邀请码）/ 管理员登录 |
| `GET /credits/packages`、`GET /credits`、`POST /orders`、`GET /orders` | 套餐、余额、流水、订单 |
| `POST /orders/{id}/mock-payment` | 模拟支付，`{"outcome":"success"}` 或 `"failure"` |
| `POST /uploads/images` | 上传商品图（JPEG/PNG/WebP，单张 5MB） |
| `POST /product-images/analyze` | 多图识别，返回 facts 与识别说明（最多 9 张） |
| `POST /product-pages` | 同步生成详情页（`image_paths` 支持多图） |
| `POST /product-page-jobs`、`GET /tasks/{id}` | 异步生成与任务进度 |
| `GET /product-pages`、`GET/PUT /product-pages/{id}` | 列表、详情、结构化编辑 |
| `GET /product-pages/{id}/versions` | 版本历史 |
| `GET /product-pages/{id}/export.html?inline=1` | 导出单文件 HTML（图片内嵌） |
| `GET /providers` | 当前 provider 状态 |
| `GET /admin/users`、`/admin/orders`、`/admin/ledger`、`/admin/jobs` | 管理员列表 |

## 测试与构建

```powershell
cd apps/api
py -3.14 -m pytest

cd apps/web
npm run typecheck
npm run build
```

后端测试使用内存 SQLite，并通过 `tests/conftest.py` 强制 Mock provider，不会请求真实模型、不会产生费用。

## 用 Docker Compose（可选）

```powershell
Copy-Item .env.example .env
docker compose --env-file .env -f infra/docker-compose.yml up --build
```

Compose 会启动 PostgreSQL、Redis、API、Celery worker 与前端，并执行数据库迁移。生产环境请设置强密码、`SESSION_COOKIE_SECURE=true`，并配置 TLS。

## 已知边界

- 支付为模拟流程，未接入微信/支付宝/Stripe；上线收款需替换 `payment` provider 并补充回调验签。
- 数字人视频为演示实现，没有真实 TTS / 口型驱动；接入真实供应商时替换 `digital_human` provider。
- 视觉识别只依据图片可见信息，材质、成分、尺寸等不可见参数会标注「以商家实际标注为准」，不会编造。
- 商品详情页导出为独立 HTML；如需接入店铺系统，可在现有结构化 JSON 之上对接对应模板。
