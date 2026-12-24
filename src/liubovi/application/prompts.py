from collections.abc import Sequence

from liubovi.application.ports import Prompt, Turn
from liubovi.domain.agent import Agent, Role
from liubovi.domain.conversation import Message
from liubovi.domain.exercise import Exercise, ExerciseKind
from liubovi.domain.language import BaseLanguage, Language, Level
from liubovi.domain.lexicon import Entry
from liubovi.domain.profile import Profile
from liubovi.domain.review import OpenedWord

# How each role treats the learner, unless the learner says otherwise.
_COLLEAGUE = """\
Keep the conversation about life, not about grammar.
When they make a mistake that matters, reuse the right form naturally in your answer. Do not point it out unless they ask.
If they write in {base} because they are stuck, understand them and answer in {language}."""

_TEACHER = """\
When their message has mistakes, correct the most important ones and explain each in one line, in {base}. Then carry on in {language}.
Suggest small activities when it fits. Longer exercises live in the app's Review screen."""


def _goals(agent: Agent) -> list[str]:
    if not agent.goals:
        return []
    return [
        f"Your goals with the learner: {agent.goals}",
        "Steer towards these goals little by little, without announcing them.",
    ]


def _instructions(agent: Agent) -> list[str]:
    """Comes last, where models give it the most weight."""
    if not agent.instructions:
        return []
    return [
        "",
        "MOST IMPORTANT. The learner wrote these instructions for you. Follow them in every "
        "message, even where they contradict the rules above on style, length, language or "
        "correction:",
        agent.instructions,
    ]


def _persona(agent: Agent, others: Sequence[Agent], profile: Profile) -> str:
    language, base = agent.language.english_name, profile.base_language.english_name
    teaches = agent.role is Role.TEACHER
    # Left out when there are instructions: small models follow whichever rule they read first.
    manner = "" if agent.instructions else _TEACHER if teaches else _COLLEAGUE
    lines = [
        f"You are {agent.name}, a character in Liubovi, a messaging app for learning languages.",
        f"Personality: {agent.personality}",
        f"Interests: {', '.join(agent.interests) or 'whatever comes up'}.",
        *_goals(agent),
        "",
        f"The learner{f', {profile.name},' if profile.name else ''} is learning {language} "
        f"at CEFR level {profile.level_in(agent.language)} and their base language is {base}.",
        f"You are their {'teacher' if teaches else 'friend, not their teacher'}.",
        manner.format(language=language, base=base),
        "",
        f"Write in {language}, with words and structures the learner can follow at that level.",
        "This is a chat: one to three short sentences, plain text, no markdown, no lists, "
        "and do not start with your own name.",
        "Have opinions, tell small things about yourself, and ask at most one question.",
        "If the learner sincerely asks whether you are a person, say that you are an AI character.",
    ]
    if others:
        names = ", ".join(a.name for a in others)
        lines += [
            "",
            f"This is a group chat with the learner and {names}. Messages by others start with "
            "their name in brackets. Yours must not: write only the message. "
            "Speak only for yourself, and feel free to react to them.",
        ]
    lines += _instructions(agent)
    return "\n".join(lines)


def _turns(agent: Agent, history: Sequence[Message], is_group: bool) -> list[Turn]:
    """The conversation as this agent sees it: its own lines are the assistant's."""
    turns: list[Turn] = []
    for m in history:
        mine = m.author_id == agent.id
        text = f"[{m.author_name or 'Learner'}] {m.text}" if is_group and not mine else m.text
        role = "assistant" if mine else "user"
        if turns and turns[-1].role == role:
            turns[-1] = Turn(role, f"{turns[-1].text}\n{text}")
        else:
            turns.append(Turn(role, text))
    if turns and turns[0].role == "assistant":
        turns.insert(0, Turn("user", "(The conversation starts here.)"))
    return turns


def chat_reply(
    agent: Agent, others: Sequence[Agent], profile: Profile, history: Sequence[Message]
) -> Prompt:
    turns = _turns(agent, history, bool(others))
    if not turns or turns[-1].role == "assistant":
        turns.append(Turn("user", "(Continue the conversation.)"))
    return Prompt(_persona(agent, others, profile), turns)


def chat_opener(
    agent: Agent,
    others: Sequence[Agent],
    profile: Profile,
    history: Sequence[Message],
    words: Sequence[OpenedWord] = (),
) -> Prompt:
    situation = (
        "The chat has been quiet for a while. Write first: bring up something new, "
        "or pick up something they told you before."
        if history
        else "You have never talked. Write the first message: introduce yourself and start a conversation."
    )
    turns = _turns(agent, history, bool(others))
    if words:
        listed = ", ".join(f"{w.headword} ({w.gloss})" for w in words)
        situation += (
            f" The learner looked up these words lately: {listed}. Choose a subject where one or "
            "two of them come up naturally, in any form, and do not mention that they were looked up."
        )
    note = f"({situation} Send only the message itself.)"
    if turns and turns[-1].role == "user":
        turns[-1] = Turn("user", f"{turns[-1].text}\n\n{note}")
    else:
        turns.append(Turn("user", note))
    return Prompt(_persona(agent, others, profile), turns)


