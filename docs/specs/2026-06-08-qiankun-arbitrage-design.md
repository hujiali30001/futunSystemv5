# 乾坤超级套利系统 — 完整设计文档 v2.0

> v2.0 | 2026-06-08 | 参考 BasisPoint, algo-arbitrage, freqtrade, hummingbot | 全量爬取分析

---

## 目录

1. 系统概述与业务模型 | 2. 技术选型 | 3. 整体架构 | 4. 数据标准化层
5. 数据库设计(19表) | 6. Redis缓存策略 | 7. API接口(100+端点)
8. Celery规则引擎(7 Worker) | 9. ccxt适配器层 | 10. 风控体系(4层)
11. 前端组件树 | 12. 通知体系 | 13. 用户角色权限 | 14. 监控运维
15. 测试策略 | 16. 灾难恢复 | 17. 增强功能(15项) | 18. 部署方案 | 19. 开发阶段

---

## 一、系统概述

乾坤超级套利系统是一套**加密货币期现/期期跨交易所套利自动化交易平台**。

**核心流程**：行情监控选择交易对 → 模板启动 → 创建40+字段规则 → 控制台运行 → 系统500ms监控差价 → 达到条件同时对冲开仓 → 差价回归清仓止盈 → 风控巡检自动减仓。

**套利类型**：期现(U本位合约vs现货) / 期期(U本位合约vsU本位合约) / 现期(现货vsU本位合约)

**支持交易所**：Binance(币安) / Bybit / Gate / Bitget / OKX(欧易)

**双端系统**：用户端(交易者) + 管理端(客户管理/公告/风控/审计)

---

## 二、技术选型

| 层级 | 选型 | 理由 |
|------|------|------|
| 后端语言 | Python 3.11+ | ccxt 最成熟；async 交易引擎强项；pandas 直接做统计报表 |
| 后端框架 | FastAPI | 原生 async；WebSocket 一等支持；自动 OpenAPI 文档；性能接近 Node.js |
| 交易所库 | ccxt 4.x | 统一封装5家交易所 API；WebSocket 实时行情；统一认证/限频 |
| 任务队列 | Celery + Redis | 行情采集/规则引擎/风控巡检的可靠异步调度 |
| 前端 | Vue 3 + Vite + TypeScript | 与原系统一致；Element Plus 直接满足 90% UI |
| UI 组件 | Element Plus 2.x | 企业级中后台组件库 |
| 图表 | ECharts 5.x | 差价曲线/收益趋势/盘口图 |
| 数据库 | PostgreSQL 16 | 金融数据需强 ACID；JSONB 存梯度配置；时序分区表 |
| 缓存 | Redis 7 | 实时行情 PubSub；Celery broker；热点数据缓存 |
| 反向代理 | Nginx | 静态资源 + 反向代理 + WebSocket 升级 + API 限流 |
| 部署 | Docker Compose | 14 个服务一键编排 |
| 日志 | structlog | 结构化 JSON，方便 ELK 采集 |
| 监控 | Prometheus + Grafana | 系统指标 + 业务指标可视化 |
| 测试 | pytest + Playwright | 后端单元/集成 + 前端 E2E |

**为什么不选 Node.js**：ccxt Python 版远成熟于 JS 版；pandas/numpy 统计天然优势；Celery 无 Node.js 对等替代品。

**为什么不选 Go**：ccxt 没有 Go 版本，需要逐个交易所手写 API 对接（多花 3-4 个月）。

---

## 三、整体架构

```
Nginx (80/443)
  /          -> 用户端 (Vue 3 SPA)
  /admin/    -> 管理端 (Vue 3 SPA)
  /api/v1/   -> FastAPI (uvicorn, 4 workers)
  /ws/       -> FastAPI WebSocket (独立进程)
  /health    -> 健康检查端点
  /metrics   -> Prometheus 指标

FastAPI <--> Redis 7 (缓存 + PubSub + Celery Broker)
FastAPI <--> PostgreSQL 16 (持久化)

Celery Workers (7个):
  Market Collector   500ms   行情采集 + 差价 + 资金费APR + Redis写入
  Rule Engine        500ms   决策树 + 开仓 + 清仓 + 调仓
  Risk Monitor       2s      爆率/保证金率/减仓巡检
  Order Sync         5s      交易所订单状态同步
  Data Backfill      60s     Redis批量写入PG
  Contract Health    300s    检测合约下架/暂停
  Exchange Health    60s     交易所API可达性 + 延迟

Celery --> ccxt 统一适配器层:
  SymbolNormalizer (币种符号标准化)
  RateLimiter (交易所限频控制)
  CircuitBreaker (熔断保护)
  Binance / Bybit / Gate / Bitget / OKX

Prometheus + Grafana + AlertManager (监控告警)
```

**设计原则**：
- 前后分离，REST + WebSocket 双通道，前端纯静态可 CDN
- Worker 分离，不阻塞 API 响应
- 行情缓存 Redis(TTL=2s)，历史存 PG(10s 粒度，7天清理)
- 仓位/状态从交易所**实时查询**，不本地缓存
- API 密钥 AES-256-GCM 加密存储
- 幂等下单，防重复
- 熔断保护，避免无效请求堆积

---

## 四、数据标准化层

### 4.1 币种符号映射

不同交易所同一币种不同符号：

