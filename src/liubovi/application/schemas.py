"""JSON Schemas of the structured answers we ask models for, and their parsing.

Vendors enforce schemas to different degrees (local models least of all), so
parsing checks the data again before it becomes a domain object.
"""

from collections.abc import Callable
from typing import Any

from liubovi.domain.errors import LiuboviError, ProviderFailed
from liubovi.domain.exercise import Correction, Mistake

Json = dict[str, Any]
_TEXT: Json = {"type": "string"}


def _object(**properties: Json) -> Json:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _list(items: Json) -> Json:
    return {"type": "array", "items": items}


def translations(count: int) -> Json:
    """One required key per text, so that a model cannot skip or merge any."""
    return _object(**{str(number): _TEXT for number in range(1, count + 1)})


def picks(at_least_one: bool) -> Json:
    """Small models sometimes answer with an empty list, just to be done."""
    items = _list(_object(number={"type": "integer"}, reason=_TEXT))
    return _object(picks=items | ({"minItems": 1} if at_least_one else {}))


RATINGS = _object(ratings=_list(_object(number={"type": "integer"}, interest={"type": "integer"})))

EXERCISE = _object(title=_TEXT, instructions=_TEXT, content=_TEXT)

_MISTAKES = _list(_object(excerpt=_TEXT, correction=_TEXT, explanation=_TEXT))

# The mistakes come first: models write in order, and the rest follows from them.
CORRECTION = _object(
    mistakes=_MISTAKES,
    corrected_text=_TEXT,
    score={"type": "integer"},
    feedback=_TEXT,
)

REVIEW = _object(corrected_text=_TEXT, mistakes=_MISTAKES)


def _parse[T](build: Callable[[], T]) -> T:
    try:
        return build()
    except (KeyError, TypeError, ValueError, AttributeError, LiuboviError) as error:
        raise ProviderFailed("The model answered in an unexpected format.") from error


def _text(data: Json, key: str) -> str:
    value = data[key]
    if not isinstance(value, str):
        raise TypeError(key)
    return value.strip()


def _required(data: Json, key: str) -> str:
    value = _text(data, key)
    if not value:
        raise ValueError(key)
    return value


def parse_translations(data: Json, count: int) -> list[str]:
    return _parse(lambda: [_required(data, str(number)) for number in range(1, count + 1)])


def parse_exercise(data: Json) -> tuple[str, str, str]:
    return _parse(
        lambda: (
            _required(data, "title"),
            _required(data, "instructions"),
            _required(data, "content"),
        )
    )


def parse_correction(data: Json) -> Correction:
    return _parse(
        lambda: Correction(
            score=int(data["score"]),
            corrected_text=_text(data, "corrected_text"),
            feedback=_text(data, "feedback"),
            mistakes=_mistakes(data),
        )
    )


def parse_picks(data: Json) -> list[tuple[int, str]]:
    return _parse(lambda: [(int(p["number"]), _text(p, "reason")) for p in data["picks"]])


def parse_ratings(data: Json) -> list[tuple[int, int]]:
    return _parse(lambda: [(int(r["number"]), int(r["interest"])) for r in data["ratings"]])


def parse_review(data: Json) -> tuple[str, list[Mistake]]:
    return _parse(lambda: (_text(data, "corrected_text"), _mistakes(data)))


def _mistakes(data: Json) -> list[Mistake]:
    return [
        Mistake(_text(m, "excerpt"), _text(m, "correction"), _text(m, "explanation"))
        for m in data["mistakes"]
    ]
