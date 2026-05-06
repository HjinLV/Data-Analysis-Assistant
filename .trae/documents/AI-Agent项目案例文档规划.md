# AI Agent 项目案例文档实现计划

## 概述

创建一个 Markdown 格式的 AI Agent 项目案例文档，展示"数据分析助手"从构思到落地的完整实践过程。文档字数控制在 1000-2000 字，突出核心要点，聚焦解决具体问题。

---

## 当前状态分析

- **目标**: 创建一个具体的 AI Agent 项目案例文档
- **格式**: Markdown (.md)
- **深度**: 简短版，聚焦核心要点
- **案例主题**: 数据分析助手 —— 用自然语言查询数据库，自动生成SQL和可视化报表
- **工作目录**: `d:\桌面\1\xm`

---

## 技术栈详细规划

### 整体架构图

```
┌─────────────────────────────────────────────────────────────┐
│                        前端层 (Vue3)                         │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐        │
│  │ 对话界面 │  │ 表格展示 │  │ 图表展示 │  │ 历史记录 │        │
│  └─────────┘  └─────────┘  └─────────┘  └─────────┘        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      后端层 (FastAPI)                        │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐        │
│  │ 意图理解 │  │ SQL生成  │  │ 安全检测 │  │ 结果处理 │        │
│  └─────────┘  └─────────┘  └─────────┘  └─────────┘        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                        数据层                                │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐        │
│  │PostgreSQL│  │  Redis  │  │ Milvus  │  │ 业务DB  │        │
│  │(元数据)  │  │ (缓存)  │  │(向量库) │  │(查询源) │        │
│  └─────────┘  └─────────┘  └─────────┘  └─────────┘        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      LLM层 (DeepSeek)                        │
│  ┌─────────────────────────────────────────────────────┐    │
│  │  DeepSeek-V3 API (意图理解 + SQL生成 + 结果解释)     │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

---

### 一、LLM层技术选型

| 组件 | 技术选型 | 版本 | 说明 |
|------|----------|------|------|
| 主模型 | DeepSeek-V3 | latest | 国产大模型，SQL生成能力强，性价比高 |
| 备选模型 | Qwen2.5-72B | - | 本地部署备选，数据敏感场景 |
| API调用 | openai SDK | 1.0+ | 兼容OpenAI接口格式 |
| Prompt管理 | LangChain | 0.1+ | Prompt模板管理、Few-shot示例 |
| 向量模型 | text-embedding-3-small | - | Schema文档向量化 |

**Prompt工程策略**：
```python
# SQL生成Prompt模板
SQL_GENERATION_PROMPT = """
你是一个SQL专家。根据用户问题和数据库Schema，生成正确的SQL查询。

## 数据库Schema
{schema_info}

## 业务术语词典
{business_terms}

## Few-shot示例
{few_shot_examples}

## 用户问题
{user_question}

## 要求
1. 只生成SELECT语句，禁止DELETE/UPDATE/DROP
2. 使用标准SQL语法
3. 添加适当的LIMIT限制
4. 输出纯SQL，不要解释

## SQL
"""
```

---

### 二、后端层技术选型

| 组件 | 技术选型 | 版本 | 说明 |
|------|----------|------|------|
| Web框架 | FastAPI | 0.109+ | 异步高性能，自动API文档 |
| ORM | SQLAlchemy | 2.0+ | 数据库操作，支持多数据源 |
| 数据验证 | Pydantic | 2.0+ | 请求/响应模型验证 |
| SQL解析 | sqlparse | 0.4+ | SQL语法分析，安全检测 |
| 异步任务 | Celery | 5.3+ | 长查询异步执行 |
| 定时任务 | APScheduler | 3.10+ | 定时报表推送 |

**核心模块设计**：

```python
# 项目结构
data_analysis_agent/
├── app/
│   ├── api/                 # API路由
│   │   ├── chat.py          # 对话接口
│   │   ├── query.py         # 查询接口
│   │   └── history.py       # 历史记录
│   ├── core/
│   │   ├── llm.py           # LLM调用封装
│   │   ├── sql_generator.py # SQL生成器
│   │   ├── security.py      # 安全检测
│   │   └── executor.py      # SQL执行器
│   ├── models/              # 数据模型
│   ├── schemas/             # Pydantic模型
│   └── utils/               # 工具函数
├── prompts/                 # Prompt模板
│   ├── sql_generation.txt
│   └── intent_classification.txt
├── config/
│   └── settings.py          # 配置管理
└── main.py
```

**安全检测模块**：
```python
# SQL安全检测
FORBIDDEN_KEYWORDS = ['DELETE', 'DROP', 'TRUNCATE', 'UPDATE', 'INSERT', 'ALTER', 'CREATE']
ALLOWED_TABLES = ['orders', 'users', 'products', 'sales']  # 白名单