| 通用符号 | 币安 | Bybit | Gate | Bitget | OKX |
|----------|------|-------|------|--------|-----|
| BTC/USDT | BTCUSDT | BTCUSDT | BTC_USDT | BTCUSDT_UMCBL | BTC-USDT-SWAP |
| ETH/USDT | ETHUSDT | ETHUSDT | ETH_USDT | ETHUSDT_UMCBL | ETH-USDT-SWAP |

系统内部统一使用 `BTC/USDT` 格式，通过 **SymbolNormalizer** 转为各交易所实际符号。

### 4.2 合约健康监控

每 5 分钟检测活跃交易对是否被交易所下架/暂停交易，自动通知管理员。

### 4.3 交易所维护窗口

检测到交易所不可用时，自动暂停该交易所所有关联规则。

---

## 五、数据库设计（19 张表）

### 表清单

```
users / api_keys (AES加密) / arbitrage_templates / arbitrage_rules (核心)
rule_messages / market_snapshots (时序分区) / hedging_orders
deposit_withdraw_records / loan_records / announcements / announcement_reads
operation_logs / audit_logs / system_configs
parent_accounts / user_quotas / symbol_mappings / symbol_health
```

### 核心表：arbitrage_rules (50+字段)

**交易配置**：long/short_exchange, long/short_trade_type(linear/inverse/spot), long/short_account, long/short_api_key_id, long/short_symbol

**手续费**：long_open_fee, short_open_fee, long_close_fee, short_close_fee (DECIMAL 10,6)

**杠杆与资金费**：long_leverage, short_leverage, funding_settle_mode, net_funding_req_open, min_funding_rate, max_funding_rate, net_funding_keep_close

**对冲参数**：hedge_total_amount(DECIMAL 30,8), hedge_spread_pct, min_hedge_amount, clear_spread_pct, max_hedge_amount, max_slippage_pct, open_amount_mode(fixed/orderbook/gradient), clear_amount_mode

**风险控制**：idle_auto_close_min, near_liq_reduce_pct, liq_safe_distance_pct, liq_redundancy_pct, orderbook_spread_req_pct, near_liq_alert_pct, ban_open_liq_rate_pct, keep_clear_ban_open_sec, keep_open_ban_clear_sec

**梯度配置(JSONB)**：gradient_hedge_config [{spread_pct, amount}], gradient_clear_config [{spread_pct, amount_pct}]

**状态统计**：status(running/monitoring/suspended/stopped/closed/initializing), total_profit(DECIMAL 30,8), total_trades, win_trades, idempotency_key

### 时序分区表：market_snapshots

PostgreSQL 声明式分区，按天分区。保留 7 天自动 DETACH + DROP。字段包含 funding_apr_long/short (年化资金费率)。

### 用户额度：user_quotas
max_position_amount / max_daily_trade_amount / max_rules_count / trading_ip_whitelist(TEXT[]) / platform_fee_rate / profit_sharing_rate

---

## 六、Redis 缓存策略

### Key/TTL 设计

| Key 模式 | 结构 | TTL | 说明 |
|---------|------|-----|------|
| market:{sym}:{long}:{short} | Hash | 2s | 最新行情(价格/差价/盘口) |
| market:active_symbols | Set | 无 | 活跃交易对集合 |
| rule:{id}:status | Hash | 10s | 规则实时状态 |
| rule:{id}:positions | Hash | 5s | 持仓快照 |
| user:{id}:permissions | String | 300s | 权限缓存 |
| rate_limit:{ex}:{ep} | String | 按需 | 交易所限频计数(令牌桶) |
| circuit:{exchange} | String | 按策略 | 熔断器状态 |
| lock:rule:{id} | String | 30s | 规则操作分布式锁 |
| exchange:{name}:health | String | 60s | 交易所健康(延迟/状态) |

### PubSub 频道

| 频道 | 发布者 | 订阅者 | 频率 |
|------|--------|--------|------|
| market:update | Market Collector | WebSocket Server | 500ms |
| rule:{id}:update | Rule Engine | WebSocket Server | 500ms |
| console:summary | Rule Engine | WebSocket Server | 1s |
| alert:{level} | Risk Monitor | Notification Service | 按事件 |
| config:reload | Admin API | All Workers | 按需 |

### WebSocket 连接管理
- 心跳：30s ping/pong，60s 无响应断开
- 前端自动重连：指数退避 1s/2s/4s/8s, max 30s
- 单用户最多 5 个并发连接
- 优雅关闭：收到 SIGTERM 后等待消息发完再断开

---

## 七、API 接口设计（100+ 端点）

### 通用约定
- 前缀 `/api/v1`，JWT Bearer 认证
- 分页 `?page=1&page_size=20`
- 请求带 `X-Request-ID` (链路追踪)，幂等操作带 `Idempotency-Key`
- 限流：用户端 60 req/min，管理端 120 req/min
- 响应格式：`{code: 0, msg: "ok", data: ..., request_id: "uuid"}`
- 错误格式：`{code: 40001, msg: "...", data: null, request_id: "uuid"}`

### 认证模块
```
POST /api/v1/auth/login              # 登录(username, password, captchaVerification)
POST /api/v1/auth/captcha/get        # 获取验证码
POST /api/v1/auth/captcha/check      # 校验验证码
GET  /api/v1/auth/user-info          # 当前用户 + 菜单权限
POST /api/v1/auth/logout
POST /api/v1/auth/refresh-token      # 刷新Token
```

