import chromadb

client = chromadb.PersistentClient(path="./chroma_db")
collection = client.get_or_create_collection("knowledge")

collection.upsert(
    ids=["1", "2"],
    documents=[
        "Возврат товара возможен в течение 14 дней.",
        "Доставка по Москве занимает два дня."
    ],
    metadatas=[{"category": "returns"}, {"category": "delivery"}]
)

result = collection.query(
    query_texts=["Когда можно вернуть покупку?"],
    n_results=1
)
print(result["documents"])
