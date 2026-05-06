"""
数据库连接管理模块
支持 SQLite / MySQL / PostgreSQL 多种数据库
后端人员通过 db_config.json 配置数据库连接
"""
import os
import json
import sqlite3
from typing import Optional, Dict, Any, List
from dataclasses import dataclass


@dataclass
class DatabaseConfig:
    """数据库配置"""
    name: str
    type: str
    description: str = ""
    # SQLite
    path: str = ""
    # MySQL / PostgreSQL
    host: str = "localhost"
    port: int = 3306
    database: str = ""
    user: str = ""
    password: str = ""
    schema: str = ""  # PostgreSQL schema


class DatabaseManager:
    """数据库管理器"""
    
    def __init__(self, config_path: str = None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), "db_config.json")
        
        self.config_path = config_path
        self.configs: Dict[str, DatabaseConfig] = {}
        self.current_key: str = ""
        self._connection = None
        
        self.load_config()
    
    def load_config(self):
        """加载配置文件"""
        if not os.path.exists(self.config_path):
            # 创建默认配置
            self._create_default_config()
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        self.current_key = data.get("current", "")
        connections = data.get("connections", {})
        
        for key, cfg in connections.items():
            self.configs[key] = DatabaseConfig(
                name=cfg.get("name", key),
                type=cfg.get("type", "sqlite"),
                description=cfg.get("description", ""),
                path=cfg.get("path", ""),
                host=cfg.get("host", "localhost"),
                port=cfg.get("port", 3306),
                database=cfg.get("database", ""),
                user=cfg.get("user", ""),
                password=cfg.get("password", ""),
                schema=cfg.get("schema", ""),
            )
    
    def _create_default_config(self):
        """创建默认配置文件"""
        default_config = {
            "current": "default_sqlite",
            "connections": {
                "default_sqlite": {
                    "name": "默认SQLite数据库",
                    "type": "sqlite",
                    "path": "data_agent.db",
                    "description": "本地示例数据库"
                }
            }
        }
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(default_config, f, ensure_ascii=False, indent=2)
    
    def get_current_config(self) -> Optional[DatabaseConfig]:
        """获取当前数据库配置"""
        return self.configs.get(self.current_key)
    
    def get_connection(self):
        """获取数据库连接"""
        config = self.get_current_config()
        if not config:
            raise ValueError("未配置数据库连接")
        
        if config.type == "sqlite":
            db_path = config.path
            if not os.path.isabs(db_path):
                db_path = os.path.join(os.path.dirname(__file__), db_path)
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            return conn
        
        elif config.type == "mysql":
            try:
                import pymysql
                conn = pymysql.connect(
                    host=config.host,
                    port=config.port,
                    database=config.database,
                    user=config.user,
                    password=config.password,
                    charset='utf8mb4',
                    cursorclass=pymysql.cursors.DictCursor
                )
                return conn
            except ImportError:
                raise ImportError("请安装 pymysql: pip install pymysql")
        
        elif config.type == "postgresql":
            try:
                import psycopg2
                from psycopg2.extras import RealDictCursor
                conn = psycopg2.connect(
                    host=config.host,
                    port=config.port,
                    database=config.database,
                    user=config.user,
                    password=config.password,
                    options=f"-c search_path={config.schema}" if config.schema else ""
                )
                return conn
            except ImportError:
                raise ImportError("请安装 psycopg2: pip install psycopg2-binary")
        
        else:
            raise ValueError(f"不支持的数据库类型: {config.type}")
    
    def get_schema_info(self) -> str:
        """获取数据库 Schema 信息（用于 LLM Prompt）"""
        config = self.get_current_config()
        conn = self.get_connection()
        
        schema_parts = []
        
        if config.type == "sqlite":
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
            tables = [row[0] for row in cur.fetchall()]
            
            for table in tables:
                cur.execute(f"PRAGMA table_info({table})")
                columns = cur.fetchall()
                col_info = [f"  - {col[1]} ({col[2]})" for col in columns]
                
                cur.execute(f"SELECT * FROM {table} LIMIT 2")
                rows = cur.fetchall()
                examples = ["  | " + " | ".join(str(v) for v in row) + " |" for row in rows] if rows else []
                
                schema_parts.append(f"表: {table}\n字段:\n" + "\n".join(col_info))
                if examples:
                    schema_parts.append(f"示例数据:\n" + "\n".join(examples))
        
        elif config.type in ["mysql", "postgresql"]:
            cur = conn.cursor()
            if config.type == "mysql":
                cur.execute(f"SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = '{config.database}'")
            else:
                cur.execute(f"SELECT table_name FROM information_schema.tables WHERE table_schema = '{config.schema or 'public'}'")
            
            tables = [row[0] if isinstance(row, dict) else row['table_name'] if isinstance(row, dict) else row[0] for row in cur.fetchall()]
            
            for table in tables:
                if config.type == "mysql":
                    cur.execute(f"DESCRIBE `{table}`")
                else:
                    cur.execute(f"SELECT column_name, data_type FROM information_schema.columns WHERE table_name = '{table}' AND table_schema = '{config.schema or 'public'}'")
                
                columns = cur.fetchall()
                col_info = []
                for col in columns:
                    if isinstance(col, dict):
                        col_info.append(f"  - {col.get('Field', col.get('column_name', ''))} ({col.get('Type', col.get('data_type', ''))})")
                    else:
                        col_info.append(f"  - {col[0]} ({col[1]})")
                
                schema_parts.append(f"表: {table}\n字段:\n" + "\n".join(col_info))
        
        conn.close()
        return "\n\n".join(schema_parts)
    
    def get_tables_info(self) -> List[Dict[str, Any]]:
        """获取所有表的详细信息（用于 API）"""
        config = self.get_current_config()
        conn = self.get_connection()
        cur = conn.cursor()
        
        tables = []
        
        if config.type == "sqlite":
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
            table_names = [row[0] for row in cur.fetchall()]
            
            for table_name in table_names:
                cur.execute(f"PRAGMA table_info({table_name})")
                columns = []
                for col in cur.fetchall():
                    columns.append({
                        "name": col[1],
                        "type": col[2],
                        "not_null": bool(col[3]),
                        "default": col[4],
                    })
                
                cur.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cur.fetchone()[0]
                
                tables.append({
                    "name": table_name,
                    "columns": columns,
                    "row_count": count
                })
        
        elif config.type in ["mysql", "postgresql"]:
            if config.type == "mysql":
                cur.execute(f"SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = '{config.database}'")
            else:
                cur.execute(f"SELECT table_name FROM information_schema.tables WHERE table_schema = '{config.schema or 'public'}'")
            
            table_names = [row[0] if isinstance(row, dict) else row[0] for row in cur.fetchall()]
            
            for table_name in table_names:
                if config.type == "mysql":
                    cur.execute(f"DESCRIBE `{table_name}`")
                    columns = []
                    for col in cur.fetchall():
                        if isinstance(col, dict):
                            columns.append({
                                "name": col.get('Field', ''),
                                "type": col.get('Type', ''),
                                "not_null": col.get('Null', 'YES') == 'NO',
                                "default": col.get('Default', ''),
                            })
                        else:
                            columns.append({
                                "name": col[0],
                                "type": col[1],
                                "not_null": col[2] == 'NO',
                                "default": col[4],
                            })
                else:
                    cur.execute(f"""
                        SELECT column_name, data_type, is_nullable, column_default 
                        FROM information_schema.columns 
                        WHERE table_name = '{table_name}' AND table_schema = '{config.schema or 'public'}'
                    """)
                    columns = []
                    for col in cur.fetchall():
                        if isinstance(col, dict):
                            columns.append({
                                "name": col.get('column_name', ''),
                                "type": col.get('data_type', ''),
                                "not_null": col.get('is_nullable', 'YES') == 'NO',
                                "default": col.get('column_default', ''),
                            })
                        else:
                            columns.append({
                                "name": col[0],
                                "type": col[1],
                                "not_null": col[2] == 'NO',
                                "default": col[3],
                            })
                
                cur.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cur.fetchone()[0] if not isinstance(cur.fetchone(), dict) else cur.fetchone().get('COUNT(*)', 0)
                
                tables.append({
                    "name": table_name,
                    "columns": columns,
                    "row_count": count
                })
        
        conn.close()
        return tables
    
    def execute_query(self, sql: str) -> tuple:
        """执行 SQL 查询，返回 (columns, rows)"""
        conn = self.get_connection()
        cur = conn.cursor()
        
        cur.execute(sql)
        
        # 获取列名
        if cur.description:
            columns = [desc[0] for desc in cur.description]
        else:
            columns = []
        
        # 获取数据
        rows = cur.fetchall()
        
        # 转换为字典列表
        data = []
        for row in rows:
            if isinstance(row, dict):
                data.append(row)
            else:
                data.append(dict(zip(columns, row)))
        
        conn.close()
        return columns, data
    
    def get_status(self) -> Dict[str, Any]:
        """获取数据库状态信息"""
        config = self.get_current_config()
        if not config:
            return {"connected": False, "error": "未配置数据库"}
        
        try:
            conn = self.get_connection()
            conn.close()
            
            # 隐藏敏感信息
            safe_config = {
                "key": self.current_key,
                "name": config.name,
                "type": config.type,
                "description": config.description,
            }
            
            if config.type == "sqlite":
                safe_config["path"] = config.path
            else:
                safe_config["host"] = config.host
                safe_config["port"] = config.port
                safe_config["database"] = config.database
            
            return {
                "connected": True,
                "config": safe_config,
                "available_connections": list(self.configs.keys())
            }
        except Exception as e:
            return {"connected": False, "error": str(e)}


# 全局数据库管理器实例
db_manager = DatabaseManager()