### 行情监控
```
GET  /api/v1/market/snapshots        # 行情列表(分页+筛选)
WS   /api/v1/ws/market               # 实时行情推送(500ms)
GET  /api/v1/market/spread-chart     # 差价曲线(ECharts数据)
GET  /api/v1/market/funding-calendar # 资金费率结算日历
GET  /api/v1/market/symbols          # 可选交易对
GET  /api/v1/market/contract-health  # 合约健康状态
```

### 套利规则 ★核心业务★
```
GET    /api/v1/rules                 # 规则列表
POST   /api/v1/rules                 # 创建规则(40+字段)
GET    /api/v1/rules/:id             # 规则详情
PUT    /api/v1/rules/:id             # 修改规则
DELETE /api/v1/rules/:id             # 删除规则
POST   /api/v1/rules/:id/clone       # 一键复制
POST   /api/v1/rules/:id/start       # 启动
POST   /api/v1/rules/:id/stop        # 停止
POST   /api/v1/rules/:id/suspend     # 挂起
POST   /api/v1/rules/:id/close       # 关闭
POST   /api/v1/rules/:id/rebalance   # 调仓
POST   /api/v1/rules/:id/init        # 初始化
POST   /api/v1/rules/batch           # 批量操作
GET    /api/v1/rules/:id/messages    # 规则消息日志
GET    /api/v1/rules/:id/performance # 规则性能(胜率/夏普/回撤)
```

### 套利模板
```
GET    /api/v1/templates
POST   /api/v1/templates
GET    /api/v1/templates/:id
PUT    /api/v1/templates/:id
DELETE /api/v1/templates/:id
POST   /api/v1/templates/:id/clone
```

### 控制台
```
GET  /api/v1/console/summary         # 仪表盘汇总(仓位/利润/规则数)
GET  /api/v1/console/rules           # 控制台规则列表(含实时数据)
WS   /api/v1/ws/console              # 控制台实时推送
```

### 统计报表
```
GET  /api/v1/reports/daily           # 日订单报表
GET  /api/v1/reports/profit-trend    # 收益趋势(7d/30d/all)
GET  /api/v1/reports/hedging-orders  # 对冲订单列表
GET  /api/v1/reports/order-details   # 订单明细
POST /api/v1/reports/export          # CSV/Excel 导出
```

### 排行榜
```
GET /api/v1/ranking/spread           # 基差排行(期现/期期/现期)
```

### 资产管理 (10个端点)
```
GET  /api/v1/assets/overview         # 资产总览
GET  /api/v1/assets/leverage         # 杠杆设置
PUT  /api/v1/assets/leverage         # 修改杠杆
GET  /api/v1/assets/risk-limit       # Gate风险限额
GET  /api/v1/assets/deposits         # 充提记录
GET  /api/v1/assets/withdraw-whitelist
POST /api/v1/assets/withdraw-whitelist
DELETE /api/v1/assets/withdraw-whitelist/:id
GET  /api/v1/assets/deposit-addresses
GET  /api/v1/assets/debts            # 资产负债
GET  /api/v1/assets/interest         # 借币利息
POST /api/v1/assets/borrow           # 借币
POST /api/v1/assets/repay            # 还币
POST /api/v1/assets/transfer         # 母账户 -> 子账户划转
```

### 通用配置
```
GET  /api/v1/config/global           # 全局参数
PUT  /api/v1/config/global
GET  /api/v1/config/api-keys         # API密钥列表
POST /api/v1/config/api-keys         # 添加密钥
DELETE /api/v1/config/api-keys/:id
GET  /api/v1/config/coin-mapping     # 币种映射
POST /api/v1/config/coin-mapping
DELETE /api/v1/config/coin-mapping/:id
GET  /api/v1/config/subscriptions    # 指数订阅
PUT  /api/v1/config/subscriptions
```

### 推送配置
```
GET  /api/v1/push/config
PUT  /api/v1/push/config
```

### 公告 (用户端)
```
GET  /api/v1/announcements
PUT  /api/v1/announcements/:id/read  # 标记已读
```

### 策略回测
```
POST /api/v1/backtest/run            # 提交回测任务
GET  /api/v1/backtest/:task_id       # 查询回测结果
```

### 管理端 — 客户管理
```
GET    /api/v1/admin/customers
POST   /api/v1/admin/customers
GET    /api/v1/admin/customers/:id
PUT    /api/v1/admin/customers/:id
PUT    /api/v1/admin/customers/:id/status  # 启用/禁用
PUT    /api/v1/admin/customers/:id/quota   # 设置额度
PUT    /api/v1/admin/customers/:id/ip      # 设置IP白名单
PUT    /api/v1/admin/customers/:id/fee     # 设置费率
GET    /api/v1/admin/customers/:id/rules
GET    /api/v1/admin/customers/:id/orders
GET    /api/v1/admin/customers/:id/profit
```

### 管理端 — 母子账户
```
GET    /api/v1/admin/parent-accounts
POST   /api/v1/admin/parent-accounts
PUT    /api/v1/admin/parent-accounts/:id
GET    /api/v1/admin/parent-accounts/:id/children
POST   /api/v1/admin/parent-accounts/:id/children
DELETE /api/v1/admin/parent-accounts/:id/children/:child_id
```

### 管理端 — 公告管理
```
GET    /api/v1/admin/announcements
POST   /api/v1/admin/announcements
PUT    /api/v1/admin/announcements/:id
DELETE /api/v1/admin/announcements/:id
```

