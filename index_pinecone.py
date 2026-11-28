"""
Script CLI PRIVADO para indexar documentos de normativa AML (PDF, TXT, MD)
desde la carpeta normativa/ hacia Pinecone.

Uso:
    python index_pinecone.py
"""

from rag_vector_store import index_folder_to_pinecone


def main():
    print("[Pinecone] Indexando documentos de la carpeta normativa/...")
    res = index_folder_to_pinecone()
    print(f"[Pinecone] Índice: {res['index']} (namespace={res['namespace']}, dim={res['dimension']})")
    print(f"[Pinecone] Total fragmentos subidos: {res['total_chunks']}")
    for item in res["archivos_indexados"]:
        print(f"  - {item['archivo']}: {item['chunks']} fragmentos")


if __name__ == "__main__":
    main()
