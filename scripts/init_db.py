from pathlib import Path

from copilot.db import get_connection

SCHEMA = Path("db/schema.sql")


def main() -> None:
    with get_connection() as conn:
        conn.execute(SCHEMA.read_text())
        rows = conn.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = 'chunks' ORDER BY ordinal_position"
        ).fetchall()
    print("Schema applied. Columns in 'chunks':")
    for name, data_type in rows:
        print(f"  {name:14} {data_type}")


if __name__ == "__main__":
    main()
