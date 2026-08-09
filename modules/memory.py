import os
from datetime import datetime
import sqlite3

import chromadb

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tars_memory.db")
CHROMA_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tars_facts_db")


class TarsMemory:
    """
    conversations / token_usage: raman in SQLite (jurnal + statistici, nu au nevoie de RAG)
    """

    def __init__(self, db_path=DB_PATH, chroma_path=CHROMA_PATH, recent_limit=6):
        self.db_path = db_path
        self.recent_limit = recent_limit
        self._init_sqlite()

        chroma_client = chromadb.PersistentClient(path=chroma_path)
        self.facts = chroma_client.get_or_create_collection("facts")

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_sqlite(self):
        conn = self._connect()
        c = conn.cursor()
        c.execute("""CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            role TEXT,
            content TEXT,
            archived INTEGER DEFAULT 0
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS token_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            category TEXT,
            prompt_tokens INTEGER,
            completion_tokens INTEGER
        )""")
        conn.commit()
        conn.close()

    # ---------- Fapte (RAG - ChromaDB) ----------
    def set_fact(self, key, value):
        self.facts.upsert(documents=[value], metadatas=[{"key": key}], ids=[key])

    def get_all_facts(self):
        data = self.facts.get()
        if not data["ids"]:
            return []
        return list(zip(data["ids"], data["documents"]))

    def retrieve_relevant_facts(self, query, k=3):
        """Cauta semantic in ChromaDB doar faptele relevante pentru mesajul curent."""
        count = self.facts.count()
        if count == 0:
            return []
        k = min(k, count)
        results = self.facts.query(query_texts=[query], n_results=k)
        ids = results["ids"][0] if results["ids"] else []
        docs = results["documents"][0] if results["documents"] else []
        return list(zip(ids, docs))

    def build_memory_context(self, query=None, k=3):
        """Text gata de injectat in system prompt - doar faptele relevante pentru
        mesajul curent (daca avem un query), altfel primele k disponibile."""
        if query:
            facts = self.retrieve_relevant_facts(query, k=k)
        else:
            facts = self.get_all_facts()[:k]

        if not facts:
            return ""
        facts_text = "; ".join(f"{key}: {value}" for key, value in facts)
        return f"Relevant facts about Cristi: {facts_text}."

    # ---------- Log brut al conversatiei (SQLite) ----------
    def log_message(self, role, content, max_chars=1500):
        if content and len(content) > max_chars:
            content = content[:max_chars] + " […trunchiat]"
        conn = self._connect()
        c = conn.cursor()
        c.execute(
            "INSERT INTO conversations (timestamp, role, content) VALUES (?, ?, ?)",
            (datetime.now().isoformat(), role, content)
        )
        conn.commit()
        conn.close()

    # ---------- Tracking tokeni ----------
    def log_token_usage(self, category, prompt_tokens, completion_tokens):
        conn = self._connect()
        c = conn.cursor()
        c.execute(
            "INSERT INTO token_usage (timestamp, category, prompt_tokens, completion_tokens) VALUES (?, ?, ?, ?)",
            (datetime.now().isoformat(), category, prompt_tokens or 0, completion_tokens or 0)
        )
        conn.commit()
        conn.close()

    def get_token_summary(self, since_hours=None):
        conn = self._connect()
        c = conn.cursor()
        query = ("SELECT category, SUM(prompt_tokens), SUM(completion_tokens), COUNT(*) "
                 "FROM token_usage")
        params = ()
        if since_hours is not None:
            query += " WHERE timestamp >= datetime('now', ?)"
            params = (f"-{since_hours} hours",)
        query += " GROUP BY category ORDER BY category"
        c.execute(query, params)
        rows = c.fetchall()
        conn.close()
        return rows