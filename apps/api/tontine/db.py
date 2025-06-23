import os

import psycopg
from psycopg.rows import dict_row


def connect():
    """One transaction per request: commit on success, roll back on error."""
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        yield conn
