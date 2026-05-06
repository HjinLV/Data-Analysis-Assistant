"""
DataAgent - 智能数据分析助手后端
FastAPI + 多数据库支持 + LLM SQL生成引擎
"""
import os
import re
import time
import sqlparse
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from db_manager import db_manager

# ==================== LLM API Key 配置 ====================
# 请在此填入你的 API Key，或通过环境变量设置
KIMI_API_KEY = ""
DEEPSEEK_API_KEY = ""
OPENAI_API_KEY = ""

if not KIMI_API_KEY:
    KIMI_API_KEY = os.environ.get("KIMI_API_KEY", "")
if not DEEPSEEK_API_KEY:
    DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
if not OPENAI_API_KEY:
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")

app = FastAPI(title="DataAgent API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== 安全检测 ====================

FORBIDDEN_KEYWORDS = ['DELETE', 'DROP', 'TRUNCATE', 'UPDATE', 'INSERT', 'ALTER', 'CREATE', 'ATTACH', 'DETACH']

ALLOWED_TABLES = ['products', 'users', 'orders', 'query_history', 'business_terms']

SENSITIVE_FIELDS = ['phone', 'mobile', 'id_card', 'password', 'secret']


def validate_sql(sql: str) -> tuple[bool, str]:
    """SQL 安全检测，返回 (是否安全, 错误信息)"""
    sql_upper = sql.upper().strip()
    
    # 1. 检查禁止关键词
    for keyword in FORBIDDEN_KEYWORDS:
        # 用词边界匹配，避免误判
        pattern = r'\b' + keyword + r'\b'
        if re.search(pattern, sql_upper):
            return False, f"禁止执行 {keyword} 操作"
    
    # 2. 检查是否为 SELECT 语句
    if not sql_upper.startswith('SELECT'):
        return False, "只允许执行 SELECT 查询语句"
    
    # 3. 检查危险函数
    dangerous = ['LOAD_EXTENSION', 'WRITEFILE', 'READFILE', 'EXEC']
    for d in dangerous:
        if d in sql_upper:
            return False, f"禁止使用 {d} 函数"
    
    # 4. 检查 LIMIT（防止返回过多数据）
    if 'LIMIT' not in sql_upper:
        sql = sql.rstrip(';') + ' LIMIT 100'
    
    return True, sql


# ==================== 本地 SQL 生成引擎 ====================

# Few-shot 示例库
FEW_SHOT_EXAMPLES = [
    {
        "question": "查询所有产品的名称和价格",
        "sql": "SELECT name AS 产品名称, price AS 价格 FROM products LIMIT 100"
    },
    {
        "question": "各产品类别的订单总销售额是多少",
        "sql": "SELECT p.category AS 产品类别, SUM(o.amount) AS 销售额 FROM orders o JOIN products p ON o.product_id = p.id GROUP BY p.category ORDER BY 销售额 DESC LIMIT 100"
    },
    {
        "question": "最近一个月的订单数量",
        "sql": "SELECT COUNT(*) AS 订单数量 FROM orders WHERE created_at >= date('now', '-30 days') LIMIT 100"
    },
    {
        "question": "各地区订单数量和销售额排名",
        "sql": "SELECT region AS 地区, COUNT(*) AS 订单数, SUM(amount) AS 销售额 FROM orders GROUP BY region ORDER BY 销售额 DESC LIMIT 100"
    },
    {
        "question": "销售额最高的前5个产品",
        "sql": "SELECT p.name AS 产品名称, SUM(o.amount) AS 销售额, COUNT(*) AS 订单数 FROM orders o JOIN products p ON o.product_id = p.id GROUP BY p.name ORDER BY 销售额 DESC LIMIT 5"
    },
    {
        "question": "每个月的销售额趋势",
        "sql": "SELECT substr(created_at, 1, 7) AS 月份, SUM(amount) AS 销售额, COUNT(*) AS 订单数 FROM orders GROUP BY substr(created_at, 1, 7) ORDER BY 月份 LIMIT 100"
    },
    {
        "question": "各地区的用户数量",
        "sql": "SELECT region AS 地区, COUNT(*) AS 用户数量 FROM users GROUP BY region ORDER BY 用户数量 DESC LIMIT 100"
    },
    {
        "question": "新注册用户趋势",
        "sql": "SELECT substr(created_at, 1, 7) AS 月份, COUNT(*) AS 新增用户数 FROM users GROUP BY substr(created_at, 1, 7) ORDER BY 月份 LIMIT 100"
    },
    {
        "question": "客单价是多少",
        "sql": "SELECT ROUND(AVG(amount), 2) AS 客单价 FROM orders WHERE status = '已完成' LIMIT 100"
    },
    {
        "question": "各产品的订单数量",
        "sql": "SELECT p.name AS 产品名称, p.category AS 产品类别, COUNT(o.id) AS 订单数量, SUM(o.amount) AS 销售额 FROM orders o JOIN products p ON o.product_id = p.id GROUP BY p.name, p.category ORDER BY 订单数量 DESC LIMIT 100"
    },
]


def generate_sql_local(question: str) -> str:
    """
    本地 SQL 生成引擎（基于关键词匹配 + Few-shot）
    在没有 LLM API 时使用此方法
    """
    q = question.lower()
    
    # 关键词 → SQL 模板映射
    rules = [
        # 产品相关
        (r"产品.*(名称|列表|所有)", 
         "SELECT name AS 产品名称, category AS 产品类别, price AS 价格, status AS 状态 FROM products"),
        
        # 产品销售额排名
        (r"(产品|商品).*(销售|排名|top|前\d+)",
         "SELECT p.name AS 产品名称, p.category AS 产品类别, SUM(o.amount) AS 销售额, COUNT(o.id) AS 订单数 FROM orders o JOIN products p ON o.product_id = p.id GROUP BY p.name, p.category ORDER BY 销售额 DESC LIMIT 10"),
        
        # 产品类别
        (r"(类别|分类|产品线)",
         "SELECT p.category AS 产品类别, SUM(o.amount) AS 销售额, COUNT(o.id) AS 订单数 FROM orders o JOIN products p ON o.product_id = p.id GROUP BY p.category ORDER BY 销售额 DESC"),
        
        # 地区相关
        (r"(地区|区域|大区).*(分布|排名|订单)",
         "SELECT region AS 地区, COUNT(*) AS 订单数, SUM(amount) AS 销售额, ROUND(AVG(amount), 2) AS 平均订单额 FROM orders GROUP BY region ORDER BY 销售额 DESC"),
        
        # 用户相关
        (r"(用户|客户).*(数量|多少|总数)",
         "SELECT COUNT(*) AS 用户总数 FROM users"),
        
        # 新增用户趋势
        (r"(新增|注册).*(用户|客户).*(趋势|月)",
         "SELECT substr(created_at, 1, 7) AS 月份, COUNT(*) AS 新增用户数 FROM users GROUP BY substr(created_at, 1, 7) ORDER BY 月份"),
        
        # 地区用户
        (r"(地区|区域).*(用户|客户)",
         "SELECT region AS 地区, COUNT(*) AS 用户数量 FROM users GROUP BY region ORDER BY 用户数量 DESC"),
        
        # 月度趋势
        (r"(月|月份|每月).*(销售|趋势|营收)",
         "SELECT substr(created_at, 1, 7) AS 月份, SUM(amount) AS 销售额, COUNT(*) AS 订单数 FROM orders GROUP BY substr(created_at, 1, 7) ORDER BY 月份"),
        
        # 总销售额
        (r"(总|全部|所有).*(销售|营收|收入|流水)",
         "SELECT SUM(amount) AS 总销售额, COUNT(*) AS 总订单数, ROUND(AVG(amount), 2) AS 客单价 FROM orders"),
        
        # 客单价
        (r"客单价|平均.*订单|单均价",
         "SELECT ROUND(AVG(amount), 2) AS 客单价, COUNT(*) AS 订单数 FROM orders WHERE status = '已完成'"),
        
        # 订单数
        (r"订单.*(数量|多少|总数|统计)",
         "SELECT COUNT(*) AS 订单总数 FROM orders"),
        
        # 最近/本月
        (r"(本月|这个月|最近.*月)",
         "SELECT SUM(amount) AS 本月销售额, COUNT(*) AS 本月订单数 FROM orders WHERE substr(created_at, 1, 7) = substr(date('now', 'localtime'), 1, 7)"),
    ]
    
    for pattern, sql in rules:
        if re.search(pattern, q):
            return sql
    
    # 默认：返回订单概览
    return "SELECT substr(created_at, 1, 7) AS 月份, COUNT(*) AS 订单数, SUM(amount) AS 销售额 FROM orders GROUP BY substr(created_at, 1, 7) ORDER BY 月份 DESC LIMIT 12"


def generate_sql_with_llm(question: str, engine: str = "kimi") -> str:
    """
    使用 LLM 生成 SQL（支持 Kimi / DeepSeek / OpenAI）
    如果 API Key 未配置或调用失败，回退到本地引擎
    """
    schema = db_manager.get_schema_info()
    
    few_shot = "\n".join([
        f"问题: {ex['question']}\nSQL: {ex['sql']}" 
        for ex in FEW_SHOT_EXAMPLES[:6]
    ])
    
    # 获取当前数据库类型
    db_config = db_manager.get_current_config()
    db_type = db_config.type if db_config else "sqlite"
    
    system_prompt = f"""你是一个 SQL 专家。根据用户问题和数据库 Schema 生成正确的 {db_type.upper()} SQL 查询。

## 数据库 Schema
{schema}

## Few-shot 示例
{few_shot}

## 规则
1. 只生成 SELECT 语句
2. 使用 AS 给列取中文别名
3. 添加 LIMIT 100 限制
4. 只输出纯 SQL，不要解释"""

    # 根据引擎选择配置
    if engine == "kimi":
        api_key = KIMI_API_KEY
        base_url = "https://api.moonshot.cn/v1"
        model = "moonshot-v1-8k"  # Kimi 模型
    elif engine == "deepseek":
        api_key = DEEPSEEK_API_KEY
        base_url = "https://api.deepseek.com/v1"
        model = "deepseek-chat"
    elif engine == "openai":
        api_key = OPENAI_API_KEY
        base_url = "https://api.openai.com/v1"
        model = "gpt-3.5-turbo"
    else:
        return generate_sql_local(question)
    
    if not api_key:
        print(f"{engine.upper()} API Key 未配置，使用本地引擎")
        return generate_sql_local(question)
    
    try:
        from openai import OpenAI
        
        client = OpenAI(api_key=api_key, base_url=base_url)
        
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question}
            ],
            temperature=0.1,
            max_tokens=500
        )
        
        sql = response.choices[0].message.content.strip()
        # 清理可能的 markdown 代码块标记
        sql = re.sub(r'```sql\s*', '', sql, flags=re.IGNORECASE)
        sql = re.sub(r'```\s*', '', sql)
        sql = sql.strip().rstrip(';')
        
        print(f"[{engine.upper()}] SQL 生成成功")
        return sql
        
    except Exception as e:
        print(f"{engine.upper()} 调用失败: {e}，回退到本地引擎")
        return generate_sql_local(question)


