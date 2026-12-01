import time

from pgvector.psycopg import register_vector

from copilot.db import get_connection
from copilot.embeddings import embed_texts

FETCH = 256


def main():
    with get_connection() as conn:
        register_vector(conn)
        pending = conn.execute("SELECT count(*) FROM chunks WHERE embedding IS NULL").fetchone()[0]
        print(f"{pending} chunks to embed")

        done = 0
        start = time.time()
        while True:
            rows = conn.execute(
                "SELECT chunk_id, text FROM chunks WHERE embedding IS NULL "
                "ORDER BY chunk_id LIMIT %s",
                (FETCH,),
            ).fetchall()
            if not rows:
                break

            vectors = embed_texts([text for _, text in rows])
            with conn.cursor() as cur:
                cur.executemany(
                    "UPDATE chunks SET embedding = %s WHERE chunk_id = %s",
                    [(vec, cid) for (cid, _), vec in zip(rows, vectors, strict=True)],
                )
            conn.commit()

            done += len(rows)
            rate = done / (time.time() - start)
            left = (pending - done) / rate / 60
            print(f"{done}/{pending} | {rate:.1f} chunks/s | about {left:.0f} min left", flush=True)

    print("done")


if __name__ == "__main__":
    main()
