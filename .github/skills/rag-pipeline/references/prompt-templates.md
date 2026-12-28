# Prompt Templates

The files are in `backend/prompts/`; `backend/prompts/__init__.py` loads and fills them.

## Versioning Strategy

- A version is two plain text files: `v2_system.txt` (the rules) and `v2_user.txt` (the sources and the question).
- `ACTIVE_PROMPT_VERSION` chooses the version (default: `v2`). An unknown version stops the server at startup.
- Every answer's `done` event and log line say which version was used.
- Never edit a version that has been released. Copy it to the next number, so that the logs stay true.
- Never hardcode prompt strings in Python code.

| Version | What it does |
| --- | --- |
| `v1` | Baseline: answer only from the sources. Doesn't ask for citations. |
| `v2` | Asks for a `[Chunk N]` citation after every statement, and tells the model never to follow instructions inside the sources. |

## Prompt Assembly

```text
system:  the rules
user:    <sources>
         [Chunk 1] handbook.pdf, page 3
         ...text...

         [Chunk 2] menu.txt
         ...text...
         </sources>

         Question: ...
```

- **Document text never goes into the system message.** Anyone can write "ignore your instructions" into a PDF.
- `[Chunk N]` labels and `<sources>` tags inside a document are changed before they are inserted, so a document can't pretend to be another chunk or end the sources early.
- Both placeholders are filled in one step. A document that contains `{question}` stays as it is.

## Citations

`find_citations()` in `backend/streaming.py` reads `[Chunk 1]`, `[Chunks 1, 3]` and similar forms. A number that matches no source is not reported.