# ==================== API 模型 ====================

class QueryRequest(BaseModel):
    question: str
    use_llm: bool = False
    engine: str = "local"  # local, kimi, deepseek, openai


class QueryResponse(BaseModel):
    success: bool
    question: str
    sql: str
    columns: list[str]
    data: list[dict]
    row_count: int
    execution_time: int
    message: Optional[str] = None


class HistoryItem(BaseModel):
    id: int
    question: str
    sql_query: str
    status: str
    row_count: Optional[int]
    execution_time: Optional[int]
    created_at: str


class SchemaInfo(BaseModel):
    tables: list[dict]


# ==================== API 路由 ====================

@app.get("/api/health")
async def health():
    """健康检查，返回可用引擎和数据库状态"""
    engines = {
        "local": {"available": True, "name": "本地引擎"},
        "kimi": {"available": bool(KIMI_API_KEY), "name": "Kimi (Moonshot)"},
        "deepseek": {"available": bool(DEEPSEEK_API_KEY), "name": "DeepSeek"},
        "openai": {"available": bool(OPENAI_API_KEY), "name": "OpenAI"},
    }
    db_status = db_manager.get_status()
    
    return {
        "status": "ok",
        "service": "DataAgent",
        "version": "2.0.0",
        "engines": engines,
        "database": db_status
    }