def validate_sql(sql: str) -> bool:
    # 1. 解析SQL
    parsed = sqlparse.parse(sql)[0]
    
    # 2. 检查禁止关键词
    for keyword in FORBIDDEN_KEYWORDS:
        if keyword in sql.upper():
            raise SecurityError(f"禁止执行: {keyword}")
    
    # 3. 检查表白名单
    tables = extract_tables(parsed)
    for table in tables:
        if table not in ALLOWED_TABLES:
            raise SecurityError(f"无权访问表: {table}")
    
    return True
```

---

### 三、数据层技术选型

| 组件 | 技术选型 | 版本 | 说明 |
|------|----------|------|------|
| 主数据库 | PostgreSQL | 15+ | 存储用户、查询历史、配置 |
| 缓存 | Redis | 7.0+ | 会话缓存、查询结果缓存 |
| 向量数据库 | Milvus | 2.3+ | Schema文档向量检索 |
| 业务数据库 | MySQL/PostgreSQL | - | 用户实际查询的数据源 |

**数据模型设计**：
```sql
-- 查询历史表
CREATE TABLE query_history (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    question TEXT NOT NULL,
    sql_query TEXT NOT NULL,
    status VARCHAR(20),  -- success/failed
    execution_time INTEGER,  -- 毫秒
    created_at TIMESTAMP DEFAULT NOW()
);

-- 业务术语词典
CREATE TABLE business_terms (
    id SERIAL PRIMARY KEY,
    term VARCHAR(100) NOT NULL,
    aliases TEXT[],  -- 同义词
    description TEXT,
    mapped_field VARCHAR(200)  -- 映射的字段
);

-- Schema文档表
CREATE TABLE schema_docs (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    column_name VARCHAR(100) NOT NULL,
    description TEXT,
    example_values TEXT[],
    embedding VECTOR(1536)  -- 向量嵌入
);
```

---

### 四、前端层技术选型

| 组件 | 技术选型 | 版本 | 说明 |
|------|----------|------|------|
| 框架 | Vue3 | 3.4+ | 组合式API，TypeScript支持 |
| 构建工具 | Vite | 5.0+ | 快速开发构建 |
| UI组件库 | Element Plus | 2.5+ | 企业级组件 |
| 图表库 | ECharts | 5.5+ | 丰富的图表类型 |
| 表格组件 | AG-Grid | 31+ | 大数据量表格 |
| 状态管理 | Pinia | 2.1+ | Vue3官方状态管理 |
| HTTP客户端 | Axios | 1.6+ | API请求 |

**前端项目结构**：
```
frontend/
├── src/
│   ├── views/
│   │   ├── ChatView.vue      # 对话界面
│   │   ├── ResultView.vue    # 结果展示
│   │   └── HistoryView.vue   # 历史记录
│   ├── components/
│   │   ├── ChatInput.vue     # 问题输入
│   │   ├── DataTable.vue     # 数据表格
│   │   ├── ChartPanel.vue    # 图表面板
│   │   └── SqlPreview.vue    # SQL预览
│   ├── stores/
│   │   ├── chat.ts           # 对话状态
│   │   └── user.ts           # 用户状态
│   ├── api/
│   │   └── index.ts          # API封装
│   └── utils/
│       └── chart.ts          # 图表工具
├── package.json
└── vite.config.ts
```

---

### 五、部署层技术选型

| 组件 | 技术选型 | 版本 | 说明 |
|------|----------|------|------|
| 容器化 | Docker | 24+ | 应用容器化 |
| 编排 | Docker Compose | 2.20+ | 本地开发/小规模部署 |
| 反向代理 | Nginx | 1.24+ | 静态资源、负载均衡 |
| 监控 | Prometheus | 2.45+ | 指标采集 |
| 可视化 | Grafana | 10.0+ | 监控面板 |
| 日志 | Loki | 2.9+ | 日志聚合 |

**Docker Compose配置**：
```yaml
version: '3.8'
services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://user:pass@db:5432/agent
      - REDIS_URL=redis://redis:6379
      - DEEPSEEK_API_KEY=${DEEPSEEK_API_KEY}
    depends_on:
      - db
      - redis

  frontend:
    build: ./frontend
    ports:
      - "80:80"
    depends_on:
      - backend

  db:
    image: postgres:15
    volumes:
      - postgres_data:/var/lib/postgresql/data
    environment:
      - POSTGRES_DB=agent
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=pass

  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data

  milvus:
    image: milvusdb/milvus:v2.3.0
    ports:
      - "19530:19530"

