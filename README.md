<p align="center">
  <img src="images/系统首页.png" alt="LifeOS V2.0 系统首页" width="100%" />
</p>

<h1 align="center">量化生活 · LifeOS V2.0</h1>

<p align="center">
  个人生活管理系统 —— 一站式管理健康、财务、生活方式、投资与日常提醒
</p>

<p align="center">
  <strong>版本：</strong> v2.0 ｜ <strong>状态：</strong> 活跃开发中
</p>

---

LifeOS 将个人生活的核心维度整合到一个统一平台：记录健康数据、掌控财务状况、整理生活方式、追踪投资表现，并通过通知中心自动推送到期提醒。所有数据存储在你自有的数据库中，可随时备份，隐私安全可控。

---

## 功能特性

### 健康中心

| 功能 | 说明 |
|---|---|
| 健康总览 | 聚合展示各项健康数据的看板，异常项高亮 |
| 睡眠体征 | 血压、心率、血氧、体温与睡眠时长追踪 |
| 健身运动 | 运动、饮食与身体指标三合一（体重 / BMI / 体脂，支持蓝牙体脂秤称重后自动写入） |
| 步数统计 | 按日 / 按月双视图，17 个时间段完整性检测，漏录自动弹窗提醒并可连续补录 |
| 体检指标 | 体检记录、指标面板与项目化追踪 |
| 用药跟踪 | 早 / 午 / 晚分餐次服药管理，购药记录与药品库存按粒实时扣减，低库存每日提醒 |
| 健康报告 | 近 7 / 30 / 90 天或自定义区间，自动汇总生成并可导出 PDF |

### 财务管理

| 功能 | 说明 |
|---|---|
| 财务总览 | 收支与债务概览、月度统计与趋势 |
| 购物记录 | 多平台购物账本，金额精确到分；支持导入 xlsx 购物明细，自动建立平台与账本并按规则归类 |
| 旅行开支 | 行程账本式记录，按行程生成旅行报告 |
| 账单管理 | 房租水电（住房、付款期次、押金、水电燃气、自动折算单日成本）、服务订阅、网贷借还三类账单统一管理；还款记录支持优惠抵扣，平台级容时（宽限期）与违约金日费率估算（仅预警不改账务） |
| 财务规划 | 未来资金安排与目标规划 |
| 债务管理 | 债务备忘录与还款明细，支持优惠金额与实付计算 |
| 财务报告 | 周期化收支分析，可导出 PDF |

### 生活方式

| 功能 | 说明 |
|---|---|
| 生活总览 | 物品、卡片与到期事项一站式汇总 |
| 物品追踪 | 个人物品登记与整理，保质期到期提醒 |
| 卡片管理 | 银行卡、电话卡维护；银行卡有效期阶梯提醒（≤90 天每月、最后 15 天每天）、还款日提醒；手机卡支持整月 / 按天两种月租扣费、充值 / 补扣流水、余额校准与余额不足提醒 |
| 生活报告 | 周期化生活数据汇总，可导出 PDF |

### 投资管理

| 功能 | 说明 |
|---|---|
| 投资总览 | 账户净值、入金出金与收益总览 |
| 外汇交易 | 资金流水（入金 / 出金 / 体验金）、持仓清单与交易日历，净值实时计算；支持导入 MT5 导出的 xlsx（交易明细 + 出入金，按唯一键增量去重） |
| 投资报告 | 周期化收益分析，可导出 PDF |

### 通知中心

| 功能 | 说明 |
|---|---|
| 消息列表 | 站内通知收件箱，正文保留多行排版与来源标记 |
| 提醒开关 | 按功能模块独立开关（财务 5 类 / 生活 5 类 / 健康 2 类） |
| 通知模板 | 自定义消息模板，支持占位符与多行结构化排版 |
| 渠道管理 | 多渠道配置，敏感字段加密存储；邮件渠道独立配置 |
| 定时提醒 | 每日定时扫描（`NOTIFY_SCAN_TIME`，默认 `00:00`）：服务订阅、水电燃气、房租、网贷 / 房贷（含容时提示与违约金估算）、债务、物品保质期、手机卡月租、话费余额不足、银行卡还款日、银行卡有效期、体检到期、药品低库存；每小时整点额外扫描逾期账单，每日 `00:30` 结算手机卡话费 |
| 发送日志 | 完整记录每次通知投递情况 |

