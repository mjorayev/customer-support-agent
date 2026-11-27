"""Offline memory test double; never imported by the deployed agent."""
import sqlite3
import re

PATTERN = re.compile(r'\b(?:my preferred AWS region is)\s+([a-z]{2}(?:-[a-z]+)+-\d)\b', re.I)
REGION = re.compile(r'[a-z]{2}(?:-[a-z]+)+-\d')

def extract(prompt):
    match = PATTERN.search(prompt)
    return match.group(1).lower() if match else None

class LocalMemory:
    def __init__(self, path, actor):
        self.path, self.actor = str(path), actor
        with sqlite3.connect(self.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS preferences(actor TEXT PRIMARY KEY, region TEXT, session TEXT)')
    def save(self, region, session):
        with sqlite3.connect(self.path) as db:
            db.execute('INSERT OR REPLACE INTO preferences VALUES (?,?,?)', (self.actor, region, session))
    def load(self):
        with sqlite3.connect(self.path) as db:
            row = db.execute('SELECT region FROM preferences WHERE actor=?', (self.actor,)).fetchone()
        return row[0] if row else None
