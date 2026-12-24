from typing import Any

from liubovi.application.ports import LanguageModel, LanguageModels, ProfileRepository, Prompt
from liubovi.domain.agent import Agent
from liubovi.domain.profile import ModelRef


class ModelAccess:
    """Runs a prompt on the given model, the agent's own, or the profile's default one."""

    def __init__(self, models: LanguageModels, profiles: ProfileRepository) -> None:
        self._models = models
        self._profiles = profiles

    async def write(self, prompt: Prompt, agent: Agent) -> str:
        provider, model, _ = await self._resolve(agent.model)
        return await provider.write(prompt, model)

    async def write_json(
        self,
        prompt: Prompt,
        schema: dict[str, Any],
        agent: Agent | None = None,
        ref: ModelRef | None = None,
    ) -> tuple[dict[str, Any], str]:
        """Returns the answer and a label saying which model gave it."""
        provider, model, label = await self._resolve(ref or (agent and agent.model))
        return await provider.write_json(prompt, model, schema), label

    async def _resolve(self, ref: ModelRef | None) -> tuple[LanguageModel, str, str]:
        ref = ref or (await self._profiles.get()).default_model
        provider = self._models.get(ref.provider)
        model = ref.model or provider.default_model
        return provider, model, f"{ref.provider}/{model}"