### 系统功能

| 功能 | 说明 |
|---|---|
| 用户认证 | 注册 / 登录，JWT 双令牌（access 24 小时 + refresh 365 天；每次刷新滑动续期并轮换令牌，持续使用不掉线）；同一账号连续失败 5 次锁定 15 分钟，同一 IP 30 分钟内失败 10 次向管理员告警 |
| 安全审计 | 登录记录、失败原因与来源 IP 追踪（仅管理员） |
| 会话管理 | 在线设备查看与强制下线，会话删除后该令牌立即失效（仅管理员） |
| 账户设置 | 个人资料、登录账号与密码合并为单页；`/user-center` 为唯一入口，`/user-center/settings` 为旧链接重定向 |
| 系统设置 | 自定义系统 LOGO、标题及登录 / 注册页文案（仅管理员） |
| 数据备份 | 数据全量导出（JSON / SQL）与导入、定时备份计划与备份渠道管理（仅管理员） |
| 活动日志 | 全站操作审计，变更可追溯（仅管理员）；除人工新增 / 编辑 / 删除外，报告自动生成、提醒扫描、话费结算、定时备份、会话清理、体重秤采集等自动化任务同样留痕（类型「自动」） |
| 月度报告 | 每月 1 日凌晨自动为所有用户生成上月完整报告（健康 / 财务 / 生活 / 投资 / 旅行），生成时间由 `MONTHLY_REPORT_TIME` 配置；按「用户 + 周期 + 标题」幂等判重，重复执行或服务重启补跑不会产生重复报告 |

### 智能设备接入（可选）

| 设备 | 说明 |
|---|---|
| 蓝牙体脂秤 | 页面「健身运动 → 蓝牙称重」通过 Web Bluetooth 直连私有服务，称重稳定后写入当日体重 / BMI 与体成分（同一天后一次称重覆盖前一次），并记录活动日志；也保留后端进程内采集（`ENABLE_SCALE_COLLECTOR=true`） |

> 前端 Web Bluetooth 方案无需服务器蓝牙适配器，适合云服务器部署；要求 Chrome / Edge + HTTPS（或 localhost）。后端进程内采集默认关闭，无蓝牙适配器的服务器请保持关闭，不影响其他功能。

---

## 效果预览

### 系统首页

![系统首页](images/系统首页.png)

### 功能演示（GIF）

> 下列 GIF 均录制自在线演示站 <https://lifeos-eta-puce.vercel.app/>（账号 `demo` / 密码 `demo123456`，数据为内置 mock 数据）。每张为 6 帧滚动演示，体积约 125–280 KB。

**系统**

| 页面 | 演示 |
|---|---|
| 系统首页 | <img src="images/gifs/01-home.gif" width="420" /> |
| 通知中心 | <img src="images/gifs/02-notifications.gif" width="420" /> |
| 活动日志 | <img src="images/gifs/03-activity-logs.gif" width="420" /> |
| 安全审计 | <img src="images/gifs/04-login-audit.gif" width="420" /> |
| 会话管理 | <img src="images/gifs/05-sessions.gif" width="420" /> |
| 数据备份 | <img src="images/gifs/06-backup.gif" width="420" /> |
| 系统设置 | <img src="images/gifs/07-system-settings.gif" width="420" /> |

**健康中心**

| 页面 | 演示 |
|---|---|
| 健康总览 | <img src="images/gifs/08-health-overview.gif" width="420" /> |
| 睡眠体征 | <img src="images/gifs/09-vitals-sleep.gif" width="420" /> |
| 健身运动 | <img src="images/gifs/10-fitness.gif" width="420" /> |
| 步数统计 | <img src="images/gifs/11-steps.gif" width="420" /> |
| 体检指标 | <img src="images/gifs/12-checkup.gif" width="420" /> |
| 用药跟踪 | <img src="images/gifs/13-medication.gif" width="420" /> |
| 健康报告 | <img src="images/gifs/14-health-reports.gif" width="420" /> |

