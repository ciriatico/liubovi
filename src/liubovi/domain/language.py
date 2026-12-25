from enum import StrEnum


class Language(StrEnum):
    """Languages that can be studied."""

    PORTUGUESE = "pt-BR"
    RUSSIAN = "ru"
    POLISH = "pl"
    FRENCH = "fr"
    ITALIAN = "it"
    SPANISH = "es"
    ENGLISH = "en"

    @property
    def english_name(self) -> str:
        return _NAMES[self]


_NAMES = {
    Language.PORTUGUESE: "Brazilian Portuguese",
    Language.RUSSIAN: "Russian",
    Language.POLISH: "Polish",
    Language.FRENCH: "French",
    Language.ITALIAN: "Italian",
    Language.SPANISH: "Spanish",
    Language.ENGLISH: "English",
}


class BaseLanguage(StrEnum):
    """Languages of the interface, of definitions and of explanations."""

    PORTUGUESE = "pt-BR"
    ENGLISH = "en"

    @property
    def english_name(self) -> str:
        return Language(self.value).english_name


class Level(StrEnum):
    """CEFR levels."""

    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"
    C2 = "C2"
