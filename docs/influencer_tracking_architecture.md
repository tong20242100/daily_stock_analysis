# 大 V 情报追踪系统 — 从源头重新设计

> 基于对 `/Users/tong/daily_stock_analysis/twitter-UserTweets-1778042993693.json` 的完整数据探索结果重新设计。

## 一、数据源头的真实面貌

### 1.1 原始数据结构

```
文件: twitter-UserTweets-{user_id}.json
格式: JSON Array，每个元素是一条推文（扁平 dict）
命名规则: twitter-UserTweets-{数字ID}.json
```

| 字段 | 类型 | 说明 | 用途 |
|------|------|------|------|
| `id` | str | 推文唯一 ID | 增量抓取的游标 |
| `created_at` | str | `2026-05-06 13:01:49 +09:00` | 信号时间戳 |
| `full_text` | str | 推文全文（平均 138 字，最长 2556 字） | LLM 信号提取 |
| `media` | list | 图片/视频列表，含 `thumbnail` 和 `original` URL | **Vision LLM 提取** |
| `screen_name` | str | 如 `xiaomustock` | 大 V 唯一标识 |
| `name` | str | 如 `川沐｜Trumoo🐮` | 大 V 显示名 |
| `user_id` | str | 如 `1507631541303713793` | 跨文件关联 |
| `quoted_status` | str/null | 引用推文 ID（**60% 的推文是引用推**） | 追溯原始信息源 |
| `retweeted_status` | null/dict | 转推（仅 3 条） | 可忽略 |
| `favorite_count` | int | 点赞（平均 182，最高 3030） | 信号权重加权 |
| `retweet_count` | int | 转发（平均 19） | 影响力衡量 |
| `views_count` | int | 浏览量 | 覆盖面评估 |
| `bookmark_count` | int | 收藏 | 深度认可度 |
| `url` | str | 推文原始链接 | 可追溯 |

### 1.2 关键数据发现

| 发现 | 数值 | 对设计的影响 |
|------|------|-------------|
| 总推文 | 507 条，0 重复 | 数据干净，无需去重 |
| 时间跨度 | 2025-11 → 2026-05（6个月） | 足够做半年回测 |
| 含 `$Ticker` | 66/507 (13%) | **87% 的推文没有显式 Ticker，必须靠 LLM 语义识别** |
| 含图片 | `media` 字段存在但需通过 URL 下载 | 需要 `ImageStockExtractor` |
| 引用推文 | 304/507 (60%) | **超过一半是对别人观点的评论，需解析引用上下文** |
| 日期格式 | 统一 `YYYY-MM-DD HH:MM:SS +TZ` | 简单，可直接解析 |
| 嵌套 `metadata.legacy.created_at` | `Wed May 06 04:01:49 +0000 2026` | UTC 时间，与顶层互补 |

### 1.3 这一份 JSON 代表的"通用数据契约"

既然你会持续抓取多个大 V 的帖子，那么文件命名和结构就是一份隐含的**数据契约**：

```
输入目录: data/influencer_tweets/
文件命名: twitter-UserTweets-{user_id}.json
         weibo-UserPosts-{user_id}.json    (未来)
         xueqiu-UserPosts-{user_id}.json   (未来)
```

## 二、从数据到决策的完整流水线

