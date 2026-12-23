import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # adds the "src" folder

import os
from collections import Counter
from urllib.parse import urlsplit, unquote

import chromadb
import numpy as np
import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from keyword_search.preprocess import preprocess

load_dotenv()

# ==========================================
# CONFIGURATION
# ==========================================
CHROMA_PATH = r"C:\\Users\\User\\Documents\\CADT\\Year4Term1\\Information Retrieval\\Project\\NBC-Search-Engine\\RAG\\data\\vector_store\\chroma_db"
COLLECTION_NAME = "nbc_regulations"
BATCH_SIZE = 200


def migrate():
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL is missing in your .env file!")

    # 1. Read everything from Chroma
    print(f"Connecting to ChromaDB at '{CHROMA_PATH}'...")
    collection = chromadb.PersistentClient(path=CHROMA_PATH).get_collection(COLLECTION_NAME)
    data = collection.get(include=["documents", "metadatas", "embeddings"])

    ids = data["ids"]
    documents = data["documents"]
    metadatas = data["metadatas"]
    embeddings = data["embeddings"]

    total = len(ids)
    if total == 0:
        print("No records found in ChromaDB collection. Exiting.")
        return

    sample_dim = len(embeddings[0])
    if sample_dim != 1024:
        raise ValueError(f"Dimension mismatch! Chroma has {sample_dim}, table expects 1024.")
    print(f"Found {total} chunks (dimension={sample_dim}). Migrating to pgvector...")

    insert_sql = """
        INSERT INTO chunks (
            chunk_id, document_id, prakas_no, page_number, source_url,
            content, embedding, length, term_freqs
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (chunk_id) DO UPDATE SET
            document_id = EXCLUDED.document_id,
            prakas_no   = EXCLUDED.prakas_no,
            page_number = EXCLUDED.page_number,
            source_url  = EXCLUDED.source_url,
            content     = EXCLUDED.content,
            embedding   = EXCLUDED.embedding,
            length      = EXCLUDED.length,
            term_freqs  = EXCLUDED.term_freqs;
    """

    # 2. Connect to Postgres (parts passed separately, so special characters
    #    in the password cannot break the host name)
    p = urlsplit(db_url)
    print(f"Connecting to Postgres at 127.0.0.1:{p.port}, database '{p.path.lstrip('/')}'...")

    with psycopg.connect(
        host="127.0.0.1",
        port=p.port,
        dbname=p.path.lstrip("/"),
        user=unquote(p.username),
        password=unquote(p.password),
    ) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            batch = []
            for idx, (chunk_id, content, meta, emb) in enumerate(
                zip(ids, documents, metadatas, embeddings), start=1
            ):
                meta = meta or {}

                document_id = meta.get("document_id")
                if not document_id:
                    raise ValueError(f"Chunk {chunk_id} has no document_id in its metadata.")

                raw_page = meta.get("page_number")
                page_number = int(raw_page) if raw_page is not None else None

                tokens = preprocess(content)

                batch.append((
                    chunk_id,
                    document_id,
                    meta.get("prakas_no") or None,
                    page_number,
                    meta.get("source_url"),
                    content,
                    np.asarray(emb, dtype=np.float32),
                    len(tokens),
                    Jsonb(dict(Counter(tokens))),
                ))

                if len(batch) >= BATCH_SIZE or idx == total:
                    cur.executemany(insert_sql, batch)
                    conn.commit()
                    print(f"Migrated {idx}/{total} chunks...")
                    batch.clear()

    print("Migration completed successfully!")


if __name__ == "__main__":
    migrate()