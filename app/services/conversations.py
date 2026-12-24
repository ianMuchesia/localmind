"""Which run belongs to which chat? The chat API forgets everything between two messages, so we remember it here."""
import psycopg

TABLE = """
CREATE TABLE IF NOT EXISTS chat_runs (
    conversation_id text PRIMARY KEY,
    run_id          text NOT NULL REFERENCES agent_runs
);
"""


class Conversations:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        with psycopg.connect(dsn, connect_timeout=5) as conn:
            conn.execute(TABLE)

    def remember(self, conversation_id: str, run_id: str) -> None:
        """Keep only the newest run of each chat."""
        with psycopg.connect(self.dsn, connect_timeout=5) as conn:
            conn.execute("INSERT INTO chat_runs VALUES (%s, %s) "
                         "ON CONFLICT (conversation_id) DO UPDATE SET run_id = EXCLUDED.run_id",
                         (conversation_id, run_id))

    def waiting_run(self, conversation_id: str) -> str | None:
        """The run of this chat that waits for an answer, or None."""
        with psycopg.connect(self.dsn, connect_timeout=5) as conn:
            row = conn.execute("SELECT run_id FROM chat_runs JOIN agent_runs USING (run_id) "
                               "WHERE conversation_id = %s AND state = 'NEEDS_INPUT'", (conversation_id,)).fetchone()
        return row[0] if row else None