```mermaid
graph TD
    subgraph "Stage 0: 数据契约层"
        A["JSON 文件<br/>twitter-UserTweets-*.json"] --> B["统一适配器<br/>TweetAdapter / WeiboAdapter"]
        B --> C["标准化推文对象<br/>InfluencerPost"]
    end

    subgraph "Stage 1: 信号提取层"
        C --> D{"含 $Ticker?<br/>(13%)"}
        D -->|是| E["正则快速提取"]
        D -->|否| F["LLM 语义提取<br/>(mistral-medium-128b)"]
        C --> G{"含图片?"}
        G -->|是| H["ImageStockExtractor<br/>Vision LLM"]
        C --> I{"是引用推文?<br/>(60%)"}
        I -->|是| J["解析引用上下文<br/>区分'转述'vs'认同'"]
        E --> K["信号标准化"]
        F --> K
        H --> K
        J --> K
    end

    subgraph "Stage 2: 信号入库与映射"
        K --> L["name_to_code_resolver<br/>自然语言→标准代码"]
        L --> M["SocialSentimentService<br/>交叉验证社交热度"]
        M --> N["信号入库<br/>InfluencerSignal 表"]
    end

    subgraph "Stage 3: 回测与组合 (复用项目资产)"
        N --> O["BacktestService<br/>历史收益回测"]
        N --> P["PortfolioService<br/>虚拟组合管理"]
        P --> Q["PortfolioRiskService<br/>集中度/回撤分析"]
    end

    subgraph "Stage 4: 报告与推送 (复用项目资产)"
        O --> R["大 V 评级报告"]
        Q --> R
        R --> S["NotificationService<br/>Telegram/微信/邮件"]
        R --> T["Bot Framework<br/>交互式查询"]
    end
```

## 三、项目资产映射表

### 每个 Stage 调用哪些现有模块

