"""
cache.py - SQLite 持久化缓存模块

功能：
1. 缓存 API 获取的数据（金价、新闻等）
2. 缓存 LLM 的回复（三元组、投资建议）
3. 支持 TTL 过期控制
4. 自动清理过期数据

使用方式：
    from cache import Cache
    cache = Cache()
    cache.set("key", data, ttl=3600)
    data = cache.get("key")
"""

import sqlite3
import json
import hashlib
import time
from datetime import datetime
from typing import Any, Optional
from pathlib import Path

from logger import get_logger

logger = get_logger("cache")

# 数据库文件路径
DB_PATH = Path(__file__).parent / "data" / "cache.db"


class Cache:
    """SQLite 持久化缓存类。"""
    
    def __init__(self, db_path: str = None):
        """
        初始化缓存。
        
        Args:
            db_path: 数据库文件路径，默认使用 data/cache.db
        """
        self.db_path = db_path or str(DB_PATH)
        
        # 确保目录存在
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        # 初始化数据库
        self._init_db()
        logger.info(f"缓存初始化完成: {self.db_path}")
    
    def _init_db(self):
        """初始化数据库表。"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 主缓存表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL,
                    category TEXT DEFAULT 'general'
                )
            """)
            
            # 创建索引
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_expires_at ON cache(expires_at)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_category ON cache(category)
            """)
            
            conn.commit()
    
    def _serialize(self, value: Any) -> str:
        """将任意对象序列化为 JSON 字符串。"""
        return json.dumps(value, ensure_ascii=False, default=str)
    
    def _deserialize(self, value: str) -> Any:
        """将 JSON 字符串反序列化为对象。"""
        return json.loads(value)
    
    def set(self, key: str, value: Any, ttl: int = 3600, category: str = "general") -> bool:
        """
        设置缓存。
        
        Args:
            key: 缓存键
            value: 缓存值（任意可序列化对象）
            ttl: 过期时间（秒），默认 1 小时
            category: 分类（方便批量清理）
        
        Returns:
            bool: 是否成功
        """
        try:
            now = time.time()
            expires_at = now + ttl if ttl > 0 else None
            serialized = self._serialize(value)
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO cache (key, value, created_at, expires_at, category)
                    VALUES (?, ?, ?, ?, ?)
                """, (key, serialized, now, expires_at, category))
                conn.commit()
            
            logger.debug(f"缓存写入: {key} (TTL: {ttl}s, 分类: {category})")
            return True
            
        except Exception as e:
            logger.error(f"缓存写入失败: {key} - {e}")
            return False
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取缓存。
        
        Args:
            key: 缓存键
            default: 默认值（缓存不存在或已过期时返回）
        
        Returns:
            缓存值或默认值
        """
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT value, expires_at FROM cache WHERE key = ?
                """, (key,))
                
                row = cursor.fetchone()
                
                if row is None:
                    return default
                
                value, expires_at = row
                
                # 检查是否过期
                if expires_at is not None and expires_at < time.time():
                    # 过期，删除并返回默认值
                    self.delete(key)
                    logger.debug(f"缓存已过期: {key}")
                    return default
                
                logger.debug(f"缓存命中: {key}")
                return self._deserialize(value)
                
        except Exception as e:
            logger.error(f"缓存读取失败: {key} - {e}")
            return default
    
    def delete(self, key: str) -> bool:
        """删除缓存。"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM cache WHERE key = ?", (key,))
                conn.commit()
            return True
        except Exception as e:
            logger.error(f"缓存删除失败: {key} - {e}")
            return False
    
    def clear_category(self, category: str) -> int:
        """清除指定分类的所有缓存。"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM cache WHERE category = ?", (category,))
                deleted = cursor.rowcount
                conn.commit()
            logger.info(f"清除分类 '{category}' 的 {deleted} 条缓存")
            return deleted
        except Exception as e:
            logger.error(f"清除分类失败: {category} - {e}")
            return 0
    
    def clear_expired(self) -> int:
        """清除所有过期缓存。"""
        try:
            now = time.time()
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM cache WHERE expires_at IS NOT NULL AND expires_at < ?", (now,))
                deleted = cursor.rowcount
                conn.commit()
            logger.info(f"清除 {deleted} 条过期缓存")
            return deleted
        except Exception as e:
            logger.error(f"清除过期缓存失败: {e}")
            return 0
    
    def clear_all(self) -> int:
        """清除所有缓存。"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM cache")
                deleted = cursor.rowcount
                conn.commit()
            logger.info(f"清除所有缓存，共 {deleted} 条")
            return deleted
        except Exception as e:
            logger.error(f"清除所有缓存失败: {e}")
            return 0
    
    def get_stats(self) -> dict:
        """获取缓存统计信息。"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # 总数
                cursor.execute("SELECT COUNT(*) FROM cache")
                total = cursor.fetchone()[0]
                
                # 分类统计
                cursor.execute("SELECT category, COUNT(*) FROM cache GROUP BY category")
                categories = dict(cursor.fetchall())
                
                # 过期数
                now = time.time()
                cursor.execute("SELECT COUNT(*) FROM cache WHERE expires_at IS NOT NULL AND expires_at < ?", (now,))
                expired = cursor.fetchone()[0]
                
                return {
                    "total": total,
                    "expired": expired,
                    "categories": categories,
                    "db_path": self.db_path,
                }
        except Exception as e:
            logger.error(f"获取统计失败: {e}")
            return {}