**财务中心**

| 页面 | 演示 |
|---|---|
| 财务总览 | <img src="images/gifs/15-finance-overview.gif" width="420" /> |
| 购物记录 | <img src="images/gifs/16-shopping.gif" width="420" /> |
| 旅行开支 | <img src="images/gifs/17-travel.gif" width="420" /> |
| 账单管理 | <img src="images/gifs/18-bills.gif" width="420" /> |
| 财务规划 | <img src="images/gifs/19-planning.gif" width="420" /> |
| 债务管理 | <img src="images/gifs/20-debts.gif" width="420" /> |
| 财务报告 | <img src="images/gifs/21-finance-reports.gif" width="420" /> |

**生活中心**

| 页面 | 演示 |
|---|---|
| 生活总览 | <img src="images/gifs/22-lifestyle-overview.gif" width="420" /> |
| 物品追踪 | <img src="images/gifs/23-items.gif" width="420" /> |
| 卡片管理 | <img src="images/gifs/24-cards.gif" width="420" /> |
| 生活报告 | <img src="images/gifs/25-lifestyle-reports.gif" width="420" /> |

**投资中心**

| 页面 | 演示 |
|---|---|
| 投资总览 | <img src="images/gifs/26-investment-overview.gif" width="420" /> |
| 外汇交易 | <img src="images/gifs/27-forex.gif" width="420" /> |
| 投资报告 | <img src="images/gifs/28-investment-reports.gif" width="420" /> |

---

## 技术栈

| 端 | 技术 |
|---|---|
| 后端 | Python 3 · FastAPI · SQLAlchemy · MySQL 8 |
| 前端 | React 19 · TypeScript · Vite · Tailwind CSS · shadcn/ui（Radix UI） |
| 移动端 | Flutter 3 · Dart 3 · go_router · Dio（Android，共用同一后端） |
| 认证 | JWT 双令牌（access + refresh，滑动续期 + 令牌轮换） |
| 图表 | Recharts |
| 主题 | next-themes（浅色 / 深色 / 跟随系统） |
| 报告导出 | PDF（ReportLab）· Excel 导入（openpyxl） |
| 任务调度 | APScheduler（每日提醒扫描、逾期小时扫描、话费结算、会话清理、定时备份） |
| 设备接入 | Web Bluetooth（浏览器直连体脂秤）· bleak（后端 BLE 采集，可选） |

---

## 项目结构

```
LifeOS2/
├── backend/             # 后端服务（FastAPI，端口 9515）
│   ├── app/             # 应用代码（模型 / 接口 / 服务 / 定时任务）
│   ├── alembic/         # 数据库迁移脚本
│   ├── tests/           # 后端测试
│   └── backups/         # 数据库备份归档（仅本地，不入库）
├── frontend/            # 前端应用（Vite，端口 9015）
│   └── src/             # 页面、组件与配置源码（src/demo/ 为演示 mock 数据层）
├── mobile/              # Flutter 移动端（Android，控制台构建 APK）
│   └── lib/             # core / features / shared / theme
├── docs/                # 设计与审计文档（按任务归档）
│   ├── APP2.0/          # 2.0 改版方案与 HTML 原型
│   ├── 移动端可行性研究/  # 移动端方案、排期与验收截图
│   ├── 部署与更新/        # 检查更新与服务器部署方案
│   ├── 架构加固二期/      # 金额精度与架构加固文档
│   └── 前端整合/          # 前端整合与 Vercel 部署记录
├── scripts/             # 发布脚本（构建 APK 并生成 android.json 清单）
├── images/              # README 配图
├── 说明文档.md           # 项目管理载体（规划 / 实施方案 / 进度记录）
└── README.md
```

> `backend/downloads/`、`backend/backups/`、`backend/uploads/`、`frontend/dist/`、`mobile/build/`
> 均为本地产物或含业务数据，已在 `.gitignore` 中排除；发布包由 `scripts/build_release_apk.ps1` 生成。

### 移动端（Flutter）

