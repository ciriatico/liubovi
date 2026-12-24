from collections.abc import Mapping

from liubovi.application.ports import LanguageModel
from liubovi.domain.errors import ProviderUnavailable


class ConfiguredModels:
    """The providers that have what they need (a key, a URL) to run."""

    def __init__(self, providers: Mapping[str, LanguageModel]) -> None:
        self._providers = dict(providers)

    def get(self, provider: str) -> LanguageModel:
        try:
            return self._providers[provider]
        except KeyError:
            raise ProviderUnavailable(f"Provider “{provider}” is not configured.") from None

    def names(self) -> list[str]:
        return list(self._providers)
