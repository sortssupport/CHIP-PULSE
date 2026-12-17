"""Knowledge Base SQLite Database Interface."""
import aiosqlite
import json
import logging
import os
import uuid
import yaml

from .models import TestCaseRecord, RuleRecord, PastResultRecord

logger = logging.getLogger("ethernet_agent.kb.db")

class KnowledgeBaseDB:
    def __init__(self):
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.yaml")
        try:
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)
                raw_db = config.get("knowledge_base", {}).get("db_path", "ethernet_agent.db")
        except Exception:
            raw_db = "ethernet_agent.db"
            
        if not os.path.isabs(raw_db):
            backend_dir = os.path.dirname(os.path.dirname(__file__))
            self.db_path = os.path.join(backend_dir, raw_db)
        else:
            self.db_path = raw_db

        # Ensure directory exists
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._initialized = False

    async def init_db(self):
        """Initialize tables if they don't exist."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                CREATE TABLE IF NOT EXISTS test_cases (
                    id TEXT PRIMARY KEY,
                    requirement_id TEXT,
                    name TEXT,
                    description TEXT,
                    category TEXT,
                    stimulus TEXT,
                    stimulus_type TEXT,
                    expected_response TEXT,
                    timeout_ms INTEGER,
                    severity TEXT,
                    risk_score REAL,
                    timestamp REAL,
                    version INTEGER
                )
            ''')
            await db.execute('''
                CREATE TABLE IF NOT EXISTS rules (
                    id TEXT PRIMARY KEY,
                    name TEXT,
                    pattern TEXT,
                    description TEXT,
                    confidence REAL,
                    timestamp REAL
                )
            ''')
            await db.execute('''
                CREATE TABLE IF NOT EXISTS past_results (
                    id TEXT PRIMARY KEY,
                    test_id TEXT,
                    run_id TEXT,
                    status TEXT,
                    rtt_ms REAL,
                    raw_log TEXT,
                    reasoning TEXT,
                    root_cause TEXT,
                    suggested_fix TEXT,
                    mcu_profile TEXT,
                    timestamp REAL
                )
            ''')
            await db.commit()
            self._initialized = True

    async def _ensure_initialized(self):
        if not self._initialized:
            await self.init_db()

    async def save_test_cases(self, test_cases: list):
        await self._ensure_initialized()
        async with aiosqlite.connect(self.db_path) as db:
            for tc in test_cases:
                await db.execute('''
                    INSERT OR REPLACE INTO test_cases 
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    tc.get("id"), tc.get("requirement_id"), tc.get("name"), tc.get("description"),
                    tc.get("category"), tc.get("stimulus"), tc.get("stimulus_type"),
                    tc.get("expected_response"), tc.get("timeout_ms"), tc.get("severity"),
                    tc.get("risk_score"), tc.get("timestamp", 0), tc.get("version", 1)
                ))
            await db.commit()

    async def get_test_cases(self) -> list:
        await self._ensure_initialized()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('SELECT * FROM test_cases') as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]

    async def save_results(self, results: list, run_id: str, mcu_profile: str):
        await self._ensure_initialized()
        async with aiosqlite.connect(self.db_path) as db:
            for r in results:
                await db.execute('''
                    INSERT INTO past_results 
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    str(uuid.uuid4()), r.get("test_id"), run_id, r.get("status"),
                    r.get("rtt_ms", 0), r.get("raw_log", ""), r.get("reasoning", ""),
                    r.get("root_cause", ""), r.get("suggested_fix", ""),
                    mcu_profile, r.get("timestamp", 0)
                ))
            await db.commit()

    async def get_recent_results(self, limit: int = 50) -> list:
        await self._ensure_initialized()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute('SELECT * FROM past_results ORDER BY timestamp DESC LIMIT ?', (limit,)) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]

    async def get_stats(self) -> dict:
        """Get counts for all tables in the knowledge base."""
        await self._ensure_initialized()
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute('SELECT COUNT(*) FROM test_cases') as cursor:
                test_cases_count = (await cursor.fetchone())[0]
            async with db.execute('SELECT COUNT(*) FROM past_results') as cursor:
                past_results_count = (await cursor.fetchone())[0]
            async with db.execute('SELECT COUNT(*) FROM rules') as cursor:
                rules_count = (await cursor.fetchone())[0]
                
            return {
                "test_cases": test_cases_count,
                "past_results": past_results_count,
                "rules": rules_count
            }