| Stage | 具体任务 | 复用的项目资产 | 新增代码 |
|-------|---------|---------------|---------|
| 0 | JSON 解析 & 标准化 | 无（新增适配器） | `src/services/influencer_adapter.py` |
| 1a | 文本信号提取 | `litellm` + `.env` 模型配置 | 提取 Prompt（在适配器中） |
| 1b | 图片信号提取 | [ImageStockExtractor](file:///Users/tong/daily_stock_analysis/src/services/image_stock_extractor.py) | 调用即可 |
| 1c | 引用推文解析 | `litellm` | 专用 Prompt |
| 2a | 标的映射 | [name_to_code_resolver](file:///Users/tong/daily_stock_analysis/src/services/name_to_code_resolver.py) | 无 |
| 2b | 社交热度 | [SocialSentimentService](file:///Users/tong/daily_stock_analysis/src/services/social_sentiment_service.py) | 无 |
| 2c | 信号存储 | [DatabaseManager](file:///Users/tong/daily_stock_analysis/src/storage.py) | 新增 `InfluencerSignal` 模型 |
| 3a | 历史回测 | [BacktestService](file:///Users/tong/daily_stock_analysis/src/services/backtest_service.py) + [BacktestEngine](file:///Users/tong/daily_stock_analysis/src/core/backtest_engine.py) | 信号→AnalysisResult 转换 |
| 3b | 虚拟组合 | [PortfolioService](file:///Users/tong/daily_stock_analysis/src/services/portfolio_service.py) | 大 V→虚拟账户映射 |
| 3c | 风险分析 | [PortfolioRiskService](file:///Users/tong/daily_stock_analysis/src/services/portfolio_risk_service.py) | 无 |
| 4a | 报告生成 | [NotificationService](file:///Users/tong/daily_stock_analysis/src/notification.py) | 新增报告模板 |
| 4b | 定时调度 | [Scheduler](file:///Users/tong/daily_stock_analysis/src/scheduler.py) | 注册新任务 |
| 4c | 交互查询 | [Bot Framework](file:///Users/tong/daily_stock_analysis/bot/) | 新增 `/influencer` 命令 |
| - | 数据抓取 | [DataFetcherManager](file:///Users/tong/daily_stock_analysis/data_provider/base.py) | 抓取 K 线用于回测 |
| - | 联网搜索 | [search_service](file:///Users/tong/daily_stock_analysis/src/search_service.py) | 验证新闻真实性 |

> **统计**：12 个核心模块中复用了 11 个，仅需新增 1 个适配器服务。

## 四、标准化数据模型

### InfluencerPost（推文标准化对象）

```python
@dataclass
class InfluencerPost:
    post_id: str           # 推文唯一 ID
    platform: str          # "twitter" / "weibo" / "xueqiu"
    influencer_id: str     # 大 V 用户 ID
    influencer_name: str   # 大 V 显示名
    influencer_handle: str # 如 @xiaomustock
    created_at: datetime   # UTC 时间
    text: str              # 全文
    media_urls: List[str]  # 图片 original URLs
    quoted_post_id: str    # 引用的推文 ID（可选）
    is_retweet: bool       # 是否转推
    favorite_count: int    # 点赞
    retweet_count: int     # 转发
    views_count: int       # 浏览
    bookmark_count: int    # 收藏
    url: str               # 原始链接
```

### InfluencerSignal（提取后的交易信号）

```python
@dataclass
class InfluencerSignal:
    signal_id: str         # 自动生成
    post_id: str           # 关联的推文 ID
    influencer_id: str     # 大 V 用户 ID
    stock_code: str        # 标准化股票代码（如 MU, 600519）
    stock_name: str        # 自然语言名称
    advice: str            # buy / sell / hold / wait
    confidence: float      # 0.0 ~ 1.0
    logic_summary: str     # 投资逻辑摘要
    signal_date: date      # 信号日期
    source_type: str       # "text" / "image" / "quote_context"
    engagement_score: int  # 互动加权分（点赞+转发×3+收藏×2）
```

## 五、分阶段实施路径

### Phase 1: 数据适配器 + 信号提取 (核心)

**目标**：将任意大 V 的 JSON 文件转化为结构化的 `InfluencerSignal` 列表。

**新增文件**：
- `src/services/influencer_adapter.py` — 多平台推文适配器
- `src/services/influencer_signal_service.py` — 信号提取引擎

**复用资产**：
- `ImageStockExtractor` — 图片提取
- `name_to_code_resolver` — 标的映射
- `litellm` + `.env` 模型配置 — LLM 调用

**关键设计决策**：
- 87% 的推文没有显式 `$Ticker`，必须依赖 LLM 语义识别
- 60% 是引用推文，需要专门的 Prompt 区分"转述"和"认同"
- 互动数据（点赞/收藏）作为信号权重，而非过滤条件

### Phase 2: 回测 + 虚拟组合

**目标**：基于提取的信号，为每个大 V 建立虚拟组合，计算真实胜率。

**复用资产**：
- `BacktestService` — 标准化回测
- `PortfolioService` — 为每个大 V 创建虚拟账户
- `PortfolioRiskService` — 集中度/回撤分析
- `DataFetcherManager` — K 线数据

### Phase 3: 大 V 评级 + 当下指引

**目标**：生成大 V 评分排行榜，汇总当前最有价值的买入信号。

**复用资产**：
- `SocialSentimentService` — 社交热度交叉验证
- `search_service` — 新闻事实核查
- `NotificationService` — 多渠道推送

### Phase 4: 自动化 + 交互

**目标**：定时增量处理 + 机器人交互查询。

**复用资产**：
- `Scheduler` — 定时任务
- `Bot Framework` — 交互式查询
- `Pipeline` — 作为新 Stage 接入主流程

### Phase 5: 多大 V 扩展

**目标**：接入其他大 V，建立评级排行榜。

**输入**：多份 `twitter-UserTweets-{id}.json` 文件
**输出**：统一的大 V 评级表 + 信号共振检测

## 六、与当前方案的对比

| 维度 | 旧方案 | 新方案 |
|------|--------|--------|
| 起点 | 从"我想做什么"出发 | 从数据结构出发 |
| $Ticker 覆盖 | 仅处理 13% 含 $Ticker 的推文 | 100% 推文都经过 LLM 语义识别 |
| 图片 | 忽略 | ImageStockExtractor 处理 |
| 引用推文 | 忽略（但占 60%） | 专用 Prompt 解析上下文 |
| 互动数据 | 忽略 | 作为信号权重（高赞=高关注=高价值） |
| 回测 | 自建轮子 | 复用 BacktestService |
| 组合追踪 | 无 | PortfolioService 虚拟账户 |
| 风险分析 | 无 | PortfolioRiskService |
| 多大 V | 未考虑 | 文件命名约定 + 适配器模式 |
| 多平台 | 仅 Twitter | 适配器支持微博/雪球 |
| 推送 | JSON 文件 | NotificationService 10+ 渠道 |
| 项目资产复用率 | ~40% | ~92% (11/12 核心模块) |
