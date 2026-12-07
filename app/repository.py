"""Persistence only: all queries are parameterized."""
class Repository:
    def __init__(self, database):
        self.database = database

    def versions(self):
        with self.database.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM versions ORDER BY id")]

    def bugs(self):
        with self.database.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM bugs ORDER BY id")]

    def create_version(self, name, description, created_at, planned_release_date):
        with self.database.connect() as conn:
            return conn.execute(
                "INSERT INTO versions(name,description,created_at,planned_release_date) VALUES(?,?,?,?)",
                (name, description, created_at, planned_release_date)
            ).lastrowid

    def update_version(self, version_id, name, description, planned_release_date):
        with self.database.connect() as conn:
            return conn.execute(
                "UPDATE versions SET name=?,description=?,planned_release_date=? WHERE id=?",
                (name, description, planned_release_date, version_id)
            ).rowcount

    def create_bug(self, version_id, title, description, severity, status, category, created_at, closed_at):
        with self.database.connect() as conn:
            return conn.execute(
                """INSERT INTO bugs(version_id,title,description,severity,status,category,created_at,closed_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (version_id,title,description,severity,status,category,created_at,closed_at)
            ).lastrowid

    def update_bug(self, bug_id, version_id, title, description, severity, status, category, now):
        with self.database.connect() as conn:
            return conn.execute(
                """UPDATE bugs SET version_id=?,title=?,description=?,severity=?,status=?,category=?,
                   closed_at=CASE WHEN ?='closed' THEN COALESCE(closed_at,?) ELSE NULL END WHERE id=?""",
                (version_id,title,description,severity,status,category,status,now,bug_id)
            ).rowcount