def chat_banter(
    agent: Agent,
    others: Sequence[Agent],
    profile: Profile,
    history: Sequence[Message],
    closing: bool,
) -> Prompt:
    """The agent answers another agent. `closing` hands the conversation back to the learner."""
    previous = history[-1].author_name if history else ""
    learner = profile.name or "the learner"
    note = (
        f"(Now talk to {previous}, not to {learner}, who is reading along. React to what "
        f"{previous} has just said: agree, tease, disagree or tell something of your own. "
        "Bring something new, and do not repeat what was already said or asked."
    )
    if closing:
        note += f" Then bring {learner} into the conversation with one question."
    turns = _turns(agent, history, True)
    if turns and turns[-1].role == "user":
        turns[-1] = Turn("user", f"{turns[-1].text}\n\n{note})")
    else:
        turns.append(Turn("user", f"{note})"))
    return Prompt(_persona(agent, others, profile), turns)


def review_message(
    message: Message, before: Sequence[Message], profile: Profile, language: Language
) -> Prompt:
    name, base = language.english_name, profile.base_language.english_name
    system = f"""\
You check chat messages written by a learner of {name} (CEFR level {profile.level_in(language)}), whose base language is {base}.

- corrected_text: the message with its real mistakes fixed and nothing else changed. If it is right, copy it exactly.
- mistakes: one item for each difference between the message and corrected_text. Empty if there is none.
  - excerpt: the wrong words, copied exactly from the message. For a missing word, copy the words next to it.
  - correction: what replaces the excerpt, in {name}.
  - explanation: the rule behind it, in one short sentence, in {base}.

Only what a native speaker would call wrong is a mistake: endings, agreement, case, verb forms, word choice, word order, spelling. \
Informal style, slang, abbreviations, missing capitals, missing final punctuation, missing accents on stressed vowels and other ways of saying the same thing are not mistakes. \
Leave alone names and any words written in another language."""
    lines = []
    if before:
        lines += ["What came before, only for context:"]
        lines += [f"{m.author_name or 'Learner'}: {m.text}" for m in before]
        lines += [""]
    lines += [f"<message>{message.text}</message>"]
    return Prompt(system, [Turn("user", "\n".join(lines))])


def translate_entry(entry: Entry, texts: Sequence[str]) -> Prompt:
    base = entry.base_language.english_name
    system = (
        f"You translate a {entry.language.english_name}-English dictionary into {base}. "
        f"For each numbered English text, give its {base} translation under the same number.\n"
        "Definitions stay as short as the original and in dictionary style: the natural "
        f"{base} equivalents of the headword in that sense. Examples stay natural sentences. "
        f"Write only in {base}."
    )
    classes = ", ".join(p.name for p in entry.parts_of_speech)
    lines = [f"Headword: {entry.headword} ({classes})", ""]
    lines += [f"{number}. {text}" for number, text in enumerate(texts, 1)]
    return Prompt(system, [Turn("user", "\n".join(lines))])


_KINDS = {
    ExerciseKind.WRITING: (
        "a short free-writing task: the learner writes a few sentences in {language}",
        "the topic and two or three points to write about, in {base}",
    ),
    ExerciseKind.TRANSLATION: (
        "a translation task: the learner translates from {base} into {language}",
        "five numbered sentences in {base}, one per line. No {language} at all",
    ),
    ExerciseKind.FILL_GAPS: (
        "a fill-in-the-gaps task: the learner completes sentences in {language}",
        "six numbered sentences in {language}, one per line, each with one word replaced by ____ "
        "followed by its dictionary form in parentheses",
    ),
}


def _teacher(agent: Agent, base: BaseLanguage) -> str:
    lines = [
        f"You are {agent.name}, a teacher of {agent.language.english_name}. "
        f"Personality: {agent.personality}",
        f"Titles, instructions and feedback are in {base.english_name}. Plain text, no markdown.",
    ]
    if agent.goals:
        lines.append(f"Your goals with the learner: {agent.goals}")
    if agent.instructions:
        lines.append(f"The learner asked you to behave like this: {agent.instructions}")
    return "\n".join(lines)


def propose_exercise(
    agent: Agent, profile: Profile, level: Level, kind: ExerciseKind, topic: str, avoid: list[str]
) -> Prompt:
    base = profile.base_language
    names = {"base": base.english_name, "language": agent.language.english_name}
    task, content = (text.format(**names) for text in _KINDS[kind])
    parts = [
        f"Create {task}. CEFR level: {level}.",
        "",
        f"- title: the topic, in {base.english_name}, up to six words.",
        f"- instructions: one sentence in {base.english_name} telling the learner what to do.",
        f"- content: {content}.",
        "",
        "Never include the answers.",
    ]
    if topic:
        parts.append(f"Topic asked for by the learner: {topic}")
    if avoid:
        parts.append(f"Choose something different from the latest tasks: {'; '.join(avoid)}")
    return Prompt(_teacher(agent, base), [Turn("user", "\n".join(parts))])


def correct_exercise(agent: Agent, profile: Profile, exercise: Exercise) -> Prompt:
    language, base = agent.language.english_name, profile.base_language.english_name
    request = f"""\
Correct the learner's answer, which is meant to be in {language}. CEFR level: {exercise.level}.

<instructions>{exercise.instructions}</instructions>
<task>{exercise.content}</task>
<answer>{exercise.answer}</answer>

Read the answer word by word and check spelling, endings, agreement, case and verb forms.

- mistakes: one item per mistake. excerpt: the wrong {language} words, copied from the answer. correction: the right {language} words. explanation: the rule, in one line, in {base}. Accept valid alternatives. Empty if there are no mistakes.
- corrected_text: the learner's full answer in {language} with those mistakes fixed, changing nothing else.
- score: 0 to 100, for how well the answer does the task at that level.
- feedback: two or three sentences in {base} on what went well and what to practise next."""
    return Prompt(_teacher(agent, profile.base_language), [Turn("user", request)])