### 管理端 — 系统监控
```
GET /api/v1/admin/monitor/overview        # 全局概览
GET /api/v1/admin/monitor/rules           # 运行中规则
GET /api/v1/admin/monitor/orders          # 实时订单
GET /api/v1/admin/monitor/workers         # Worker 状态
GET /api/v1/admin/monitor/exchange-health # 交易所健康
GET /api/v1/admin/monitor/queue-lengths   # 队列长度
```

### 管理端 — 风控配置
```
GET  /api/v1/admin/risk/config
PUT  /api/v1/admin/risk/config
GET  /api/v1/admin/risk/symbol-blacklist
POST /api/v1/admin/risk/symbol-blacklist
DELETE /api/v1/admin/risk/symbol-blacklist/:id
```

### 管理端 — 日志
```
GET /api/v1/admin/operation-logs
GET /api/v1/admin/audit-logs
```

---

## 八、Celery 规则引擎设计 ★★★

### 8.1 Worker 分工

| Worker | 频率 | 职责 |
|--------|------|------|
| Market Collector | 500ms | fetch_tickers -> 差价+资金费APR -> Redis + 批量 PG |
| **Rule Engine** | 500ms | 遍历运行中规则 -> 决策树 -> 开仓/清仓/调仓 |
| Risk Monitor | 2s | 持仓爆率/保证金率检查 -> 减仓/告警 |
| Order Sync | 5s | 交易所订单状态同步 -> 更新对冲记录 |
| Data Backfill | 60s | Redis 批量写入 PG 行情快照(10s 粒度) |
| Contract Health | 300s | 检测合约下架/暂停 |
| Exchange Health | 60s | 交易所 API 可达性 + 延迟 |

### 8.2 交易所限频策略

```python
RATE_LIMITS = {
    'binance': {'fetch_tickers': 1,   'create_order': 0.1},  # req/s
    'bybit':   {'fetch_tickers': 0.5, 'create_order': 0.1},
    'gate':    {'fetch_tickers': 0.5, 'create_order': 0.1},
    'bitget':  {'fetch_tickers': 0.5, 'create_order': 0.1},
    'okx':     {'fetch_tickers': 0.5, 'create_order': 0.1},
}
# 每个交易所独立的 Redis 令牌桶限频器
```

Market Collector 采用**顺序采集**：Binance -> Bybit -> Gate -> Bitget -> OKX，间隔 10ms，避免并发打爆限频。

### 8.3 行情采集流程
```
1. 从 Redis 读取活跃交易对集合
2. 遍历 5 家交易所:
   a. RateLimiter.acquire('fetch_tickers')  # 等待令牌
   b. CircuitBreaker 检查是否熔断
   c. ccxt.fetch_tickers()  # 一次请求拿全部交易对价格
   d. 成功 -> 更新健康状态 / 失败 -> 记录失败次数
3. 逐对计算:
   - spread_pct = (short_price - long_price) / long_price * 100
   - funding_apr = funding_rate * (365*24/settle_hours) * 100
   - net_funding_rate = long_funding_rate - short_funding_rate
   - orderbook_spread
4. 写入 Redis Hash (TTL=2s) + PubSub 发布 market:update
5. 批量写入 Redis List(Data Backfill 消费者)
```

### 8.4 资金费率 APR 计算
```
funding_apr = funding_rate * (365 * 24 / settle_interval_hours) * 100
8h 结算 -> *1095, 4h -> *2190, 1h -> *8760, 2h -> *4380
```

### 8.5 决策树 (每 500ms 对每个运行中规则执行)

```
读 Redis 行情 ->
  [无仓位] 检查开仓条件 (全部 AND):
    - 差价 >= hedge_spread_pct
    - 净资金费 >= net_funding_req_open
    - 盘差 >= orderbook_spread_req_pct
    - 爆率 <= ban_open_liq_rate_pct
    - 不在 keep_clear_ban_open_sec 期内
    - 合约健康(未下架/暂停)
    - 交易所健康(未熔断)
    - 未超用户额度
    -> YES: 执行开仓 / NO: 记录原因 -> rule_messages

  [有仓位] 检查:
    ├─ 差价 <= clear_spread_pct AND 不在禁清期?
    │  -> YES: 执行清仓
    ├─ 梯度档位变化?
    │  -> YES: 执行调仓(部分加减)
    └─ 风控检查:
       ├─ 浮亏 > 用户阈值? -> 暂停 + 告警
       ├─ 距强平 < liq_safe_distance_pct? -> 减仓
       ├─ 闲置 > idle_auto_close_min? -> 自动关闭
       └─ 资金费率反向? -> 告警

-> 结果写 rule_messages + Redis PubSub -> WebSocket 推送前端
```

### 8.6 开仓执行 (原子对冲 + 滑点保护 + 幂等)

```
1. 计算开仓量：根据 open_amount_mode + gradient_hedge_config
2. 限价单保护:
   long_limit_price = long_price * (1 + max_slippage_pct)
   short_limit_price = short_price * (1 - max_slippage_pct)
3. 生成幂等键: clientOrderId = "{rule_id}_{timestamp}_{nonce}"
4. 同时下单:
   ccxt.create_limit_order(long_exchange, 'buy',  symbol, amount, long_limit,  clientOrderId)
   ccxt.create_limit_order(short_exchange, 'sell', symbol, amount, short_limit, clientOrderId)
5. 结果处理:
   - 两笔都成功 -> 记录 hedging_orders(type=open) + 规则保持 running
   - 只成功一笔 -> 市价单立即平掉成功的那笔(止损) + 规则 -> monitoring + 紧急告警(Critical)
   - 两笔都失败 -> 规则 -> monitoring + 告警
6. 限价单未成交处理: 5 秒后检查 -> 未成交则取消 -> 按市价重试(仍带滑点保护)
```

