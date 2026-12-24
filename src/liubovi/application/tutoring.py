from uuid import uuid4

from liubovi.application import prompts, schemas
from liubovi.application.model_access import ModelAccess
from liubovi.application.ports import (
    AgentRepository,
    Clock,
    ExerciseRepository,
    ProfileRepository,
)
from liubovi.domain.agent import Agent, Role
from liubovi.domain.errors import InvalidInput
from liubovi.domain.exercise import Exercise, ExerciseKind


class TutoringService:
    def __init__(
        self,
        exercises: ExerciseRepository,
        agents: AgentRepository,
        profiles: ProfileRepository,
        models: ModelAccess,
        clock: Clock,
    ) -> None:
        self._exercises = exercises
        self._agents = agents
        self._profiles = profiles
        self._models = models
        self._clock = clock

    async def all(self) -> list[Exercise]:
        return await self._exercises.all()

    async def propose(self, teacher_id: str, kind: ExerciseKind, topic: str = "") -> Exercise:
        teacher = await self._teacher(teacher_id)
        profile = await self._profiles.get()
        level = profile.level_in(teacher.language)
        previous = [e.title for e in await self._exercises.all() if e.teacher_id == teacher.id]
        data, _ = await self._models.write_json(
            prompts.propose_exercise(teacher, profile, level, kind, topic.strip(), previous[:5]),
            schemas.EXERCISE,
            teacher,
        )
        title, instructions, content = schemas.parse_exercise(data)
        exercise = Exercise(
            id=uuid4().hex,
            teacher_id=teacher.id,
            language=teacher.language,
            level=level,
            kind=kind,
            title=title,
            instructions=instructions,
            content=content,
            created_at=self._clock.now(),
        )
        await self._exercises.save(exercise)
        return exercise

    async def submit(self, exercise_id: str, answer: str) -> Exercise:
        exercise = await self._exercises.get(exercise_id)
        teacher = await self._teacher(exercise.teacher_id)
        exercise.submit(answer)
        # Saved before the model runs, so a failed correction never loses the answer.
        await self._exercises.save(exercise)
        data, _ = await self._models.write_json(
            prompts.correct_exercise(teacher, await self._profiles.get(), exercise),
            schemas.CORRECTION,
            teacher,
        )
        exercise.correct(schemas.parse_correction(data))
        await self._exercises.save(exercise)
        return exercise

    async def _teacher(self, agent_id: str) -> Agent:
        agent = await self._agents.get(agent_id)
        if agent.role is not Role.TEACHER:
            raise InvalidInput("Only teachers give and correct exercises.")
        return agent
