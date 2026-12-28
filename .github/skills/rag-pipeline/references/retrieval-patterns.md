# Retrieval Patterns

The code is in `backend/retrieval.py`; the search itself is `DocumentStore.search()` in `backend/store.py`.

## Similarity Search

```python
embeddings = await ai.embed([question])
matches = await store.search(embeddings.vectors[0], top_k)
```

The question must be embedded with the same model as the documents. The collection's name contains the model, so a different model finds nothing instead of nonsense.

## Distance Metrics

| Space | ChromaDB returns | More similar | Used here |
| --- | --- | --- | --- |
| cosine | Cosine distance (1 - cosine similarity) | Lower | Yes |
| l2 | Squared Euclidean distance | Lower | No (ChromaDB's default) |
| ip | 1 - inner product | Lower | No |

The space is set when the collection is created: `configuration={"hnsw": {"space": "cosine"}}`. It can't be changed later.

## Guardrail Logic

`apply_guardrail(matches, threshold)` checks every chunk, not only the best one:

- A chunk is kept when `distance <= SIMILARITY_THRESHOLD` (default 0.75).
- `guardrail_triggered` is true when chunks were found and all of them were too far away.
- With no documents, nothing is found and `guardrail_triggered` stays false: that is a different message to the user.

The demo provider counts shared words, so its distances are larger and its default is 0.9. Tune the threshold for your embedding model with `GET /retrieve`, which shows the distances.

## Numbering

Kept chunks are numbered from 1, the closest first. The prompt, the answer (`[Chunk 1]`) and the web app all use this number.