### 8.7 清仓执行

```
1. ccxt.fetch_positions() 从交易所实时查持仓(不缓存)
2. 计算清仓量(根据 clear_amount_mode + gradient_clear_config)
3. 限价单保护清仓
4. 计算利润: 多单PnL + 空单PnL - 手续费 = profit
5. 更新 hedging_orders(type=close, profit) + 规则累计利润/交易次数
6. 规则状态 -> monitoring (等待下次开仓)
```

### 8.8 状态机

```
创建 -> initializing (初始化)
  -> monitoring (监控中: 待开仓待清仓)
    ├─ 开仓条件触发 -> running (运行中: 可开仓可清仓)
    │   ├─ 清仓触发 -> monitoring
    │   ├─ 梯度触发 -> rebalancing -> running
    │   └─ 风控触发 -> reducing -> running/monitoring
    ├─ suspend -> suspended (挂起: 不开仓可清仓)
    │   └─ resume -> monitoring
    └─ close -> closed (关闭)
        ├─ 手动关闭
        ├─ 闲置超时自动关闭
        └─ 强平触发自动关闭
```

### 8.9 熔断器 (Circuit Breaker)

每个交易所独立熔断器：连续 5 次失败 -> 熔断(open) 30 秒 -> 半开(half_open)试探一次 -> 成功则恢复(closed) / 失败则继续熔断。

```python
class CircuitBreaker:
    def __init__(self, name, failure_threshold=5, recovery_timeout=30):
        # 状态: closed(正常) / open(熔断) / half_open(试探)
        ...
    async def call(self, func):
        # 熔断中 -> 直接抛异常
        # 正常/半开 -> 执行 func -> 记录成功/失败 -> 状态转换
```

### 8.10 优雅关闭

```
SIGTERM ->
  1. Celery Worker 停止接收新任务
  2. 等待当前任务完成 (max 30s)
  3. 取消所有未成交限价单
  4. 更新所有运行中规则状态为 suspended
  5. 关闭 ccxt 连接
  6. 关闭 Redis/PostgreSQL 连接池
  7. 退出
```

---

## 九、ccxt 适配器层

```python
class ExchangeAdapter:
    """统一交易所接口，内置限频 + 熔断保护"""
    
    def __init__(self, exchange_name, api_key, secret, passphrase=None):
        self.exchange = getattr(ccxt, exchange_name)({
            'apiKey': api_key, 'secret': secret,
            'password': passphrase, 'enableRateLimit': True
        })
        self.rate_limiter = ExchangeRateLimiter(exchange_name)
        self.circuit_breaker = CircuitBreaker(exchange_name)
    
    # 核心方法
    async def fetch_tickers(self, symbols=None) -> dict
    async def create_order(self, symbol, type, side, amount, price=None, clientOrderId=None) -> dict
    async def fetch_positions(self, symbols=None) -> list
    async def cancel_all_orders(self, symbol=None) -> list
    async def check_health(self) -> dict  # 返回 {'status': 'ok', 'latency_ms': 150}
    async def fetch_funding_rate(self, symbol) -> dict
```

---

## 十、风控体系 (4 层)

| 层级 | 控制内容 | 配置位置 |
|------|---------|---------|
| 全局层 | 最大杠杆 / 禁止交易对 / 全局最大持仓 | system_configs |
| 用户层 | 交易额度 / 日交易上限 / 最大规则数 / IP 白名单 / 利润分成 | user_quotas |
| 规则层 | 40+ 字段的详细风险参数 | arbitrage_rules |
| 实时层 | 爆率巡检 / 强平距离 / 熔断保护 / 滑点控制 | Risk Monitor Worker |

### 风控动作

| 触发条件 | 动作 | 级别 |
|---------|------|------|
| 差价滑点 > max_slippage_pct | 不下单，等待下次 | info |
| 浮亏 > float_loss_alert_pct | 暂停规则 + 告警 | warning |
| 爆率 > ban_open_liq_rate_pct | 标记禁止开仓 | warning |
| 距强平 < liq_safe_distance_pct | 自动减仓 liq_redundancy_pct | critical |
| 单边对冲失败(只开了一边) | 市价平掉成功边 + 紧急告警 | critical |
| 交易所连续 5 次失败 | Circuit Breaker 熔断 | critical |
| 超过用户日交易额/规则数 | 拒绝开仓 | warning |
| 资金费率反向 | 告警(可能被收取高额费用) | warning |

---

## 十一、前端组件树

### 用户端 (24 页面)

```
src/
  App.vue / layouts/MainLayout.vue
  views/
    login/Login.vue                     # 登录页(品牌+表单+验证码)
    home/HomeIndex.vue                  # 仪表盘(统计卡片+规则列表)
    controlboard/ControlBoard.vue       # 控制台(运行规则+操作按钮)
    ranking/RankingIndex.vue            # 基差排行
    monitor/MarketMonitor.vue           # 行情监控(筛选+表格+模板启动)
    monitor/StartRule.vue               # 自动推送配置
    mould/ArbitrageTemplate.vue         # 套利模板 CRUD
    mould/RulesList.vue                 # 套利规则 CRUD
    statistics/ReportData.vue           # 日订单报表 + 收益趋势
    statistics/HedgingOrder.vue         # 对冲订单
    statistics/OrderData.vue            # 订单明细
    assets/ (10个资产子页面)
    general/ (4个配置子页面)
    personal/PersonalCenter.vue
  components/
    common/ TablePro(排序/筛选/固定列/导出) / SearchForm / SpreadChart(差价曲线)
             ProfitChart(收益趋势) / FundingCalendar(资金费日历) / StatusTag
             CountUp(数字动画) / ThemeSwitcher(暗色) / SoundAlert(声音)
    rule/   RuleForm(40+字段) / RuleCard(卡片) / RuleGradientConfig(梯度配置)
  composables/
    useWebSocket(心跳+重连) / useMarketData / useRuleEngine
    usePermission / useExport / useSoundAlert
  stores/ user / permission / market / console / settings
  i18n/ zh-CN / en
```

