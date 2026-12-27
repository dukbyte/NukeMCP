"""Local conversations. Only explicit transcript fields enter the database."""
import json
from pathlib import Path
import re
import sqlite3
import time
import uuid
from contextlib import closing


def clean(text, secrets=()):
    for value in secrets:
        if isinstance(value, str) and value:
            text = text.replace(value, "[removed]")
    return re.sub(r'(?i)(?:sk-|AIza|ya29\.|Bearer\s+)[\w./+=-]+|(?:api[_-]?key|(?:access|refresh)_token|password)["\s]*[:=]\s*["\x27]?[^\s",}]+',
                  "[removed]", text)


class History:
    def __init__(self, path=None):
        self.path = path or Path.home() / ".nukemcp/history.sqlite3"

    def query(self, sql, args=()):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch(mode=0o600, exist_ok=True)
        with closing(sqlite3.connect(str(self.path), timeout=0.15)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, updated REAL, body TEXT)")
            return [json.loads(x[0]) for x in db.execute(sql, args)]

    def save(self, item, secrets=()):
        item.setdefault("id", uuid.uuid4().hex)
        item.setdefault("created", time.time())
        item["updated"] = time.time()
        data = {k: clean(item.get(k, ""), secrets) for k in
                ("title", "gizmo", "version", "reference", "provider", "model")}
        data.update(id=item["id"], created=item["created"], updated=item["updated"],
                    messages=[dict(role=m["role"], content=clean(m["content"], secrets))
                              for m in item["messages"] if m["role"] in ("user", "assistant")],
                    tools=[clean(t, secrets) for t in item.get("tools", [])])
        self.query("INSERT OR REPLACE INTO chats VALUES(?,?,?)",
                   (item["id"], item["updated"], json.dumps(data)))

    def find(self, text="", provider="", gizmo=""):
        return [x for x in self.query("SELECT body FROM chats ORDER BY updated DESC")
                if text.casefold() in json.dumps(x, ensure_ascii=False).casefold()
                and (not provider or x["provider"] == provider)
                and gizmo.casefold() in x["gizmo"].casefold()]

    def delete(self, identifier):
        self.query("DELETE FROM chats WHERE id=?", (identifier,))
