import math

from demo_client import DemoClient, embed_text, write_answer

PROMPT = """<sources>
[Chunk 1] handbook.pdf, page 2
Staff get 25 days of holiday a year. The office is in Oslo.

[Chunk 2] menu.txt
Lunch is served at noon.
</sources>

Question: How many holidays do staff get?"""


def similarity(a: str, b: str) -> float:
    return sum(x * y for x, y in zip(embed_text(a), embed_text(b), strict=True))


def test_shared_words_make_texts_similar() -> None:
    question = "How many days of holiday do staff get?"
    assert similarity(question, "Staff get 25 holidays.") > 0.5
    assert similarity(question, "Lunch is served at noon.") < 0.1


def test_every_vector_has_length_one() -> None:
    for text in ("one two two", "", "the of and"):
        assert math.isclose(math.hypot(*embed_text(text)), 1)


def test_the_answer_quotes_the_best_sentence_and_its_chunk() -> None:
    assert write_answer(PROMPT) == "Staff get 25 days of holiday a year. [Chunk 1]"


def test_without_shared_words_it_says_so() -> None:
    answer = write_answer(PROMPT.replace("How many holidays do staff get?", "Who won in 1998?"))
    assert "[Chunk" not in answer


async def test_the_answer_is_streamed_in_pieces_with_usage() -> None:
    stream = await DemoClient(delay=0).stream_chat([{"role": "user", "content": PROMPT}])
    pieces = [piece async for piece in stream]
    await stream.close()
    assert len(pieces) > 5
    assert "".join(pieces) == write_answer(PROMPT)
    assert stream.usage is not None
    assert stream.usage.completion_tokens == len(pieces)