### 管理端 (10 页面)

```
src-admin/
  layouts/AdminLayout.vue
  views/
    dashboard/AdminDashboard.vue        # 管理仪表盘
    customers/CustomerList.vue          # 客户列表
    customers/CustomerDetail.vue        # 客户详情(含规则/订单/盈亏)
    customers/ParentAccount.vue         # 母子账户
    announcements/AnnouncementList.vue  # 公告管理
    risk/GlobalRiskConfig.vue           # 风控配置
    risk/SymbolBlacklist.vue            # 交易对黑名单
    finance/ProfitOverview.vue          # 盈亏统计
    system/SystemConfig.vue             # 系统设置
    logs/OperationLog.vue               # 操作/审计日志
```

---

## 十二、通知体系

| 级别 | 触发条件 | 渠道 |
|------|---------|------|
| info | 规则状态变更(运行↔监控↔挂起) | rule_messages 表 + 控制台内嵌显示 |
| warning | 开仓条件不满足 / 浮亏超阈值 / 爆率濒临 / 资金费反向 | + 浏览器桌面通知 + 声音(300Hz, 200ms*3) |
| error | 强平风险 / 额度超限 | + Telegram / 钉钉推送 |
| critical | 单边对冲失败 / 交易所熔断 | 全渠道 + 声音持续(800Hz) |

### 外部推送
- Telegram: 用户绑定 @FuRunBot，通过 chat_id 推送
- 钉钉: 用户配置 Webhook URL

---

## 十三、用户/角色/权限

| 角色 | 权限范围 |
|------|---------|
| super_admin | 全部权限，含管理其他管理员 |
| admin | 客户管理 / 公告 / 系统监控 / 操作日志 |
| trader | 自己的规则 / 订单 / 资产 / 报表 |
| readonly | 只读所有数据，不可操作 |

权限通过 Pinia `permission` store + Vue Router `beforeEach` 守卫控制。

---

## 十四、监控运维

### Prometheus 指标

```
# 业务指标
furun_rules_total{status}             各状态规则数
furun_orders_total{type,status}       订单数
furun_profit_total{user_id}           累计利润
furun_market_latency_ms{exchange}     行情延迟
furun_open_success_rate               开仓成功率
furun_ws_connections                  WebSocket 连接数
furun_circuit_breaker{exchange}       熔断器状态 (0=关,1=开)

# 系统指标
furun_worker_queue_length{queue}      Celery 队列长度
furun_api_requests_total{endpoint}    API 请求量
furun_api_latency_ms{endpoint}        API 延迟
furun_db_pool_available               PG 连接池可用连接
furun_redis_memory_bytes              Redis 内存使用
```

### 健康检查
- `GET /health` — 综合检查 (DB + Redis + Celery + 交易所)
- `GET /health/live` — Kubernetes liveness probe
- `GET /health/ready` — Kubernetes readiness probe

### 日志规范
structlog 输出结构化 JSON，每条日志含：request_id / user_id / rule_id / action / exchange / symbol / status / error

---

## 十五、测试策略

| 类型 | 工具 | 范围 |
|------|------|------|
| 单元测试 | pytest | models / services / symbol_normalizer / rate_limiter / funding_apr 计算，80% 覆盖 |
| 集成测试 | pytest + TestClient | API 端点 + Celery 任务(celery_worker fixture) + ccxt mock |
| E2E | Playwright | 用户登录 -> 创建规则 -> 启动 -> 控制台查看 -> 管理端操作 |
| 沙盒 | 交易所 testnet | Binance/Bybit/Gate/Bitget/OKX 沙盒环境真实开平仓验证 |

---

## 十六、灾难恢复

### 备份策略
| 数据 | 频率 | 保留 |
|------|------|------|
| PostgreSQL 全量 | 每天 | 30 天 |
| PostgreSQL WAL | 持续归档 | 7 天 |
| Redis RDB | 每小时 | 24 小时 |
| 配置文件 | Git | 永久 |

### 故障恢复
| 故障 | 方案 |
|------|------|
| PostgreSQL 宕机 | 自动切换只读副本；Worker 暂停开仓操作 |
| Redis 宕机 | Sentinel 自动主从切换；临时降级直查交易所 |
| Celery Worker 崩溃 | Docker/Supervisor 自动重启 |
| 交易所 API 不可用 | 熔断器自动熔断；该交易所所有规则暂停 |
| 服务器宕机 | Docker Compose restart=always + 健康检查自愈 |

---

## 十七、超越原系统的 15 项增强