@app.get("/api/database")
async def get_database_info():
    """获取当前数据库信息"""
    return db_manager.get_status()


@app.get("/api/databases")
async def list_databases():
    """列出所有可用的数据库连接"""
    return {
        "current": db_manager.current_key,
        "connections": {
            key: {
                "name": cfg.name,
                "type": cfg.type,
                "description": cfg.description
            }
            for key, cfg in db_manager.configs.items()
        }
    }


@app.get("/api/schema")
async def get_schema():
    """获取数据库 Schema"""
    tables = db_manager.get_tables_info()
    return {"tables": tables}


@app.post("/api/query", response_model=QueryResponse)
async def execute_query(request: QueryRequest):
    """
    核心接口：自然语言 → SQL → 执行 → 返回结果
    支持引擎: local, kimi, deepseek, openai
    """
    start_time = time.time()
    
    # 1. 生成 SQL
    if request.engine == "local":
        sql = generate_sql_local(request.question)
    else:
        sql = generate_sql_with_llm(request.question, engine=request.engine)
    
    # 2. 安全检测
    is_safe, result = validate_sql(sql)
    if not is_safe:
        return QueryResponse(
            success=False,
            question=request.question,
            sql=sql,
            columns=[],
            data=[],
            row_count=0,
            execution_time=int((time.time() - start_time) * 1000),
            message=f"安全检测未通过: {result}"
        )
    
    sql = result  # 可能被添加了 LIMIT
    
    # 3. 执行查询
    try:
        columns, data = db_manager.execute_query(sql)
        
        execution_time = int((time.time() - start_time) * 1000)
        
        return QueryResponse(
            success=True,
            question=request.question,
            sql=sql,
            columns=columns,
            data=data,
            row_count=len(data),
            execution_time=execution_time,
            message="查询成功"
        )
        
    except Exception as e:
        execution_time = int((time.time() - start_time) * 1000)
        
        return QueryResponse(
            success=False,
            question=request.question,
            sql=sql,
            columns=[],
            data=[],
            row_count=0,
            execution_time=execution_time,
            message=f"SQL 执行错误: {str(e)}"
        )


@app.get("/api/history")
async def get_history(limit: int = 20):
    """获取查询历史"""
    try:
        columns, rows = db_manager.execute_query(
            f"SELECT id, question, sql_query, status, row_count, execution_time, created_at FROM query_history ORDER BY id DESC LIMIT {limit}"
        )
        return rows
    except:
        return []


@app.get("/api/stats")
async def get_stats():
    """获取系统统计信息"""
    try:
        _, tables_info = db_manager.execute_query(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        stats = {"tables": len(tables_info)}
        return stats
    except:
        return {"tables": 0}


# ==================== 启动 ====================

if __name__ == "__main__":
    import uvicorn
    print("=" * 50)
    print("  DataAgent - 智能数据分析助手")
    print("  后端服务启动中...")
    print("=" * 50)
    uvicorn.run(app, host="0.0.0.0", port=8000)
