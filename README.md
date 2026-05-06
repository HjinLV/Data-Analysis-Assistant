# DataAgent - 智能数据分析助手

<div align="center">

![Version](https://img.shields.io/badge/version-2.0.0-blue.svg)
![Python](https://img.shields.io/badge/Python-3.8+-green.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-orange.svg)
![License](https://img.shields.io/badge/license-MIT-purple.svg)

**用自然语言查询数据库，自动生成 SQL 和可视化报表**

[功能特性](#功能特性) • [快速开始](#快速开始) • [配置说明](#配置说明) • [API 文档](#api-文档)

</div>

---

## 项目简介

DataAgent 是一个基于 AI 的智能数据分析助手，让不懂 SQL 的业务人员也能轻松查询数据库。只需用自然语言提问，系统会自动生成 SQL 语句并返回可视化结果。

### 核心价值

- 🚀 **降低门槛**：无需学习 SQL，自然语言即可查询
- 🔒 **安全可靠**：多层安全检测，保护数据安全
- 📊 **智能可视化**：自动推荐图表类型，一键生成报表
- 🔌 **多数据库支持**：SQLite / MySQL / PostgreSQL
- 🤖 **多 LLM 引擎**：本地引擎 / Kimi / DeepSeek / OpenAI

---

## 功能特性

### 1. 自然语言转 SQL

```
用户输入: "各产品类别的销售额是多少"
系统输出: SELECT p.category AS 产品类别, SUM(o.amount) AS 销售额 
         FROM orders o JOIN products p ON o.product_id = p.id 
         GROUP BY p.category ORDER BY 销售额 DESC LIMIT 100
```

### 2. 多数据库支持

| 数据库 | 状态 | 依赖 |
|--------|------|------|
| SQLite | ✅ 支持 | 无需安装 |
| MySQL | ✅ 支持 | `pip install pymysql` |
| PostgreSQL | ✅ 支持 | `pip install psycopg2-binary` |

### 3. 多 LLM 引擎

| 引擎 | 说明 | 配置项 |
|------|------|--------|
| 本地引擎 | 基于关键词匹配，无需 API | 无需配置 |
| Kimi | Moonshot AI 大模型 | `KIMI_API_KEY` |
| DeepSeek | DeepSeek 大模型 | `DEEPSEEK_API_KEY` |
| OpenAI | GPT 系列模型 | `OPENAI_API_KEY` |

### 4. 安全防护

- ✅ 禁止 DELETE / DROP / UPDATE 等危险操作
- ✅ 只允许 SELECT 查询
- ✅ 自动添加 LIMIT 限制
- ✅ SQL 注入检测

---

## 快速开始

### 环境要求

- Python 3.8+
- 现代浏览器（Chrome / Firefox / Edge）

### 安装步骤

```bash
# 1. 克隆项目
git clone https://github.com/your-username/DataAgent.git
cd DataAgent

# 2. 安装依赖
cd backend
pip install -r requirements.txt

# 3. 初始化数据库（SQLite 示例数据）
python init_db.py

# 4. 启动后端服务
python main.py
```

### 访问应用

后端启动后，打开 `数据分析助手-前端界面.html` 即可使用。

---

## 配置说明

### 数据库配置

编辑 `backend/db_config.json`：

```json
{
    "current": "my_database",
    "connections": {
        "my_database": {
            "name": "我的数据库",
            "type": "mysql",
            "host": "localhost",
            "port": 3306,
            "database": "mydb",
            "user": "root",
            "password": "your_password",
            "description": "生产环境数据库"
        }
    }
}
```

**SQLite 配置示例**：
```json
{
    "name": "本地数据库",
    "type": "sqlite",
    "path": "data.db",
    "description": "SQLite 数据库"
}
```

### LLM API 配置

编辑 `backend/main.py` 顶部：

```python
KIMI_API_KEY = "your-kimi-api-key"
DEEPSEEK_API_KEY = "your-deepseek-api-key"
OPENAI_API_KEY = "your-openai-api-key"
```

---

## 项目结构

```
DataAgent/
├── README.md                          # 项目说明文档
├── AI-Agent项目案例-数据分析助手.md    # 项目案例文档
├── 数据分析助手-前端界面.html          # 前端界面
└── backend/
    ├── main.py                        # FastAPI 后端主程序
    ├── db_manager.py                  # 数据库管理模块
    ├── db_config.json                 # 数据库配置文件
    ├── init_db.py                     # 数据库初始化脚本
    ├── data_agent.db                  # SQLite 数据库（示例）
    └── requirements.txt               # Python 依赖
```

---

## API 文档

### 核心接口

#### 1. 自然语言查询

```http
POST /api/query
Content-Type: application/json

{
    "question": "各产品类别的销售额是多少",
    "engine": "kimi"
}
```

**响应示例**：
```json
{
    "success": true,
    "question": "各产品类别的销售额是多少",
    "sql": "SELECT p.category AS 产品类别, SUM(o.amount) AS 销售额 FROM orders o JOIN products p ON o.product_id = p.id GROUP BY p.category ORDER BY 销售额 DESC LIMIT 100",
    "columns": ["产品类别", "销售额"],
    "data": [
        {"产品类别": "企业版", "销售额": 456000},
        {"产品类别": "专业版", "销售额": 312000}
    ],
    "row_count": 2,
    "execution_time": 23
}
```

#### 2. 获取数据库结构

```http
GET /api/schema
```

#### 3. 获取数据库状态

```http
GET /api/database
```

#### 4. 健康检查

```http
GET /api/health
```

**响应示例**：
```json
{
    "status": "ok",
    "service": "DataAgent",
    "version": "2.0.0",
    "engines": {
        "local": {"available": true, "name": "本地引擎"},
        "kimi": {"available": true, "name": "Kimi (Moonshot)"}
    },
    "database": {
        "connected": true,
        "config": {
            "name": "默认SQLite数据库",
            "type": "sqlite"
        }
    }
}
```

### 接口列表

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/query` | POST | 自然语言查询 |
| `/api/schema` | GET | 获取数据库结构 |
| `/api/database` | GET | 获取当前数据库信息 |
| `/api/databases` | GET | 列出所有数据库连接 |
| `/api/history` | GET | 获取查询历史 |

---

## 技术栈

### 后端

- **框架**: FastAPI
- **数据库**: SQLite / MySQL / PostgreSQL
- **LLM**: Kimi / DeepSeek / OpenAI API
- **安全**: sqlparse SQL 解析

### 前端

- **框架**: 原生 HTML/CSS/JavaScript
- **图表**: ECharts
- **字体**: Noto Sans SC + JetBrains Mono

---

## 使用示例

### 示例查询

| 问题 | 生成的 SQL |
|------|-----------|
| 各产品类别的销售额 | `SELECT category, SUM(amount) FROM orders GROUP BY category` |
| 各地区订单数量排名 | `SELECT region, COUNT(*) FROM orders GROUP BY region ORDER BY COUNT(*) DESC` |
| 每月销售趋势 | `SELECT MONTH(created_at), SUM(amount) FROM orders GROUP BY MONTH(created_at)` |
| 客单价是多少 | `SELECT AVG(amount) FROM orders WHERE status = '已完成'` |

---

## 开发计划

- [ ] 支持更多数据库（Oracle、SQL Server）
- [ ] 添加数据导出功能（Excel / CSV）
- [ ] 定时报表推送
- [ ] 数据异常预警
- [ ] 多用户权限管理

---

## 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 提交 Pull Request

---

## 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

---

## 致谢

- [FastAPI](https://fastapi.tiangolo.com/) - 现代高性能 Web 框架
- [ECharts](https://echarts.apache.org/) - 强大的可视化图表库
- [Kimi](https://platform.kimi.com/) - Moonshot AI 大模型

---

<div align="center">

**⭐ 如果这个项目对你有帮助，请给一个 Star！**

</div>