| # | 功能 | 说明 |
|---|------|------|
| 1 | Telegram/钉钉告警 | 紧急事件实时推送手机 |
| 2 | 策略回测 | 历史行情回测规则盈利能力 |
| 3 | 暗色主题 | 一键切换亮/暗 |
| 4 | 收益对比图表 | 多规则收益率并排对比 |
| 5 | 交易所健康仪表盘 | 实时延迟/可达性/限频状态 |
| 6 | 一键复制规则 | 快速复制微调参数 |
| 7 | 批量操作 | 批量启动/停止/挂起规则 |
| 8 | 规则性能分析 | 胜率/夏普比率/最大回撤 |
| 9 | 资金费率日历 | 可视化各币种下次结算倒计时 |
| 10 | 滑点保护 | 开仓/清仓限价单 + max_slippage_pct |
| 11 | 幂等下单 | clientOrderId 防重复 |
| 12 | 合约健康监控 | 自动检测下架/暂停合约 |
| 13 | CSV/Excel 导出 | 报表一键导出 |
| 14 | Prometheus+Grafana | 全方位监控面板 |
| 15 | 资金费率 APR 标准化 | 不同结算周期统一年化 |

---

## 十八、部署方案

### Docker 服务清单 (14 个)

| 服务 | 实例数 | 说明 |
|------|--------|------|
| nginx | 1 | 反向代理 + 静态资源 |
| frontend | 1 | Vue 3 用户端 |
| admin | 1 | Vue 3 管理端 |
| api | 4 workers | FastAPI |
| ws | 1 | WebSocket 独立进程 |
| celery-beat | 1 | 定时调度 |
| celery-market | 1 | 行情采集 |
| celery-engine | 1 | 规则引擎 |
| celery-risk | 1 | 风控巡检 |
| celery-sync | 1 | 订单同步 + 数据回填 |
| redis | 1 | 缓存 + Broker |
| postgres | 1 | 持久化存储 |
| prometheus | 1 | 指标采集 |
| grafana | 1 | 可视化面板 |

### 目录结构
```
furun/
  docker-compose.yml       docker-compose.prod.yml       .env.example
  frontend/                admin/                        backend/
  celery_app/              nginx/nginx.conf              prometheus/
  grafana/dashboards/      scripts/init_db.sql           scripts/seed_data.py
```

### 关键环境变量
POSTGRES_HOST / POSTGRES_DB / POSTGRES_USER / POSTGRES_PASSWORD / REDIS_URL
JWT_SECRET / JWT_EXPIRE_HOURS / AES_ENCRYPTION_KEY
TELEGRAM_BOT_TOKEN / DINGTALK_WEBHOOK_URL
GLOBAL_MAX_LEVERAGE / GLOBAL_MAX_POSITION_USDT

---

## 十九、开发阶段规划

| Phase | 内容 | 预估 |
|-------|------|------|
| **1. 基础架构** | Docker 环境 / 数据库建表+迁移 / 登录 JWT+验证码 / 用户角色权限 / 布局路由 / WebSocket 基础设施 / structlog / Prometheus / 健康检查 | 1-2 周 |
| **2. 交易所行情** | ccxt 适配器 / SymbolNormalizer / RateLimiter / CircuitBreaker / API 密钥管理(AES加密) / 行情采集 Worker / 行情监控页面 + WS推送 / 差价曲线 / 资金费率日历 | 1-2 周 |
| **3. 核心引擎 ★★★** | 套利模板 CRUD+复制 / 规则 40+字段表单+梯度配置 / 规则状态机 / 决策树 / 开仓(原子+滑点+幂等) / 清仓 / 风控巡检 / 订单同步 / 合约健康检查 / 控制台页面+WS推送 / 规则消息日志 | 3-4 周 |
| **4. 统计资产** | 日订单报表+收益趋势图 / 对冲订单+订单明细 / CSV/Excel 导出 / 排行榜 / 资产总览 / 充提记录+白名单+充币地址 / 借还币管理+利息 / 杠杆设置+Gate风险限额 | 2-3 周 |
| **5. 管理端** | 管理端独立项目 / 客户 CRUD+额度+IP+费率+分成 / 母子账户管理 / 公告管理+已读 / 全局风控配置 / 交易对黑名单 / 系统监控仪表盘 / 操作日志+审计日志 | 1-2 周 |
| **6. 增强功能** | 全局参数配置 / 币种映射+指数订阅 / 自动推送配置 / Telegram+钉钉推送 / 暗色主题 / 策略回测 / 规则性能分析(胜率/夏普/回撤) / 交易所健康仪表盘 | 1-2 周 |
| **7. 测试上线** | pytest 单元测试(80%覆盖) / 集成测试 / Playwright E2E / testnet 沙盒联调 / 压力测试 / Docker 生产部署 / Grafana 面板配置 / 备份脚本+灾难恢复演练 | 1-2 周 |

**总计预估：10-15 周**

---

## 参考项目

| 项目 | 语言 | 参考价值 |
|------|------|---------|
| **BasisPoint** | Python + React | FastAPI 架构；资金费率系统；多交易所适配器 |
| **algo-arbitrage** | Python | 期现套利执行逻辑；风控模块 |
| **freqtrade** | Python | 策略回测引擎；交易所接口设计 |
| **hummingbot** | Python | 做市/套利策略；ccxt 深度使用 |
| **jesse** | Python | 量化回测框架；策略 DSL |

---

*基于 2026-06-08 对 http://43.163.216.156:19980/ 的全量爬取与分析 (171 张截图 + 170 个文本文件) + 5 个开源项目参考*


---

# v2.1 Changelog

Based on deep search of barboutine-arbitrage-bot, supervik/arbitrage-scanner, and Freqtrade architecture.