volumes:
  postgres_data:
  redis_data:
```

---

### 六、技术选型决策表

| 决策点 | 选择 | 理由 |
|--------|------|------|
| LLM模型 | DeepSeek-V3 | 国产、性价比高、SQL能力强 |
| 后端框架 | FastAPI | 异步、自动文档、类型提示 |
| 主数据库 | PostgreSQL | 稳定、功能丰富、支持向量扩展 |
| 前端框架 | Vue3 | 生态完善、学习曲线平缓 |
| 图表库 | ECharts | 国产、功能强大、社区活跃 |
| 向量库 | Milvus | 开源、高性能、云原生 |

---

## 文档结构与内容规划

### 文件信息
- **文件名**: `AI-Agent项目案例-数据分析助手.md`
- **保存位置**: `d:\桌面\1\xm\AI-Agent项目案例-数据分析助手.md`

### 内容框架

#### 一、项目背景与目标（约200字）
- **具体问题**: 运营/销售团队需要数据分析，但不懂SQL，每次都要找技术同事帮忙
- **痛点**: 技术团队被简单查询请求淹没，业务方等待时间长
- **项目目标**: 让非技术人员用自然语言提问，自动生成SQL并返回结果
- **预期效果**: 业务自助查询率提升80%，技术团队释放50%时间

#### 二、Agent 架构设计（约400字）

**核心流程**：
```
用户提问 → 意图理解 → SQL生成 → 执行查询 → 结果可视化
```

**模块设计**：
| 模块 | 功能 | 技术选型 |
|------|------|----------|
| 问题理解 | 解析用户意图，提取关键实体 | DeepSeek-V3 |
| Schema理解 | 理解数据库表结构、字段含义 | 表结构文档 + 向量检索 |
| SQL生成 | 根据问题生成正确SQL | Prompt工程 + Few-shot |
| 安全执行 | SQL注入检测、权限控制 | 白名单 + 静态分析 |
| 结果展示 | 表格/图表自动选择 | ECharts + 自动推荐 |

**核心能力**：
- 多轮对话修正查询
- 错误SQL自动修复
- 敏感数据脱敏

#### 三、关键实现步骤（约500字）

**阶段一：基础能力（1周）**
1. 连接数据库，获取Schema信息
2. 实现单表查询SQL生成
3. 基础结果表格展示
4. 验证核心流程

**阶段二：能力增强（2周）**
1. 多表关联查询支持
2. 图表类型智能推荐
3. 查询历史记录
4. 常见问题模板库

**阶段三：安全与优化（1周）**
1. SQL注入防护
2. 查询超时限制
3. 敏感字段脱敏
4. 用户权限隔离

#### 四、成果与成效（约300字）

**量化成果**：
| 指标 | 上线前 | 上线后 |
|------|--------|--------|
| 业务自助查询率 | 20% | 85% |
| 平均等待时间 | 2小时 | 10秒 |
| 技术团队查询工单 | 50个/周 | 8个/周 |
| SQL准确率 | - | 92% |

**业务价值**：
- 运营团队可自助完成日报、周报数据
- 销售团队实时查看业绩排名
- 技术团队专注核心开发

#### 五、经验总结（约300字）

**成功经验**：
1. **Schema文档化**: 给每个表、字段写清楚业务含义，LLM理解更准确
2. **Few-shot示例**: 准备20个典型问答对，SQL生成准确率提升30%
3. **安全优先**: 白名单表+字段，禁止DELETE/UPDATE/DROP

**踩坑与解决**：
1. **字段歧义**: "销售额"是GMV还是实收？→ 建立业务术语词典
2. **复杂查询失败**: 多表关联易出错 → 拆分子查询逐步执行
3. **用户问法多样**: 同一问题不同表述 → 增加同义词映射

**后续优化**：
- 支持导出Excel/PDF
- 定时报表推送
- 数据异常预警

---

## 实现步骤

### Step 1: 创建文档骨架
- 创建 Markdown 文件
- 写入标题和章节结构

### Step 2: 填充核心内容
- 按章节顺序撰写内容
- 插入表格展示架构和成果
- 添加代码块展示技术栈和流程

### Step 3: 格式优化
- 检查 Markdown 格式规范
- 确保表格、列表正确渲染
- 控制总字数在 1000-2000 字

---

## 验证步骤

1. **内容完整性**: 检查五个章节是否完整
2. **字数控制**: 确保总字数在 1000-2000 字范围内
3. **格式正确**: Markdown 语法正确，表格可渲染
4. **逻辑连贯**: 内容前后呼应，结构合理