# ============ 便捷函数 ============

# 全局缓存实例
_cache_instance: Optional[Cache] = None


def get_cache() -> Cache:
    """获取全局缓存实例。"""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = Cache()
    return _cache_instance


def cache_key(*args) -> str:
    """根据参数生成缓存键。"""
    key_str = json.dumps(args, ensure_ascii=False, default=str, sort_keys=True)
    return hashlib.md5(key_str.encode()).hexdigest()


# ============ 装饰器 ============

def cached(ttl: int = 3600, category: str = "general"):
    """
    缓存装饰器。
    
    用法：
        @cached(ttl=600, category="price")
        def get_gold_price():
            ...
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            # 生成缓存键
            key = f"{func.__module__}.{func.__name__}:{cache_key(args, kwargs)}"
            
            cache = get_cache()
            
            # 尝试从缓存获取
            result = cache.get(key)
            if result is not None:
                logger.debug(f"函数缓存命中: {func.__name__}")
                return result
            
            # 调用原函数
            result = func(*args, **kwargs)
            
            # 存入缓存
            if result is not None:
                cache.set(key, result, ttl=ttl, category=category)
            
            return result
        
        return wrapper
    return decorator


# ============ 数据类型专用缓存 ============

def cache_price_data(data: dict, ttl: int = 300):
    """缓存价格数据。"""
    cache = get_cache()
    cache.set("price:latest", data, ttl=ttl, category="price")


def get_cached_price_data() -> Optional[dict]:
    """获取缓存的价格数据。"""
    cache = get_cache()
    return cache.get("price:latest")


def cache_news_data(data: list, ttl: int = 600):
    """缓存新闻数据。"""
    cache = get_cache()
    # 将 NewsItem 转为可序列化格式
    serializable = []
    for item in data:
        serializable.append({
            "title": item.title,
            "source": item.source,
            "timestamp": item.timestamp.isoformat(),
            "narrative": item.narrative.value,
            "sentiment_score": item.sentiment_score,
            "is_real": item.is_real,
        })
    cache.set("news:latest", serializable, ttl=ttl, category="news")


def get_cached_news_data() -> Optional[list]:
    """获取缓存的新闻数据（原始格式）。"""
    cache = get_cache()
    return cache.get("news:latest")


def cache_llm_triples(news_titles: tuple, triples: list, ttl: int = 3600):
    """
    缓存 LLM 提取的三元组。
    
    Args:
        news_titles: 新闻标题 tuple（用于生成键）
        triples: 三元组列表
        ttl: 过期时间（默认 1 小时）
    """
    cache = get_cache()
    key = f"llm:triples:{cache_key(news_titles)}"
    cache.set(key, triples, ttl=ttl, category="llm")


def get_cached_llm_triples(news_titles: tuple) -> Optional[list]:
    """获取缓存的三元组。"""
    cache = get_cache()
    key = f"llm:triples:{cache_key(news_titles)}"
    return cache.get(key)


def cache_llm_advice(params_hash: str, advice: dict, ttl: int = 1800):
    """
    缓存 LLM 生成的投资建议。
    
    Args:
        params_hash: 参数哈希（价格、情绪等组合）
        advice: 建议数据
        ttl: 过期时间（默认 30 分钟）
    """
    cache = get_cache()
    key = f"llm:advice:{params_hash}"
    cache.set(key, advice, ttl=ttl, category="llm")


def get_cached_llm_advice(params_hash: str) -> Optional[dict]:
    """获取缓存的投资建议。"""
    cache = get_cache()
    key = f"llm:advice:{params_hash}"
    return cache.get(key)


# ============ 模块测试 ============
if __name__ == "__main__":
    print("=" * 50)
    print("cache.py - SQLite 缓存模块测试")
    print("=" * 50)
    
    cache = Cache()
    
    # 测试基本操作
    print("\n1. 基本读写测试:")
    cache.set("test:string", "Hello, World!", ttl=60)
    cache.set("test:dict", {"name": "GoldWatcher", "version": "2.0"}, ttl=60)
    cache.set("test:list", [1, 2, 3, 4, 5], ttl=60)
    
    print(f"   string: {cache.get('test:string')}")
    print(f"   dict: {cache.get('test:dict')}")
    print(f"   list: {cache.get('test:list')}")
    
    # 测试过期
    print("\n2. 过期测试:")
    cache.set("test:expire", "短期数据", ttl=1)
    print(f"   立即读取: {cache.get('test:expire')}")
    import time
    time.sleep(1.5)
    print(f"   1.5秒后: {cache.get('test:expire', '已过期')}")
    
    # 统计
    print("\n3. 缓存统计:")
    stats = cache.get_stats()
    print(f"   总数: {stats.get('total')}")
    print(f"   分类: {stats.get('categories')}")
    
    # 清理
    print("\n4. 清理测试:")
    deleted = cache.clear_expired()
    print(f"   清理过期: {deleted} 条")
    
    print("\n" + "=" * 50)
    print(f"✅ 缓存数据库: {cache.db_path}")