- 覆盖健康 / 财务 / 生活 / 投资 / 设置五个域，与网页端共用同一后端实例，在 App 内配置服务器地址即可。
- 页面采用 2.0 套件（摘要 → 分组 → 明细），域内栏目在 Tab 内切换不跳页；返回键回到健康首页，健康概览再按一次才退出应用。
- 列表与表单统一：日期 `MM-DD`、金额千分位、空值「—」、主操作固定在底栏；购物记录支持按分类筛选，手机号卡的操作收进卡片菜单。
- 账户设置：资料编辑在账户页（底栏保存），修改密码为独立子页；登录设备支持搜索、下线二次确认与 IP 脱敏。
- 系统字号自适应：全局把系统字号缩放钳制在 1.0~1.3，统计卡、账单、卡片余额等金额用等比缩放，大字号下不截断、不溢出。
- 交互细节：步数新增支持连续录入（保存后自动切下一时段）；账单详情、购物平台 / 分类维护等弹层用顶部拖拽手柄下滑关闭，不再放右上角关闭按钮。
- 版本与更新：优先从应用仓库 `apps.01iot.top` 检查并下载新版本（`/api/update/check`），仓库未上架或不可达时回退后端 `GET /api/v1/app/releases/android`；当前 1.0.10 / build 2020。
- 运行、构建与测试命令见 [mobile/README.md](mobile/README.md)；发布新包用 `scripts/build_release_apk.ps1`，见下方「移动端发布」。

### 移动端发布（局域网更新）

```powershell
# 构建 release APK，并原子写入 backend/downloads/android.json（versionCode 必须递增）
powershell -ExecutionPolicy Bypass -File scripts/build_release_apk.ps1 `
  -BuildNumber 2014 -VersionName "1.0.4" -Notes "更新说明"
```

- 产物：`backend/downloads/LifeOS-<版本>-<构建号>.apk` 与 `android.json`（版本号、SHA-256、体积、签名证书），均不入库。
- 分发：`GET /api/v1/app/releases/android` 返回清单，`GET /api/v1/downloads/<文件名>` 提供下载，App「检查更新」按 versionCode 比对。
- 校验：下载后按清单 SHA-256 校验；签名证书须与上一版一致，否则系统会拒绝覆盖安装。
- 架构：发布包只保留 ARM（`--target-platform android-arm64,android-arm`，并在 release 打包阶段排除残留的 x86/x86_64 库），真机通用；调试包不受影响，仍可在 x86_64 模拟器运行。
- 应用仓库：`apps.01iot.top` 是面向外网的统一分发渠道，客户端优先从这里检查更新；后台上传同一 APK 并「发布」后，`GET /api/update/check?packageName=com.lifeos.mobile&versionCode=<当前构建号>` 即返回新版本。
- 清单中的中文说明需用 UTF-8 写入；命令行直接传中文可能因 PowerShell 5 编码问题变成乱码，建议先从 UTF-8 文件读取再传参（如 `-Notes $notes`）。

---

## 本地快速开始

### 环境要求

| 依赖 | 版本 |
|---|---|
| Python | 3.10+ |
| Node.js | 20.19+（推荐 22 LTS） |
| MySQL | 8.0+ |

### 1. 启动后端（端口 9515）

```bash
cd backend

# 安装依赖
pip install -r requirements.txt

# 配置环境变量：复制 .env.example 为 .env，按需修改数据库连接与密钥
cp .env.example .env

# 建表/升级表结构：数据库为空库或需要更新结构时，先执行迁移（连接串取自 .env 的 DATABASE_URL）
python -m alembic upgrade head

# 启动服务
python -m uvicorn app.main:app --host 0.0.0.0 --port 9515 --reload
```

> 首次启动前**必须先执行 `python -m alembic upgrade head`** 建表；应用启动阶段只初始化通知渠道等基础数据，不再自动建表。**注册的第一个账号会自动成为管理员**，拥有「系统设置」的修改权限。
>
> `.env` 中的体重秤采集默认关闭（`ENABLE_SCALE_COLLECTOR=false`）；需要自动采集时再开启，并确保机器蓝牙可用。

### 2. 启动前端（端口 9015）

```bash
cd frontend
npm install
npm run dev
```

浏览器访问 `https://localhost:9015`，注册账号后即可开始使用。

