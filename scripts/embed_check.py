import time

from sentence_transformers import SentenceTransformer

start = time.time()
model = SentenceTransformer("BAAI/bge-small-en-v1.5", device="cpu")

print(
    f"Loaded in {time.time() - start:.0f}s | dimensions: "
    f"{model.get_embedding_dimension()} | max tokens: {model.max_seq_length}"
)

text = [
    "Interest rate changes may reduce our net interest income.",
    "Higher borrowing costs could lower the bank's earnings.",
    "The cat sat on the mat.",
]

vecs = model.encode(text, normalize_embeddings=True)
print("Related pair similarity:  ", round(float(vecs[0] @ vecs[1]), 3))
print("Unrelated pair similarity:", round(float(vecs[0] @ vecs[2]), 3))

chunk = "Risk factors text about interest rates and credit losses. " * 30
start = time.time()
model.encode([chunk] * 32, batch_size=32, normalize_embeddings=True)
per_chunk = (time.time() - start) / 32
print(
    f"Speed: {per_chunk:.3f}s per chunk -> about {per_chunk * 8900 / 60:.0f} minutes for 8,900 chunks"
)
