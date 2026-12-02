"""Database connection helper."""
import psycopg
from pgvector.psycopg import register_vector

from app.config import get_database_url


def get_connection() -> psycopg.Connection:
    conn = psycopg.connect(get_database_url())
    register_vector(conn)
    return conn