> 前端已配置 `/api` 代理到后端；局域网设备可通过 `https://<局域网IP>:9015` 访问。

#### 本地 HTTPS 说明

Web Bluetooth（浏览器直连体重秤）要求「安全上下文」，`http://<局域网IP>` 不是安全上下文，浏览器会直接屏蔽 `navigator.bluetooth`。因此本地开发也走 HTTPS：

- 首次 `npm run dev` 会自动生成自签名证书到 `frontend/certs/`（已加入 `.gitignore`），SAN 自动覆盖 `localhost`、`127.0.0.1` 与当前物理网卡 IP；网卡 IP 变化后启动时自动重签
- 首次访问会提示「您的连接不是私密连接」，点击「高级 → 继续前往」即可，此时页面仍属安全上下文，Web Bluetooth 可用
- 想彻底消除警告：以管理员身份执行 `npm run cert:trust`（导入受信任根证书），之后完全退出并重启浏览器
- 后端仍以 HTTP 运行在 9515，由 Vite 代理转发，无需单独配置 HTTPS

### 3. 在线演示版（同一份前端 + VITE_DEMO=1）

演示版不再是独立源码副本，直接复用 `frontend/src`；内置模拟数据层（`frontend/src/demo/snapshot.json` + `mock-api.ts`）在启动阶段拦截 `/api/v1/*` 请求返回演示数据，**无需后端即可运行全部页面**。

```bash
cd frontend
npm install
VITE_DEMO=1 npm run dev        # 本地调试（端口 9015）
VITE_DEMO=1 npm run build      # 演示构建，产物输出到 dist/
npm run preview                # 预览构建产物
```

> Windows PowerShell 写法：`$env:VITE_DEMO="1"; npm run build`

- 演示账号：`demo`　密码：`demo123456`（注册入口已关闭）
- 新增 / 编辑 / 删除等写操作仅保存在浏览器 `localStorage`，刷新后仍保留；清除该站点的本地存储即可恢复初始演示数据
- 统计类数值来自内置快照，写操作后不会自动重算

### 4. 接口文档（可选）

后端启动后，可通过以下地址查看与调试接口：

- Swagger UI：`http://localhost:9515/docs`
- ReDoc：`http://localhost:9515/redoc`

---

## Vercel 在线演示部署

演示版是纯静态站点，无需数据库与后端服务。它与正式前端共用同一份源码，只靠环境变量开启 mock：

1. 在 Vercel 控制台 **Add New → Project**，导入本仓库（`ZeroOneCN/LifeOS2`）。
2. **Root Directory** 选择 `frontend`。
3. **Framework Preset** 选择 `Vite`；Build Command 为 `npm run build`，Output Directory 为 `dist`（`frontend/vercel.json` 已内置该配置与 SPA 路由重写）。
4. 在 **Environment Variables** 中添加 `VITE_DEMO` = `1`（Production 与 Preview 均需添加）。
5. 部署完成后访问生成的域名，使用演示账号 `demo` / `demo123456` 登录体验。

> ⚠️ **已有 Vercel 项目必须同步调整**：若原项目的 Root Directory 仍指向 `vercel-demo`，该目录已删除，部署会因构建目录不存在而失败——请改指 `frontend`，并补上 `VITE_DEMO=1`。反之，若 `frontend` 部署未设置 `VITE_DEMO`，站点会请求真实 `/api/v1`，在没有后端的环境下页面不可用。
>
> 演示数据由 `frontend/src/demo/snapshot.json` 提供，可按需替换；此后前端更新再无需要同步的第二份副本。

---

## 服务器部署方案

以下以 **Ubuntu 22.04 / Debian 12** 为例，介绍经典的单机部署架构：

```
用户浏览器
    │  HTTPS (443)
    ▼
Nginx ──┬── / 前端静态资源（frontend/dist 构建产物）
        │
        └── /api 反向代理
                 │  HTTP (9515)
                 ▼
            Uvicorn 后端（systemd 守护）
                 │
                 ▼
              MySQL（3306，仅本机监听）
```