## New Additions

### 1. Worker Heartbeat Throttle (Freqtrade)
- BaseWorker class with fixed-interval loop + exception isolation
- Market Collector 500ms / Rule Engine 500ms / Risk Monitor 2s
- Freqtrade uses 5s for minute candles, we use 500ms for millisecond spread capture

### 2. Simulation Mode (barboutine-arbitrage-bot)
- Rule mode: live / simulation, set at creation, immutable during runtime
- simulation does NOT call ccxt.create_order(), uses virtual matching
- Virtual positions stored in Redis: simulation:{rule_id}:position
- Simulated slippage = orderbook spread * random(0.5, 1.5)
- PnL calculation identical to live mode
- Frontend SimulationBadge component for visual identification
- Admin limits max_simulation_rules_count per user

### 3. Historical Funding Rate Analysis (supervik/arbitrage-scanner)
- New funding_rate_history table, 30-day retention
- Fetched every 6 hours from each exchange
- Metrics: APY_historical_average, mean_daily_amplitude, max_daily_amplitude, cumulative_funding_rate
- High amplitude pairs flagged as risky
- API: GET /api/v1/market/funding-history

### 4. Retry Decorator (Freqtrade)
- Uses tenacity library: exponential backoff 1s->2s->4s, max 3 retries
- All ccxt API calls wrapped with this decorator

### 5. Amplitude Risk Control
- New condition in decision tree: daily amplitude within acceptable range (
- Warning alert if amplitude exceeds 2x historical average

### 6. Database Changes
- arbitrage_rules: added mode VARCHAR(8) (live/simulation)
- user_quotas: added max_simulation_rules_count INTEGER
- market_snapshots: added mean/max_daily_amplitude DECIMAL(10,6)
- NEW: funding_rate_history table

### 7. Enhanced Features: 15 to 17
16: Simulation trading mode (fake-money rule validation)
17: Historical funding rate analysis (APR + amplitude + cumulative)

### 8. New Prometheus Metrics
- furun_rules_total{status,mode} - added mode dimension
- furun_worker_loop_duration{worker} - worker loop timing

### 9. Reference Projects (7 total)
barboutine-arbitrage-bot: simulation mode, Telegram/Discord notifications
supervik/arbitrage-scanner: historical funding rate, daily amplitude
Freqtrade: worker heartbeat, retry decorator, exchange abstraction

---

## ???????

### 20.1 ????????

**??????????????**??????

`python
def create_hedge_order(rule_id, long_amount, short_amount, slippage_pct):
    """
    ???????????+??????????

    ??:
        rule_id: int - ????ID
        long_amount: Decimal - ????
        short_amount: Decimal - ????
        slippage_pct: Decimal - ???????

    ??:
        dict: {'success': bool, 'long_order_id': str, 'short_order_id': str, 'error': str}

    ??:
        CircuitBreakerOpen: ??????
        InsufficientBalance: ????
    """
    # ????????????? = ??? * (1 + ??)
    long_limit_price = ask_price * (1 + slippage_pct)
    # ???? = ??? * (1 - ??)
    short_limit_price = bid_price * (1 - slippage_pct)
    ...
`

**???????????????**?

`python
# ??????????????????
idempotency_key = f"{rule_id}_{int(time.time()*1000)}_{os.urandom(4).hex()}"

# ????
long_order = await exchange.create_limit_buy_order(symbol, long_amount, long_limit_price)
# ????
short_order = await exchange.create_limit_sell_order(symbol, short_amount, short_limit_price)

# ????????????????????????????????????
if long_order['status'] == 'filled' and short_order['status'] != 'filled':
    # ???????????
    await exchange.create_market_sell_order(symbol, long_amount)
    raise HedgingFailedError('??????????')
`

### 20.2 ????

| ?? | ?? | ?? |
|------|------|------|
| Python ?? | snake_case | market_collector.py |
| Python ? | PascalCase | ExchangeAdapter |
| Python ??/?? | snake_case | calc_funding_apr() |
| Python ?? | snake_case | hedge_total_amount |
| Python ?? | UPPER_SNAKE | RATE_LIMITS |
| Vue ???? | PascalCase | MarketMonitor.vue |
| Vue ??? | PascalCase | <MarketMonitor /> |
| TypeScript ?? | camelCase | useWebSocket() |
| CSS ?? | kebab-case | .profit-chart |
| ???? | snake_case | rbitrage_rules |
| ???? | snake_case | hedge_spread_pct |
| API ?? | kebab-case | /api/v1/hedging-orders |

### 20.3 ????

- ??????? 500 ????????
- ??????? 80 ???????????
- ??????? 8 ?????? dataclass ???
- ???? import *
- ?????? Decimal ????? loat
- ?????????????????????? SQL

### 20.4 ????

- ?????????????? + ?????????
- ???? except:?????????
- ?? API ??????? + ?? + ????
- ??????????????????

### 20.5 ????

- ?? service ???????? 	est_ ??
- ?????????/??/??/?????????? 100%
- ????????????? fixture????????

### 20.6 ????

- ?? Vue ????? <script setup lang="ts">
- ?? .vue ?????/??/??????????
- ??? ny ??????? interface
- API ????? pi/ ????????? axios

### 20.7 Git ??

- ????: eature/xxx, ix/xxx, 
efactor/xxx
- Commit message ??????: ??: ????
- ??: feat/fix/refactor/docs/test/chore
- ??: eat: ??????????????????

---

