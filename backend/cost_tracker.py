"""What a request used and roughly what it cost, written to logs/cost.jsonl."""

import re
from dataclasses import asdict, dataclass

from logging_config import add_to_request_log, cost_logger


@dataclass(frozen=True)
class Price:
    """USD per million tokens."""

    input: float
    output: float = 0.0


# Azure OpenAI list prices for "Global Standard" deployments, checked in December 2026. Other
# deployment types cost more, and discounts for cached input are not taken off, so this is an
# estimate. Source: https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/
PRICES = {
    "gpt-4o": Price(2.50, 10.00),
    "gpt-4o-2024-05-13": Price(5.00, 15.00),
    "gpt-4o-mini": Price(0.15, 0.60),
    "gpt-4.1": Price(2.00, 8.00),
    "gpt-4.1-mini": Price(0.40, 1.60),
    "gpt-4.1-nano": Price(0.10, 0.40),
    "gpt-5.1": Price(1.25, 10.00),
    "gpt-5-mini": Price(0.25, 2.00),
    "text-embedding-3-small": Price(0.02),
    "text-embedding-3-large": Price(0.13),
    "demo": Price(0.0),
}


@dataclass(frozen=True)
class ModelCall:
    model: str  # as the provider reports it, for example gpt-4o-2024-11-20
    input_tokens: int | None  # None when the provider doesn't report it
    output_tokens: int | None = 0


@dataclass(frozen=True)
class RequestCost:
    embedding_tokens: int
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int
    cost_usd: float | None  # None when it isn't known, never a guess


def price_of(model: str) -> Price | None:
    """The price of a model or of a dated version of it.

    Other endings are different models: gpt-4o-audio is not billed like gpt-4o.
    """
    return PRICES.get(model) or PRICES.get(re.sub(r"-\d{4}-\d{2}-\d{2}$", "", model))


def estimate_cost(call: ModelCall) -> float | None:
    price = price_of(call.model)
    if price is None or call.input_tokens is None or call.output_tokens is None:
        return None
    return (call.input_tokens * price.input + call.output_tokens * price.output) / 1_000_000


def record_cost(embedding: ModelCall, chat: ModelCall | None = None) -> RequestCost:
    """Adds up a request's model calls and logs them. Call it once per request."""
    calls = [embedding, chat] if chat else [embedding]
    costs = [cost for call in calls if (cost := estimate_cost(call)) is not None]
    result = RequestCost(
        embedding_tokens=embedding.input_tokens or 0,
        prompt_tokens=chat.input_tokens if chat else 0,
        completion_tokens=chat.output_tokens if chat else 0,
        total_tokens=sum((call.input_tokens or 0) + (call.output_tokens or 0) for call in calls),
        cost_usd=round(sum(costs), 9) if len(costs) == len(calls) else None,
    )
    models = {"embedding_model": embedding.model, "chat_model": chat.model if chat else None}
    cost_logger.info("Cost", extra={"fields": {**models, **asdict(result)}})
    add_to_request_log(tokens_used=result.total_tokens)
    return result
