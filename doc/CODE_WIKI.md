# Mountain Hut — Code Wiki

> 山屋餐桌预订系统 · Software Engineering II, PoliTo 2026/27, Team 13
>
> 本文档面向开发者，系统性说明仓库的整体架构、模块职责、关键类与函数、依赖关系以及运行方式。

---

## 目录

1. [项目概述](#1-项目概述)
2. [技术栈与依赖](#2-技术栈与依赖)
3. [整体架构](#3-整体架构)
4. [仓库目录结构](#4-仓库目录结构)
5. [后端详解](#5-后端详解)
   - 5.1 [应用入口与配置](#51-应用入口与配置)
   - 5.2 [数据库连接层](#52-数据库连接层)
   - 5.3 [中间件层](#53-中间件层)
   - 5.4 [路由层（API 端点）](#54-路由层api-端点)
   - 5.5 [控制器层](#55-控制器层)
   - 5.6 [服务层](#56-服务层)
   - 5.7 [仓储层](#57-仓储层)
   - 5.8 [数据模型（DAO / DTO / 枚举 / 错误）](#58-数据模型dao--dto--枚举--错误)
6. [前端详解](#6-前端详解)
   - 6.1 [入口、路由与主题](#61-入口路由与主题)
   - 6.2 [认证上下文（AuthContext）](#62-认证上下文authcontext)
   - 6.3 [API 客户端](#63-api-客户端)
   - 6.4 [页面（pages）](#64-页面pages)
   - 6.5 [通用组件（components）](#65-通用组件components)
   - 6.6 [工具函数（utils）](#66-工具函数utils)
7. [数据库设计与迁移](#7-数据库设计与迁移)
8. [关键业务流程](#8-关键业务流程)
9. [依赖关系图](#9-依赖关系图)
10. [运行方式](#10-运行方式)
11. [测试与 CI/CD](#11-测试与-cicd)
12. [代码质量与工程约定](#12-代码质量与工程约定)

---

## 1. 项目概述

**Mountain Hut** 是一套供山间小屋（mountain hut）使用的**餐桌预订管理系统**，支持三类角色：

| 角色 | 说明 | 典型功能 |
|---|---|---|
| **Hiker**（徒步者/顾客） | 自行注册的顾客 | 查询空闲、预订餐桌、管理（修改/取消）预订、浏览菜单 |
| **Employee**（员工） | 山屋工作人员 | 代客预订、配置服务时段与餐桌、监控入住率、管理菜单与菜品 |
| **Warden**（管理员） | 山屋负责人，权限与员工相同 | 同 Employee |

系统核心能力（对应课程用例 MH-xx）：

- **MH-01/42** 桌位分配与容量扣减：预订时按"尽量同坐一桌、否则最少拆分桌数"的算法分配座位。
- **MH-02** 服务时段与餐桌配置：员工自由定义日期、时间、餐次以及使用哪些餐桌。
- **MH-03** 预订确认邮件；**MH-06** 修改预订；**MH-08** 取消预订。
- **MH-04** 可用性查询（无需登录）：按时段返回容量、剩余座位、桌位布局。
- **MH-05** 团队特殊需求（过敏/饮食），逐条带过敏标记。
- **MH-07** 员工代客预订（新用户 / 已有用户 / 临时访客）。
- **MH-09** 整周排班复制。
- **MH-12** 入住率监控。
- **MH-13** 菜单/菜品管理与时段绑定。

---

## 2. 技术栈与依赖

### 后端（`server/`）

| 类别 | 选型 |
|---|---|
| Web 框架 | FastAPI |
| ASGI 服务器 | Uvicorn |
| ORM | SQLAlchemy 2.0（**异步**） |
| 数据库 | SQLite + `aiosqlite` |
| 数据校验 | Pydantic v2（`email-validator`、`pydantic-extra-types`、`phonenumbers`） |
| 鉴权 | PyJWT（HS256）|
| 邮件 | 标准库 `smtplib` + `EmailMessage`（Gmail SMTP） |
| 图片处理 | Pillow（校验）+ `aiofiles`（异步写盘） |
| 测试 | pytest、pytest-asyncio、httpx、pytest-cov |

依赖清单见 [requirements.txt](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/requirements.txt)（另有锁定版 `requirements-lock.txt`）。

### 前端（`client/`）

| 类别 | 选型 |
|---|---|
| 框架 | React 19 |
| 构建 | Vite 8 |
| 路由 | react-router 8 |
| UI 组件库 | Ant Design（antd 6）+ `@ant-design/icons` |
| 日期 | dayjs |
| 测试 | Playwright（端到端） |
| 代码规范 | ESLint |

依赖清单见 [package.json](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/package.json)。

---

## 3. 整体架构

项目采用**前后端分离 + 分层架构**。前端是单页应用（SPA），后端是异步的 FastAPI 服务，二者通过 `/api/*` 通信。

```mermaid
flowchart TB
    subgraph Client["前端 SPA (React + Vite, :5173)"]
        Pages["pages/* 页面"]
        Components["components/* 通用组件"]
        AuthCtx["AuthContext 会话"]
        ApiClient["api/api.js 请求客户端"]
        Pages --> ApiClient
        Pages --> AuthCtx
        Pages --> Components
    end

    subgraph Server["后端 (FastAPI + Uvicorn, :8000)"]
        Routes["routes/*  路由层"]
        Middleware["middleware/*  鉴权 & 全局错误"]
        Controllers["controllers/*  业务编排"]
        Services["service/*  mapper / booking / email / auth / error"]
        Repos["repositories/*  数据访问"]
        DAO["models/DAO  SQLAlchemy ORM"]
        DTO["models/DTO  Pydantic 校验模型"]
        Routes --> Middleware
        Routes --> Controllers
        Controllers --> Services
        Controllers --> Repos
        Repos --> Services
        Repos --> DAO
        Controllers --> DTO
        Routes --> DTO
    end

    DB[("SQLite\nmountainHut.sqlite")]
    SMTP["SMTP (Gmail)"]

    ApiClient -->|"HTTP /api/*"| Routes
    DAO --> DB
    Services --> SMTP
```

**分层职责：**

- **routes/**：只做 HTTP 层面的声明——路径、请求/响应模型、状态码、鉴权依赖；把请求转发给 controller。
- **controllers/**：业务编排层，负责组合仓储与纯服务函数，处理事务边界（`booking_lock` 等）。
- **service/**：无状态纯函数与通用能力（桌位分配、时间规则校验、DTO↔DAO 映射、JWT、邮件模板）。
- **repositories/**：封装 SQLAlchemy 异步会话与查询，是唯一直接读写数据库的层。
- **models/DAO**：SQLAlchemy ORM 表模型；**models/DTO**：Pydantic 边界模型（请求/响应/领域记录）。

---

## 4. 仓库目录结构

```
MountainHut/
├── client/                        # 前端 React + Vite
│   ├── src/
│   │   ├── api/api.js             # 统一请求封装
│   │   ├── auth/AuthContext.jsx   # 会话/登录上下文
│   │   ├── components/            # 通用组件
│   │   ├── pages/                 # 页面组件
│   │   ├── utils/                 # dayjs 日期、校验、课程排序
│   │   ├── App.jsx / main.jsx     # 路由与入口
│   │   └── index.css / App.css
│   ├── e2e/                       # Playwright 端到端测试
│   ├── nginx/default.conf         # 生产环境 Nginx 配置
│   ├── vite.config.js             # 开发代理 /api → :8000
│   └── playwright.config.js
├── server/                        # 后端 FastAPI
│   ├── main.py                    # 应用入口
│   ├── database.py                # 异步引擎 / 会话 / Base
│   ├── config/config.py           # 全局配置常量
│   ├── controllers/               # 业务编排
│   ├── routes/                    # API 路由
│   ├── repositories/              # 数据访问
│   ├── service/                   # 纯服务（mapper/booking/email/auth/error）
│   ├── middleware/                # auth_middleware / error_middleware
│   ├── models/
│   │   ├── DAO/                   # ORM 表模型
│   │   ├── DTO/                   # Pydantic 模型
│   │   ├── enum/                  # 枚举
│   │   └── error/                 # 应用异常族
│   ├── migrations/                # 编号 SQL 迁移（001~015）
│   ├── scripts/db_setup.py        # 迁移/初始化/播种 CLI
│   ├── tests/                     # unit + integration 测试
│   └── utils/security.py          # 密码哈希
├── deploy/supervisord.conf        # 容器内进程管理（backend + nginx）
├── doc/                           # API.md / api.yaml / sql.txt
├── Dockerfile                     # 多阶段构建（前端 + 后端 + Nginx）
├── docker-compose.yml             # 单容器编排
├── docker-compose.release.yml     # 拉取发布镜像
└── .github/workflows/             # CI：tests / docker-image / sonarcloud
```

---

## 5. 后端详解

### 5.1 应用入口与配置

**[main.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/main.py)**

- 创建 `FastAPI(title="Mountain Hut")` 实例。
- 注册 CORS 中间件：允许来源取自配置 `ORIGIN`（`http://localhost:3000`、`http://localhost:5173`），允许携带凭证与全部方法与头部。
- `GET /api/health`：健康检查，返回 `{"status": "ok"}`（Docker healthcheck 使用）。
- 挂载 6 个路由：`auth`、`reservations`、`slots`、`users`、`menus`、`images`。
- 注册全局异常处理器：`AppError` 与所有 `Exception` 都交给 `error_handler`。

> 注意：表结构**不由启动时创建**，而是由迁移脚本 `db_setup migrate` 建立，避免应用启动隐式改库。

**[config/config.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/config/config.py)**

集中式配置常量：

| 常量 | 含义 |
|---|---|
| `BASEURL = "/api/"` | 所有路由前缀 |
| `ROUTES` | 路由段名到完整前缀的映射（AUTH/RESERVATION/SLOT/USER/IMAGE/MENU） |
| `ORIGIN` | CORS 白名单 |
| `SECRET_KEY` | JWT 密钥，来自 `server/.env`；缺失时每次启动随机生成 |
| `ALGORITHM = "HS256"` | JWT 签名算法 |
| `TOKEN_LIFESPAN_HOURS = 24` | 登录 token 有效期 |
| `TOKEN_LIFESPAN_HOURS_FORGOT = 24` | 改密链接 token 有效期 |
| `FRONTEND_URL` | 邮件中链接使用的站点地址 |
| `MAX_IMAGE_SIZE / MAX_IMAGE_PIXELS / CHUNK_SIZE` | 图片上传限制（5MB / 2500 万像素 / 1MB 分块） |
| `UPLOAD_DIR` | 图片落盘目录 `uploads/images` |

启动时用 `load_dotenv` 读取 `server/.env`。

### 5.2 数据库连接层

**[database.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/database.py)**

- `DB_PATH`：默认 `server/mountainHut.sqlite`，可用环境变量 `DB_PATH` 覆盖（Docker 中为 `/data/mountainHut.sqlite`）。
- `DATABASE_URL = sqlite+aiosqlite:///...`，用 `create_async_engine` 创建**异步**引擎。
- `set_sqlite_pragma`：连接建立时执行 `PRAGMA foreign_keys=ON`，开启 SQLite 外键约束。
- `AsyncSessionLocal`：`async_sessionmaker`，`expire_on_commit=False`。
- `Base`：所有 ORM 模型的父类。
- `get_db()`：FastAPI 依赖，产出 `AsyncSession` 并在请求结束时关闭。
- `init_db() / drop_db() / reset_db()`：建表 / 删表 / 重建（导入 `server.models.DAO` 以注册所有表）。

### 5.3 中间件层

**[middleware/auth_middleware.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/middleware/auth_middleware.py)**

- `security = HTTPBearer()`：FastAPI 安全依赖，解析 `Authorization: Bearer <token>`。
- `authenticate_user(allowed_roles)`：返回一个依赖闭包，调用 `process_token` 校验 token 并校验角色，返回 `UserDAO`。
- `authenticate_forgot_password()`：返回依赖闭包，校验"改密用途"的 token（`process_token_forgot_password`）。

**[middleware/error_middleware.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/middleware/error_middleware.py)**

- `error_handler(request, exc)`：全局异常处理器。将任意异常经 `create_app_error` 归一为 `ErrorDTO`，再返回 `JSONResponse`（含 `code`、`message`、`name`）。

### 5.4 路由层（API 端点）

所有路由以 `/api` 为前缀。下表汇总全部端点、所需角色与处理函数。

#### 认证 `POST /api/auth`（[auth_routes.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/routes/auth_routes.py)）

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| POST | `/auth/register` | 公开 | 注册新 Hiker，返回 201 |
| POST | `/auth/login` | 公开 | 登录，返回 token + 用户信息；首登返回 `mustChangePassword` |
| POST | `/auth/recovery-password` | 公开 | 发送重置密码邮件（后台任务） |
| POST | `/auth/recovery-password/setPassword` | 改密 token | 设置新密码 |

#### 预订 `POST/GET/PUT/DELETE /api/reservations`（[res_routes.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/routes/res_routes.py)）

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| POST | `/reservations` | Hiker | 创建预订；`user_id` 来自 token，邮箱缺省回退账号邮箱 |
| POST | `/reservations/search` | Employee/Warden | 按多条件搜索预订 |
| POST | `/reservations/for-hiker` | Employee/Warden | 员工代客预订（MH-07） |
| GET | `/reservations/reference/{reference}` | Hiker/Employee/Warden | 按预订号查询（顾客仅能查自己的） |
| GET | `/reservations/user` | Hiker | 当前用户全部预订 |
| PUT | `/reservations/reference/{reference}/change` | Hiker | 修改预订（MH-06） |
| PUT | `/reservations/reference/{reference}/staff-change` | Employee/Warden | 员工修改预订（MH-13） |
| DELETE | `/reservations/reference/{reference}` | Hiker | 取消预订（MH-08） |

#### 时段与容量 `/api/slots`（[slot_routes.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/routes/slot_routes.py)）

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| POST | `/slots` | Employee/Warden | 创建/更新时段及餐桌配置（MH-02） |
| POST | `/slots/copy-week` | Employee/Warden | 复制一周排班到目标周（MH-09） |
| GET | `/slots` | 全部 | 按时段列出租期与餐桌 |
| GET | `/slots/availability` | 公开 | 按日期/时间/人数查询可用性（MH-04） |
| GET | `/slots/occupancy` | Employee/Warden | 全部时段入住率（MH-12） |
| GET | `/slots/{slot_id}/occupancy` | Employee/Warden | 单时段入住率 |
| GET | `/slots/{slot_id}/availability` | 公开 | 单时段可用性与桌位布局 |
| GET | `/slots/times` | Employee/Warden | 服务时段定义列表 |
| GET | `/slots/tables` | Employee/Warden | 餐桌定义列表 |

#### 用户 `/api/users`（[user_routes.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/routes/user_routes.py)）

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| GET | `/users/find` | Employee/Warden | 按姓名/邮箱/电话搜索 Hiker |

#### 菜单 `/api/menus`（[menu_routes.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/routes/menu_routes.py)）

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| GET | `/menus/allergenes` | 公开 | 过敏原列表 |
| POST | `/menus/dishes` | Employee/Warden | 批量新增/更新菜品 |
| POST | `/menus/dishes/search` | 公开 | 按 id 列表查询菜品 |
| POST | `/menus` | Employee/Warden | 新增/更新菜单 |
| GET | `/menus` | 公开 | 菜单列表 |
| GET | `/menus/{menu_id}` | 公开 | 菜单详情（含菜品） |

#### 图片 `/api/images`（[image_routes.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/routes/image_routes.py)）

| 方法 | 路径 | 角色 | 说明 |
|---|---|---|---|
| POST | `/images` | Employee/Warden | 上传图片 |
| GET | `/images/{image_id}` | 公开 | 下载/展示图片 |

> 更详细的事例与 JSON 响应格式见 [doc/API.md](file:///e:/Computer%20engineering/SEⅡ/MountainHut/doc/API.md) 与 [doc/api.yaml](file:///e:/Computer%20engineering/SEⅡ/MountainHut/doc/api.yaml)；运行时文档位于 `http://localhost:8000/docs`。

### 5.5 控制器层

#### [reservation_controller.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/controllers/reservation_controller.py) — 预订核心

- **全局锁 `booking_lock = asyncio.Lock()`**：在"检查空闲座位 → 写入预订"之间串行化，防止并发超卖（Docker 单进程内有效；多进程需迁移到数据库事务）。
- `generate_password()`：生成 12 位临时密码，去除易混淆字符（O/0、l/1）与符号。
- `confirm_by_mail(res, background_tasks, changed, cancelled)`：根据场景发送确认/变更/取消邮件；临时访客无邮箱则跳过。
- `ReservationController` 关键方法：
  - `_check_user(hiker_type, user_info)`：按 NEW/PRESENT/TEMPORARY 处理顾客身份，必要时创建账号。
  - `_check_slot_for_booking(two_hours_check, slot_id, user_id)`：校验时段存在、状态 OPEN、两小时规则、同一时段每顾客一条确认预订。
  - `_own_reservation(reference, user_id, role)`：越权保护——顾客仅能访问自己的预订。
  - `create_reservation(...)`：锁内校验容量 → `assign_tables_for_party` → 事务写入 → 发邮件。
  - `update_reservation(...)`：把修改当新预订处理，校验 48 小时修改截止。
  - `update_reservation_staff(...)`：员工修改，截止为时段开始前。
  - `delete_reservation(...)`：取消预订并释放座位（餐桌保留，`occupied_seats` 只统计 CONFIRMED）。
  - `create_reservation_for_hiker(...)`：员工代客下单，失败时回滚新建用户；新用户返回 `generated_password`。
  - `searchReservation(filter)`：委托仓储搜索。

#### [user_controller.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/controllers/user_controller.py) — 用户与认证

- `create_user`：强制角色为 Hiker，邮箱转小写去重，密码用 `hash_password` 哈希。
- `login_user`：校验密码；`first_login` 时返回改密用途 token；`must_change_password` 时正常登录会清除该标记。
- `find_user`、`get_user`、`delete_user`。
- `reset_password`：生成改密 token，设置 `must_change_password=True`，发邮件（失败则回滚标记）。
- `set_password`：校验改密 token 邮箱与账号一致，且处于首登或强制改密状态，然后更新密码。

#### [slot_controller.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/controllers/slot_controller.py) — 时段与餐桌

- `check_slot(slot)`：时区（拒绝带 UTC 偏移）、时间先后、服务时间不得为过去、桌名长度与去重、座位数>0。
- `setUpSlot(slot)`：锁内防重叠、校验桌容量一致、查找或创建时段、事务加入 SlotTable。
- `copyWeek(slots)`：校验全部属于同一周且未开始、同日内不重叠，再整周替换。
- 可用性/入住率方法委托 `ReservationRepository`。
- `get_list_time` / `get_list_table`：返回时段与餐桌定义。

#### [menu_controller.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/controllers/menu_controller.py) — 菜单与菜品

- `upsert_dish` / `upsert_menu`：写入后组装图片信息与过敏原，并向受影响的未来预订发送菜单变更邮件。
- `get_menu_list` / `get_menu` / `get_dishes` / `get_allergenes`：查询并在缺少图片时抛 `NotFoundError`。

#### [image_controller.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/controllers/image_controller.py) — 图片

- `recive_images(image)`：分块读取并限制大小；用 Pillow 校验格式（JPEG/PNG/WEBP）、像素上限与解压炸弹警告；随机文件名落盘，写入失败时回滚删除。
- `send_images(id)`：从磁盘返回 `FileResponse`。
- `get_images_info(id)`：返回图片元数据。

### 5.6 服务层

#### [service/auth_service.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/service/auth_service.py)

- `generate_token(user)`：签发登录 JWT（`sub=email`、`role`、24h 过期）。
- `generate_token_forgot_password(email)`：签发改密 JWT（`purpose=set_password`）。
- `process_token(auth_header, allowed_roles)`：解码并校验登录 token；拒绝改密 token；校验角色。
- `process_token_forgot_password(auth_header)`：只接受改密 token，且账号处于首登或强制改密状态。
- `extract_bearer_token(auth_header)`：解析 `Bearer <token>`。

#### [service/booking_service.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/service/booking_service.py) — 核心规则

- `validate_two_hour_rule(slot)`：预订须在时段开始前 ≥2 小时（以 Europe/Rome 计算，UTC 比较规避夏令时）。
- `validate_change_deadline(slot)`：顾客修改须在开始前 ≥48 小时。
- `validate_change_staff_deadline(slot)`：员工修改须在时段开始前。
- `check_time_employee_reservation(slot)`：员工可预订到时段开始。
- `assign_tables_for_party(slot, party_size)`：桌位分配算法。
  1. **能同桌则同桌**：在空闲座位≥人数的桌中选剩余座位最少的一张。
  2. **否则拆分**：以"最少桌数"为界，用动态规划（`sets[k][total]`）在候选集合中选择浪费座位最少的组合（避免大数据量下的组合爆炸）。
- `special_requirment_equal_DAO_DTO_list(...)`：比较需求列表是否等价（用于判断是否发变更邮件）。

#### [service/email_service.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/service/email_service.py)

- `information_email(email_type, content, background_tasks)`：把发信加入后台任务，响应不阻塞。
- `send_with_retry(...)`：失败后按 5s/10s 重试，最终失败仅写日志。
- 模板函数：`format_booking_email_text/html`、`format_new_user_email_text/html`、`format_change_password_request_text/html`、`format_change_menu_text/html`（HTML 与纯文本双版本，用户输入经 `escape` 防注入）。
- 发送函数：`send_booking_confirmation_email`、`send_password_to_user_email`、`send_reset_password_to_user_email`、`send_change_menu_email`，最终由 `sender_email` 通过 SMTP（`SMTP_HOST/PORT/EMAIL/PASSWORD`）发送。

#### [service/mapper_service.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/service/mapper_service.py)

DTO ↔ DAO 的转换中枢。代表函数：`userdao_to_responsedto`、`userdao_to_userdto`、`login_response`、`reservationDTO_to_response`、`slots_details_to_response`、`reservationEmailDto_to_email`、`reservationHikerCreate_to_reservationCreate`、`DishRecord_To_DishResponse`、`menuRecord_To_MenuResponse`、`create_error_dto` 等。

#### [service/error_service.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/service/error_service.py)

- `create_app_error(err)`：把任意异常归一为 `ErrorDTO`；`AppError`/带 `status` 的异常保留其状态码与消息，其余一律返回 500 且**不泄露**内部信息。

### 5.7 仓储层

所有仓储通过 `_get_session()` 复用传入会话或新建 `AsyncSessionLocal()`，用 `async with` 管理生命周期。

#### [reservation_repository.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/repositories/reservation_repository.py)

- 读：`get_time_slot`、`get_reservation_confirmed`、`get_slot_availability`、`get_slot_availability_by_date_time`、`get_slot_occupancy`、`get_slots_occupancy`、`get_reservation_by_reference`、`get_reservation_by_user_id`、`searchReservation`。
- 写（事务）：`transaction_add_reservation`、`transaction_update_reservation`、`transaction_cancel_reservation`。
- `_give_place_of_cancelled`：因 `uq_user_slot_reservation` 唯一约束，同一顾客重订同段前先移除已取消记录。
- 可用性计算基于模型属性 `available_seats / occupied_seats / free_seats`（仅统计 CONFIRMED）。

#### [slot_repository.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/repositories/slot_repository.py)

- `find_slot_time` / `find_overlapping_slot`（同日重叠检测，同时间段视为"重存"）。
- `find_table`（忽略大小写）、`add_table`、`add_slot_time`。
- `transaction_add_table`：为时段幂等地写入 SlotTable。
- `replace_week_schedule`：整周原子替换（该周存在 CONFIRMED 预订则拒绝）。
- `get_slot_time`（外连接，含无餐桌的时段）、`get_time`、`get_table`。

#### [user_repository.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/repositories/user_repository.py)

- `create_user`、`get_user_by_email`（忽略大小写）、`get_user`、`delete_user`。
- `get_user_by_field_hiker`：按姓名/邮箱/电话模糊搜索，电话只比较数字。
- `set_must_be_change`、`set_password`。

#### [menu_repository.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/repositories/menu_repository.py)

- `upsert_dish` / `insert_dish` / `update_dish`：菜品更新采用**影子副本**策略——若菜品被"过去时段"引用，则隐藏旧菜并插入新菜，再克隆受影响菜单，保证历史菜单不被改动。
- `upsert_menu` / `insert_menu` / `update_menu` / `clone_menu`：菜单变更只影响指定的未来时段（`forTimeSlots`，PO #59），固定/单点菜单切换时保持时段另一类菜单不被覆盖。
- `get_menu_list` / `get_menu` / `get_dishes` / `get_allergenes`。
- `find_reservation_dish` / `find_reservation_menu` + `compact_info_for_email`：找出受菜单变更影响、需发邮件的预订。

#### [image_repository.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/repositories/image_repository.py)

- `get_images_info(id)`、`save_image(image)`。

### 5.8 数据模型（DAO / DTO / 枚举 / 错误）

#### DAO（SQLAlchemy ORM 表模型）

| 模型 | 表 | 说明 |
|---|---|---|
| [UserDAO](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DAO/user.py) | `users` | 账号：邮箱唯一、密码哈希、角色、`must_change_password`、`first_login` 等 |
| [TableDAO](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DAO/table.py) | `tables` | 物理餐桌：编号、容量、区域 |
| [TimeSlotDAO / SlotTableDAO](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DAO/time_slot.py) | `time_slots` / `slot_tables` | 服务时段与"时段-餐桌容量"关联；含容量计算属性 |
| [ReservationDAO / ReservationTableAssignmentDAO / SpecialRequirementDAO](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DAO/reservation.py) | `reservations` 等 | 预订、座位分配、团队特殊需求 |
| [MenuDAO 系列](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DAO/menu.py) | `dishes`/`menus`/`allergenes`/`dish_allergen`/`menu_dish` | 菜单域 |
| [ImagesDAO](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DAO/image.py) | `images` | 图片元数据 |
| [HutInfoDAO](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DAO/hut_info.py) | `hut_info` | 山屋信息 |

关键模型细节：

- `ReservationDAO` 使用 `lazy="selectin"` 预加载关联（异步下避免懒加载报错）；`requirements`、`table_assignments` 用 `delete-orphan` 便于整体替换。
- `SlotTableDAO.free_seats = available_seats - occupied_seats`，`occupied_seats` 只累加 CONFIRMED 预订。
- `TimeSlotDAO` 的属性 `total_capacity / reserved_seats / remaining_seats` 是可用性计算的基石。

#### DTO（Pydantic v2）

- [user_dto.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DTO/user_dto.py)：`Phone`（默认 IT 区号、E164 格式）、`Name`（去空格约束）、`UserCreateDTO`、`UserLoginDTO/Response`、`SetPasswordDTO` 等。
- [reservation_dto.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DTO/reservation_dto.py)：`ReservationCreate/Update/UpdateStaff`、`ReservationHikerCreate`（含 `model_validator` 校验各身份必填字段）、`SlotAvailabilityResponse`、`SearchFilter` 等。
- [slot_dto.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DTO/slot_dto.py)：`SlotCreation`、`SlotResponse`、`SlotDetail`、`CopyWeekResponse` 等。
- [menu_dto.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/DTO/menu_dto.py)：`DishRequest/Response`、`MenuRequest/Response`、`ModifyDish`、`ReservationChangeMenuEmail` 等。
- 另有 `image_dto.py`、`table_dto.py`、`time_dto.py`、`error_dto.py`。

#### 枚举（[models/enum](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/enum)）

`UserType`（Hiker/Employee/Warden）、`HikerType`（New/Temporary/Present）、`ReservationStatus`（CONFIRMED/CANCELLED/COMPLETED/NO_SHOW）、`SlotStatus`（OPEN/CLOSED/CANCELLED）、`MealType`（Lunch/Dinner/Snack/Breakfast）、`DishCategory`、`DishAction/MenuTimeSlotAction`（ADD/CANCEL）、`ALLOWED_IMAGE_TYPES`。

#### 错误族（[models/error](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/models/error)）

`AppError`（基类，携带 `status` 与 `message`）派生：`BadRequestError(400)`、`UnauthorizedError(401)`、`ForbiddenError(403)`、`NotFoundError(404)`、`ConflictError(409)`、`UnprocessableContent(422)`、`UnsupportedError`（图片等不支持类型）。全局错误中间件据此生成统一响应。

#### 安全工具 [utils/security.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/utils/security.py)

- `hash_password`：PBKDF2-HMAC-SHA256、10 万次迭代、16 字节随机盐，存储为 `salt$hash`。
- `verify_password`：常量时间比较（`secrets.compare_digest`）。

---

## 6. 前端详解

### 6.1 入口、路由与主题

**[main.jsx](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/main.jsx)**：用 `createRoot` 挂载 `<App/>`，包裹 `StrictMode`。

**[App.jsx](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/App.jsx)**：

- 用 Ant Design `ConfigProvider` 定义"木色/暖石"主题（主色 `#7a4b2a`）。
- 组件树：`ConfigProvider` → `BrowserRouter` → `AuthProvider` → `ToastProvider` → `AccountMenu` + 懒加载页面（`Suspense`）。
- 路由表（`lazy` 代码分割）：

| 路径 | 页面 | 角色 |
|---|---|---|
| `/` `/login` `/register` `/forgot-password` | `HomePage`（按 `form` prop 切换表单） | 公开 |
| `/set-password` | `ResetPasswordPage` | 公开（改密 token） |
| `/home/:role` | `RoleHomePage` | 已登录 |
| `/employee/slots` | `EmployeeSlotConfigPage` | Employee/Warden |
| `/employee/menus` | `StaffMenuManagementPage` | Employee/Warden |
| `/employee/reservations/new` | `StaffReservationPage` | Employee/Warden |
| `/employee/occupancy` | `OccupancyPage` | Employee/Warden |
| `/customer/book-table` | `CustomerBookingPage` | Hiker |
| `/customer/reservations` | `CustomerReservationHistoryPage` | Hiker |
| `/availability` | `AvailabilityPage` | 公开/Hiker |
| `/meals` | `MealTimesAndMenuPage` | 公开/Hiker |
| `/404` 及 `*` | `NotFoundPage` / 重定向 | 全部 |

- `Pages()` 使用 `useLayoutEffect` 在路由切换时回到页面顶部。

### 6.2 认证上下文（AuthContext）

**[auth/AuthContext.jsx](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/auth/AuthContext.jsx)**

- `AuthProvider` 维护 `session`（含 `token` 与 `userProfile`），持久化到 `localStorage`（键 `mountainhut.auth`）。
- `signIn(token, user)`：构造会话、轮换山屋背景图（`HUT_PHOTOS`）、用 `startTransition` 切换。
- `signOut()` / `forgetStoredSession()`：清除会话（后者也被 `api.js` 在 401 时调用）。
- 用 CSS 变量 `--hut-photo` 在首帧前设置背景图。
- `useAuth()`：读取上下文，脱离 Provider 使用时抛错。

### 6.3 API 客户端

**[api/api.js](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/api/api.js)**

- `API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api'`（同源，交由 Vite/Nginx 代理）。
- `apiRequest(path, options)`：
  - 网络失败 → 抛出友好错误（山屋无法连接）。
  - 若响应 401 且带 `Authorization`，清除会话并跳转 `/login`（`skipAuthRedirect` 可跳过）。
  - 解析 JSON/文本；非 2xx 时抛出带 `status` 与 `fieldErrors` 的 `Error`（从 Pydantic 校验错误 `detail` 提取字段错误）。

### 6.4 页面（pages）

> 每个页面组件的职责、调用端点与所属角色如下。

| 页面 | 职责 | 主要端点 | 角色 |
|---|---|---|---|
| [HomePage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/HomePage.jsx) | 首页容器，用 `Segmented` 在登录/注册间切换，并承载忘记密码表单；已登录自动跳角色首页 | — | 公开 |
| [LoginPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/LoginPage.jsx) | 登录；首登跳 `/set-password`；带可用性搜索上下文时直达预订 | `POST /auth/login` | 公开 |
| [RegisterPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/RegisterPage.jsx) | 注册 Hiker；成功弹窗引导返回登录 | `POST /auth/register` | 公开 |
| [ForgotPasswordPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/ForgotPasswordPage.jsx) | 请求重置邮件，统一提示不暴露账号是否存在 | `POST /auth/recovery-password` | 公开 |
| [ResetPasswordPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/ResetPasswordPage.jsx) | 由 URL token 或 `sessionStorage` 临时 token 设置新密码 | `POST /auth/recovery-password/setPassword` | 公开 |
| [RoleHomePage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/RoleHomePage.jsx) | 角色仪表盘，按角色渲染功能卡片（Hiker/Employee/Warden） | — | 已登录 |
| [CustomerBookingPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/CustomerBookingPage.jsx) | 顾客四步预订（日期时间→人数→需求→联系方式），右侧实时摘要与菜单预览 | `GET /slots`、`GET /slots/{id}/availability`、`GET /menus/{id}`、`POST /menus/dishes/search`、`POST /reservations` | Hiker |
| [CustomerReservationHistoryPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/CustomerReservationHistoryPage.jsx) | 查看/修改/取消预订（修改受 48h 限制，取消须在开始前） | `GET /reservations/user`、`GET /slots`、`PUT .../change`、`DELETE ...` | Hiker |
| [AvailabilityPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/AvailabilityPage.jsx) | 按日期+人数查询空闲时段，选择后可预订/登录 | `GET /slots/availability` | 公开/Hiker |
| [MealTimesAndMenuPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/MealTimesAndMenuPage.jsx) | 按周/日浏览服务时段、菜单与菜品/过敏原 | `GET /slots/availability`、`GET /menus/{id}`、`POST /menus/dishes/search` | 公开/Hiker |
| [EmployeeSlotConfigPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/EmployeeSlotConfigPage.jsx) | 配置服务时段与餐桌（支持新建草稿、复制上周、整周复制） | `GET /slots/times`、`GET /slots/tables`、`GET /slots`、`POST /slots`、`POST /slots/copy-week` | Employee/Warden |
| [StaffMenuManagementPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/StaffMenuManagementPage.jsx) | 菜单构建器 + 菜品库；绑定未来时段；菜品图片/过敏原/富文本备注 | `GET /menus`、`POST /menus`、`POST /menus/dishes`、`POST /images`、`GET /slots` | Employee/Warden |
| [StaffReservationPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/StaffReservationPage.jsx) | 代客预订：已有顾客搜索 / 临时访客 / 新建账号（生成临时密码） | `GET /slots`、`GET /slots/{id}/availability`、`GET /users/find`、`POST /reservations/for-hiker` | Employee/Warden |
| [OccupancyPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/OccupancyPage.jsx) | 按日期查看各时段入住率与逐桌占用 | `GET /slots/occupancy` | Employee/Warden |
| [NotFoundPage](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/pages/NotFoundPage.jsx) | 404 页面 | — | 全部 |

### 6.5 通用组件（components）

| 组件 | 职责 |
|---|---|
| [AccountMenu](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/components/AccountMenu.jsx) | 顶部导航：品牌、按角色的快捷链接、账户头像下拉与登出；认证页不显示 |
| [ToastProvider](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/components/ToastProvider.jsx) | 全局通知（`useToast`）；成功/错误两种类型、自动超时与手动关闭、ARIA 可访问性 |
| [RequirementsEditor](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/components/RequirementsEditor.jsx) | 特殊需求编辑器：先问是否有过敏/饮食需求，再逐条添加并标记过敏；导出 `newRequirement`/`withIds`/`requirementsBody` |
| [DishDetailModal](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/components/DishDetailModal.jsx) | 菜品详情弹窗（图片、分类、价格、配料、过敏原）；`context=ALACARTE` 时显示价格 |
| [FormattedText](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/components/FormattedText.jsx) | 轻量 Markdown 渲染/编辑（粗体、斜体、列表、子项）；导出 `FormattedText`/`PlainText`/`FirstLine`/`FormattingTextArea`；自研解析避免 `dangerouslySetInnerHTML` XSS |

### 6.6 工具函数（utils）

- [slots.js](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/utils/slots.js)：日期/时间格式化（`formatDate`、`formatWeekRange`、`formatTimeRange`、`formatSlotLabel`）、`localDateString`（本地当天，避免 UTC 偏移）、`isAtLeast`（时限提示）。
- [validation.js](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/utils/validation.js)：共享邮箱正则 `emailPattern`。
- [courses.js](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/src/utils/courses.js)：`courseRank` 按上菜顺序排列菜品分类。

---

## 7. 数据库设计与迁移

### 7.1 表关系（简化 ER）

```mermaid
erDiagram
    users ||--o{ reservations : places
    users ||--o{ time_slots : creates
    time_slots ||--o{ slot_tables : contains
    tables ||--o{ slot_tables : used_in
    time_slots ||--o{ reservations : has
    reservations ||--o{ reservation_table_assignments : assigned
    slot_tables ||--o{ reservation_table_assignments : seating
    reservations ||--o{ special_requirements : requires
    menus ||--o{ menu_dish : includes
    dishes ||--o{ menu_dish : in
    dishes ||--o{ dish_allergen : has
    allergenes ||--o{ dish_allergen : tagged
    dishes }o--|| images : picture
    time_slots }o--|| menus : "menu_set / menu_carte"
```

**核心约束**

- `users.email` 唯一；`tables.table_number` 唯一。
- `reservations`：`uq_user_slot_reservation (user_id, slot_id)` —— 同一顾客同一时段仅一条预订。
- `reservation_table_assignments`：`uq_reservation_slot_table (reservation_id, slot_table_id)`。
- `slot_tables`：`uq_slot_table (slot_id, table_id)`。
- 全部外键 `ON DELETE CASCADE`（除 `created_by_id` 为 `SET NULL`），SQLite 连接层强制开启外键。

### 7.2 迁移机制

**[scripts/db_setup.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/scripts/db_setup.py)** 提供 CLI：

```
python -m server.scripts.db_setup <init|migrate|seed|reset|status>
```

- `migrate`：按文件名排序执行 `server/migrations/*.sql` 中未应用者，记录于 `schema_migrations` 表。
- `seed`：仅首次载入 `002_seed_data.sql`。
- `reset`：删表重建并（默认）播种。
- `status`：打印已应用迁移与各表行数。
- `init`：依据 ORM `Base.metadata` 建表。

**迁移清单（`server/migrations/`）**

| 编号 | 内容 |
|---|---|
| 001 | 初始 schema：hut_info、users、tables、time_slots、slot_tables、reservations、reservation_table_assignments |
| 002 | 示例数据（各角色测试账号等） |
| 003 | Sprint2 可用性相关迁移与种子 |
| 004 | `special_requirements` 表（MH-05）与数据迁移 |
| 005 | 删除 `reservations.special_requirements` 旧列 |
| 006 | `reservations.user_id` 改为可空（临时访客，重建表） |
| 007 | users 增加 `must_change_password` / `first_login`（重建表） |
| 008 | 重建丢失的索引 |
| 009 | `contact_email` 改为可选（重建表） |
| 010 | `tables.location` 区域名规整 |
| 011 | 演示数据 |
| 012 | 菜单域建表（dishes/menus/allergenes/关联表）+ 为 time_slots 增加 `menu_carte`/`menu_set` |
| 013 | 过敏原初始数据 |
| 014 | 修正 `updated_at` 列 |
| 015 | 移除 dishes.name / menus.name 的唯一约束（重建表） |

> SQLite 不支持直接删列/改约束，涉及此类变更的迁移采用"建新表 → 拷数据 → 删旧表 → 重命名"模式。

---

## 8. 关键业务流程

### 8.1 顾客预订（MH-01/03/42）

1. 前端选日期 → `GET /api/slots?date=` 取时段 → `GET /api/slots/{id}/availability?party_size=` 预览桌位。
2. `POST /api/reservations`（Hiker token）。`user_id`、缺省邮箱由服务端从 token 补全。
3. 控制器进入 `booking_lock` → `_check_slot_for_booking`（OPEN、两小时规则、同一时段唯一）→ 校验剩余座位 → `assign_tables_for_party` 分配 → `transaction_add_reservation` 提交。
4. 离开锁后 `confirm_by_mail` 通过后台任务发送确认邮件。

### 8.2 修改预订（MH-06）

- 锁内：确认状态为 CONFIRMED、`validate_change_deadline`（≥48h）、若换时段则重新校验新时段规则与空闲。
- `transaction_update_reservation` 同一事务内先释放旧座位（`delete-orphan`）再重新分配并提交；容量不足抛 `ConflictError` 且不提交。
- 邮件以 `changed=True` 发送。

### 8.3 取消预订（MH-08）

- 校验归属与 CONFIRMED 状态、`check_time_employee_reservation`（开始前才可取消）。
- `transaction_cancel_reservation` 仅置状态为 CANCELLED：记录保留在历史中，其座位因只统计 CONFIRMED 而自动释放。

### 8.4 员工代客预订（MH-07）

- `_check_user` 按 `HikerType`：NEW（创建账号 + 生成临时密码 + `first_login`）、PRESENT（按 id 取已有 Hiker）、TEMPORARY（无账号）。
- 员工预订不受两小时限制（`two_hours_check=False`），但须在时段开始前。
- 失败回滚新建用户；成功时可返回 `generated_password` 供员工转告。

### 8.5 菜单与菜品变更（MH-13 / PO #59）

- 菜品若被"过去时段"引用，则隐藏旧菜并插入新菜，克隆受影响菜单，冻结历史。
- 菜单变更只作用于指定的未来时段（`forTimeSlots`），其余时段保持原菜单。
- 变更后查找受影响预订并发送菜单变更邮件。

### 8.6 时段配置与整周复制（MH-02/MH-09）

- `setUpSlot`：防同日重叠、校验桌容量一致、查/建时段、幂等写 SlotTable。
- `copyWeek`：目标周未开始且无 CONFIRMED 预订时，`replace_week_schedule` 原子替换整周。

---

## 9. 依赖关系图

```mermaid
flowchart LR
    subgraph Routes["routes/"]
        R1[auth_routes] --> C1[UserController]
        R2[res_routes] --> C2[ReservationController]
        R3[slot_routes] --> C3[SlotController]
        R4[user_routes] --> C1
        R5[menu_routes] --> C4[MenuController]
        R6[image_routes] --> C5[ImageController]
    end

    C2 --> RR[ReservationRepository]
    C3 --> SR[SlotRepository]
    C3 --> RR
    C1 --> UR[UserRepository]
    C4 --> MR[MenuRepository]
    C4 --> IC[ImageController]
    C5 --> IR[ImageRepository]

    C2 --> BS[booking_service]
    RR --> BS
    MR --> BS
    C1 --> AS[auth_service]
    C2 --> MS[mapper_service]
    C3 --> MS
    C4 --> MS
    RR --> MS

    C2 --> ES[email_service]
    C1 --> ES
    C4 --> ES

    AS --> UR
    AS --> SEC[utils/security]

    RR --> DAO[models/DAO]
    SR --> DAO
    UR --> DAO
    MR --> DAO
    IR --> DAO
    DAO --> DB[(SQLite)]
```

**要点**

- 控制器与仓储之间存在双向引用（仓储调用 `booking_service` 做分配/时间校验；控制器调用仓储存取）。
- `mapper_service` 是跨层共享的纯函数集合，被控制器与仓储共同依赖。
- 鉴权依赖（`auth_middleware` → `auth_service` → `user_repository`）在请求进入控制器前完成。

---

## 10. 运行方式

### 10.1 本地开发

**后端**（PowerShell，需先建虚拟环境）：

```powershell
cd server
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd ..
python -m server.scripts.db_setup migrate     # 建库并载入示例数据
uvicorn server.main:app --reload
```

- API：`http://localhost:8000`，文档：`http://localhost:8000/docs`。

**前端**：

```powershell
cd client
npm install
npm run dev
```

- 应用：`http://localhost:5173`，`/api/*` 经 Vite 代理转发到 `:8000`（`VITE_BACKEND_URL` 可覆盖）。

**环境变量**（`server/.env`，可复制 `server/.env.example`）：

| 变量 | 用途 |
|---|---|
| `SECRET_KEY` | JWT 密钥（缺失则每次重启失效登录） |
| `SMTP_HOST/PORT/EMAIL/PASSWORD` | Gmail SMTP 发信配置 |
| `FRONTEND_URL` | 邮件链接站点地址 |
| `DB_PATH` | 数据库文件路径（Docker 为 `/data/mountainHut.sqlite`） |

**测试账号**（密码均为 `Password123!`）：warden@mountainhut.com、employee@mountainhut.com、hiker1/2/3@example.com。

### 10.2 Docker

单容器同时运行 Nginx（静态资源 + `/api` 反向代理）与 Uvicorn（后端），数据存于命名卷 `mountainhut-data`。

```powershell
docker compose -f docker-compose.release.yml pull   # 拉取发布镜像
docker compose -f docker-compose.release.yml up -d
```

- 访问 `http://localhost:3000`；容器启动时自动执行 `python -m server.scripts.db_setup migrate` 后再由 `supervisord` 拉起后端与 Nginx。
- 镜像构建见 [Dockerfile](file:///e:/Computer%20engineering/SEⅡ/MountainHut/Dockerfile)（多阶段：Node 构建前端 → Python 运行后端 + 静态资源）。
- 镜像发布：`ghcr.io/polito-se2-26-13/mountainhut` 与 `mountainhutteam13/mountainhut`（`main`→`latest`，`dev`→`dev`，并带 commit 标签）。

---

## 11. 测试与 CI/CD

### 11.1 后端测试

- 单元测试 [tests/unit](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/tests/unit)：桌位分配、预订规则、可用性规则、取消/修改单元、邮件服务、模型、鉴权单元等。
- 集成测试 [tests/integration](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/tests/integration)：鉴权、预订、取消、改约、员工预订、菜单管理、团队需求、整周复制、时段、种子数据等。
- [tests/conftest.py](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/tests/conftest.py)：`no_real_mail` 自动夹具 monkeypatch 掉真实发信。
- [pytest.ini](file:///e:/Computer%20engineering/SEⅡ/MountainHut/server/pytest.ini)：`asyncio_mode = auto`。
- 运行：`cd server; pytest`（覆盖率配置见 `.coveragerc`）。

### 11.2 前端端到端测试

- [client/e2e](file:///e:/Computer%20engineering/SEⅡ/MountainHut/client/e2e) 使用 Playwright（时间/占用/菜单变更/团队需求/整周复制等场景），自带启动前后端（端口 8100/5199），每次重置示例数据。
- 运行：`cd client; npx playwright install chromium; npm run e2e`。

### 11.3 CI/CD

| 工作流 | 作用 |
|---|---|
| [tests.yml](file:///e:/Computer%20engineering/SEⅡ/MountainHut/.github/workflows/tests.yml) | 运行后端测试 |
| [docker-image.yml](file:///e:/Computer%20engineering/SEⅡ/MountainHut/.github/workflows/docker-image.yml) | 构建并推送 Docker 镜像 |
| [sonarcloud.yml](file:///e:/Computer%20engineering/SEⅡ/MountainHut/.github/workflows/sonarcloud.yml) | SonarCloud 静态分析 |

---

## 12. 代码质量与工程约定

- **分支模型**：`main` 仅接收每个 sprint 末的 `dev` 合并；任务分支源自最新 `dev`，命名 `MH-<number>-<desc>`；PR 需他人审批 + 测试通过后合入 `dev`。
- **提交信息**以 YouTrack 卡片号开头（如 `MH-34 add slot API`）。
- **质量门禁**：SonarCloud（"Sonar way"）分析 `dev`/`main`/PR，与后端测试一起在 GitHub Actions 运行。
- **技术债策略**：每个 sprint 设专项任务偿还，优先修复 bug 与漏洞，详见 [TD_strategy.md](file:///e:/Computer%20engineering/SEⅡ/MountainHut/TD_strategy.md)。
- **许可证**：GPL-3.0（见 [LICENSE](file:///e:/Computer%20engineering/SEⅡ/MountainHut/LICENSE)）。

### 已知设计权衡（供维护参考）

- `booking_lock` 为**单进程内的 `asyncio.Lock`**：在 Docker 单进程部署下有效；若水平扩展为多进程，需改用数据库级互斥（如 SQLite `BEGIN IMMEDIATE`）。
- 时区处理统一以 `Europe/Rome` 为准，比较时转换到 UTC，规避夏令时跳变。
- 邮件发送为"响应后后台任务 + 重试"，失败只记日志，不影响主流程结果。
- 菜单变更采用影子副本以保护历史菜单，代价是数据量随变更增长。