### 服务器要求

- 系统：Ubuntu 22.04 / Debian 12（64 位）
- 配置：2 核 4G 起步（含 MySQL）
- 域名：可选（有域名可配置 HTTPS）

### 1. 基础环境

```bash
# 安装系统依赖
apt update
apt install -y python3 python3-venv python3-pip mysql-server nginx git

# 安装 Node.js
curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
apt install -y nodejs
```

### 2. 获取代码

```bash
git clone https://github.com/ZeroOneCN/LifeOS2.git /opt/lifeos
cd /opt/lifeos
```

### 3. 初始化数据库

```bash
systemctl enable --now mysql
mysql -uroot -p
```

```sql
CREATE DATABASE lifeos CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'lifeos'@'localhost' IDENTIFIED BY '你的强密码';
GRANT ALL PRIVILEGES ON lifeos.* TO 'lifeos'@'localhost';
FLUSH PRIVILEGES;
```

### 4. 部署后端

```bash
cd /opt/lifeos/backend

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
vim .env
```

`.env` 关键配置（生产环境务必修改）：

| 配置项 | 说明 |
|---|---|
| `DATABASE_URL` | 改为上一步创建的数据库账号连接串 |
| `JWT_SECRET_KEY` | 改为随机长字符串，禁止使用默认值 |
| `CORS_ALLOW_ALL` | 设为 `False`，并配置 `CORS_ORIGINS` 白名单 |
| `NOTIFICATION_ENC_KEY` | 渠道凭据加密密钥（Fernet），留空时首次启动自动生成并写回 `.env`；请妥善备份，丢失将无法解密已存凭据 |
| `NOTIFY_SCAN_TIME` | 每日提醒扫描时间（`HH:MM`），默认 `00:00` |
| `MONTHLY_REPORT_TIME` | 每月 1 日自动生成上月报告的时间（`HH:MM`），默认 `00:10` |
| `ENABLE_SCALE_COLLECTOR` | 后端蓝牙体脂秤采集开关，无蓝牙服务器保持 `false`（浏览器直连不受影响） |

创建 systemd 服务：

```ini
# /etc/systemd/system/lifeos.service
[Unit]
Description=LifeOS Backend
After=network.target mysql.service

[Service]
WorkingDirectory=/opt/lifeos/backend
ExecStart=/opt/lifeos/backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 9515
Restart=always
RestartSec=3
User=www-data

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now lifeos
```

### 5. 构建并部署前端

```bash
cd /opt/lifeos/frontend
npm ci
npm run build
```

### 6. 配置 Nginx

```nginx
# /etc/nginx/sites-available/lifeos
server {
    listen 80;
    server_name your-domain.com;

    root /opt/lifeos/frontend/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:9515;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
ln -s /etc/nginx/sites-available/lifeos /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
```

### 7. 启用 HTTPS（可选）

```bash
apt install -y certbot python3-certbot-nginx
certbot --nginx -d your-domain.com
```

### 8. 数据库自动备份

```bash
crontab -e
# 每日凌晨 3 点备份
0 3 * * * mysqldump -ulifeos -p'你的强密码' lifeos | gzip > /var/backups/lifeos_$(date +\%Y\%m\%d).sql.gz && find /var/backups -name "lifeos_*.sql.gz" -mtime +30 -delete
```

### 9. 部署验证清单

- [ ] 后端服务运行中：`systemctl status lifeos`，访问 `http://<IP>:9515/docs` 可打开接口文档
- [ ] 前端可访问：浏览器打开 `http://<IP>` 能正常登录使用
- [ ] 注册 / 登录、数据增删改查、报告导出均正常
- [ ] 通知提醒在设定时间正常触发（检查发送日志）
- [ ] HTTPS 证书有效（如已配置）
- [ ] 管理员进入「系统设置」，保存 LOGO 与标题后全站同步生效

> **内网 / 局域网部署**：若仅个人或家庭使用，可不启用 Nginx，直接以 `uvicorn ... --host 0.0.0.0 --port 9515` 运行后端、`npm run dev` 运行前端，并将 `CORS_ALLOW_ALL` 保持 `True` 即可。

---

## 注意事项

### 安全

- **生产环境必须修改 `JWT_SECRET_KEY`**，使用默认值存在严重安全隐患
- 生产环境建议将 `CORS_ALLOW_ALL` 设为 `False`，仅放行实际访问来源
- 数据库账号使用强密码，禁止使用 root 直连业务库
- 通知渠道的敏感凭据（如邮件密钥）经加密存储，请妥善保管 `NOTIFICATION_ENC_KEY`，丢失后将无法解密已存凭据
- `.env` 等环境变量文件一律不提交到版本库
- 品牌配置（LOGO / 标题）属全站公开读取项，请勿在其中填写敏感信息

### 数据

- **任何数据库结构变更、数据导入操作前，必须先创建备份**
- 数据库备份归档保留在 `backend/backups/`，不会同步到远程仓库
- 报告生成周期统一支持近 7 / 30 / 90 天与自定义起止日期；每月 1 日还会自动补充上月的完整月度报告
- 备份导出 / 导入会包含品牌配置（LOGO 以 base64 存于数据库）

### 运维

- 每日提醒扫描时间由 `.env` 的 `NOTIFY_SCAN_TIME`（`HH:MM`）决定，默认 `00:00`；逾期账单每小时整点额外扫描，手机卡话费每日 `00:30` 结算
- 各提醒功能默认关闭，需在「通知中心 → 提醒开关」按需逐项开启
- 过期会话每日 `03:00` 自动清理；登录有效期见「系统功能」（access 24 小时 + refresh 365 天滑动续期）
- 上月报告由月度调度器在每月 1 日 `MONTHLY_REPORT_TIME`（默认 `00:10`）自动生成，服务当天稍晚启动也会补跑；上述所有自动化操作均写入「活动日志」（类型「自动」）
- 服务器时区务必正确配置（提醒任务基于服务器本地时间）
- 数据库结构由 Alembic 迁移管理：部署或拉取新版本后先执行 `python -m alembic upgrade head`；新增表/字段改动统一写成迁移脚本，不再随启动自动建表
- 体重秤有两种接入方式：浏览器 Web Bluetooth 直连（无需服务器蓝牙，需 HTTPS）或后端进程内采集（`ENABLE_SCALE_COLLECTOR=true`，依赖服务器蓝牙适配器与 `bleak`，Windows 需 WinRT；无蓝牙时自动指数退避重试，不影响其他功能）
- 升级代码前先 `git pull` 并阅读变更记录

### 使用

- 所有删除操作均需二次确认，误删不可恢复
- 数据保存后页面实时刷新，无需手动刷新浏览器
- 步数等数据录入支持连续录入（Enter 保存并跳转下一时段）
- 系统 LOGO、标题与登录 / 注册页文案统一在「系统设置」维护（仅管理员）
- 界面为响应式布局，手机 / 平板浏览器可直接访问；窄屏下卡片头部的操作按钮支持横向滑动，不会被裁切

---

## 数据与隐私

- 所有业务数据存储在你自有的 MySQL 数据库中，服务器数据只属于你
- 数据库备份文件保留在本地归档目录，不纳入版本库
- 密钥、环境变量、本地临时文件均通过 `.gitignore` 排除
- 通知渠道的敏感凭据经加密后存储
- 本项目不收集、不上传任何用户行为数据

---

## 开发约定

- 代码变更遵循「先拉取、后修改、完成后提交推送」的流程，每步完成即提交
- 开发前先阅读根目录 `说明文档.md` 确认当前进度与要求，计划或进度变更时即时更新该文档
- 提交信息使用中文，描述清晰准确
- 前端遵循 shadcn/ui 组件规范，样式统一使用主题变量
- 所有 CRUD 操作需实现实时刷新，并展示主题样式 toast 提示
- 所有函数需添加函数级注释（功能描述、参数说明、返回值类型及用途）

---

## 许可证与声明

本项目为个人生活管理工具，代码与数据均归项目所有者所有。使用过程中产生的任何数据安全风险由使用者自行承担。
