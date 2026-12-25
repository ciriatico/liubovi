import asyncio
import json
from collections.abc import AsyncIterator, Coroutine
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Cookie, Depends, Request, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse

from liubovi.application.accounts import SESSION_LIFE
from liubovi.application.news_sources import SUGGESTED_SOURCES
from liubovi.application.ports import Audio
from liubovi.bootstrap import Container, Root
from liubovi.domain.account import Account
from liubovi.domain.errors import InvalidInput, LiuboviError, NotSignedIn
from liubovi.domain.language import Language
from liubovi.interface.http import schemas

MAX_AUDIO_BYTES = 15_000_000
HEARTBEAT_SECONDS = 15
MODEL_LIST_TIMEOUT = 5
SESSION_COOKIE = "liubovi_session"

router = APIRouter(prefix="/api")


def _root(request: Request) -> Root:
    return request.app.state.root


Accounts = Annotated[Root, Depends(_root)]
Session = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


async def _signed_in(root: Accounts, session: Session = None) -> Account:
    return await root.accounts.current(session)


SignedIn = Annotated[Account, Depends(_signed_in)]


async def _container(root: Accounts, account: SignedIn) -> Container:
    return await root.spaces.container(account.id)


App = Annotated[Container, Depends(_container)]


def _remember(request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFE.total_seconds()),
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )


def _in_background(app: Container, work: Coroutine[Any, Any, None]) -> None:
    """Runs after the response."""
    task = asyncio.create_task(work)
    app.tasks.add(task)
    task.add_done_callback(app.tasks.discard)


def _answer(app: Container, conversation_id: str) -> None:
    # Side by side: in a group, agents may go on talking for a while after they answer.
    _in_background(app, app.chat.reply(conversation_id))
    _in_background(app, app.review.review_new(conversation_id))


# --- Accounts ---


@router.get("/accounts")
async def list_accounts(root: Accounts, session: Session = None):
    try:
        current = (await root.accounts.current(session)).id
    except NotSignedIn:
        current = None
    return {"accounts": await root.accounts.all(), "current": current}


@router.post("/accounts", status_code=204)
async def create_account(
    request: Request, response: Response, root: Accounts, body: schemas.NewAccountBody
):
    token = await root.accounts.create(body.name, body.base_language, body.levels, body.password)
    _remember(request, response, token)


@router.post("/accounts/{account_id}/enter", status_code=204)
async def enter_account(
    request: Request,
    response: Response,
    root: Accounts,
    account_id: str,
    body: schemas.PasswordBody,
):
    _remember(request, response, await root.accounts.enter(account_id, body.password))


@router.post("/session/leave", status_code=204)
async def leave_account(response: Response, root: Accounts, session: Session = None):
    if session:
        await root.accounts.leave(session)
    response.delete_cookie(SESSION_COOKIE)


@router.put("/account/password", status_code=204)
async def change_password(
    request: Request,
    response: Response,
    root: Accounts,
    account: SignedIn,
    body: schemas.ChangePasswordBody,
):
    token = await root.accounts.change_password(account, body.current, body.new)
    _remember(request, response, token)


@router.post("/account/delete", status_code=204)
async def delete_account(
    response: Response, root: Accounts, account: SignedIn, body: schemas.PasswordBody
):
    await root.accounts.delete(account, body.password)
    response.delete_cookie(SESSION_COOKIE)


# --- Profile and capabilities ---


@router.get("/profile")
async def get_profile(app: App):
    return await app.community.profile()


@router.put("/profile")
async def save_profile(app: App, body: schemas.ProfileBody):
    current = await app.community.profile()
    return await app.community.save_profile(body.to_domain(current.onboarded))


@router.get("/capabilities")
async def capabilities(app: App):
    async def describe(name: str) -> dict[str, Any]:
        provider = app.models.get(name)
        info: dict[str, Any] = {"name": name, "default_model": provider.default_model}
        try:
            models = await asyncio.wait_for(provider.list_models(), MODEL_LIST_TIMEOUT)
            return info | {"models": models, "problem": None}
        except (LiuboviError, TimeoutError) as error:
            return info | {"models": [], "problem": str(error) or "Timed out."}

    return {
        "providers": await asyncio.gather(*(describe(n) for n in app.models.names())),
        "speech_to_text": app.can_transcribe,
        "text_to_speech": app.can_speak,
        # None when calls are not possible.
        "call_voices": app.calls.voices,
    }


# --- Agents ---


@router.get("/agents")
async def list_agents(app: App):
    return await app.community.agents()


@router.get("/agent-templates")
async def list_templates(app: App):
    return await app.community.templates()


@router.post("/agents", status_code=201)
async def add_agent(app: App, body: schemas.AgentBody):
    return await app.community.add_agent(body.to_domain(uuid4().hex))


@router.put("/agents/{agent_id}")
async def update_agent(app: App, agent_id: str, body: schemas.AgentBody):
    return await app.community.update_agent(body.to_domain(agent_id))


@router.delete("/agents/{agent_id}", status_code=204)
async def remove_agent(app: App, agent_id: str):
    await app.community.remove_agent(agent_id)


# --- Conversations ---


@router.get("/conversations")
async def list_conversations(app: App):
    return await app.chat.all()


@router.post("/conversations", status_code=201)
async def create_group(app: App, body: schemas.GroupBody):
    return await app.community.create_group(body.title, body.agent_ids, body.banter)


@router.put("/conversations/{conversation_id}")
async def update_group(app: App, conversation_id: str, body: schemas.GroupBody):
    return await app.community.update_group(
        conversation_id, body.title, body.agent_ids, body.banter
    )


@router.post("/conversations/{conversation_id}/carry-on", status_code=202)
async def carry_on(app: App, conversation_id: str):
    _in_background(app, app.chat.carry_on(conversation_id))


@router.delete("/conversations/{conversation_id}", status_code=204)
async def remove_group(app: App, conversation_id: str):
    await app.community.remove_group(conversation_id)


@router.get("/conversations/{conversation_id}/messages")
async def history(app: App, conversation_id: str):
    return await app.chat.history(conversation_id)


@router.post("/conversations/{conversation_id}/messages", status_code=202)
async def send_text(app: App, conversation_id: str, body: schemas.TextBody):
    message = await app.chat.send_text(conversation_id, body.text)
    _answer(app, conversation_id)
    return message


@router.post("/conversations/{conversation_id}/audio", status_code=202)
async def send_audio(app: App, conversation_id: str, file: UploadFile):
    content_type = file.content_type or ""
    if not content_type.startswith("audio/"):
        raise InvalidInput("Send an audio file.")
    data = await file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise InvalidInput("The recording is too long.")
    message = await app.chat.send_audio(conversation_id, Audio(data, content_type))
    _answer(app, conversation_id)
    return message


@router.post("/conversations/{conversation_id}/call")
async def start_call(app: App, conversation_id: str, body: schemas.CallBody):
    """Only connects the two ends. The audio does not pass through here."""
    return {"answer": await app.calls.start(conversation_id, body.offer)}


@router.post("/conversations/{conversation_id}/call/lines", status_code=201)
async def write_down(app: App, conversation_id: str, body: schemas.SpokenBody):
    message = await app.chat.write_down(conversation_id, body.text, body.by_agent)
    if message.from_learner:
        _in_background(app, app.review.review_new(conversation_id))
    return message


@router.post("/conversations/{conversation_id}/retry", status_code=202)
async def retry(app: App, conversation_id: str, body: schemas.RetryBody):
    _in_background(app, app.chat.retry(conversation_id, body.agent_id))


@router.post("/conversations/{conversation_id}/read", status_code=204)
async def mark_read(app: App, conversation_id: str):
    await app.chat.mark_read(conversation_id)


@router.get("/messages/{message_id}/audio")
async def message_audio(app: App, message_id: str):
    audio = await app.chat.audio_of(message_id)
    return Response(
        audio.data,
        media_type=audio.content_type,
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/events")
async def events(app: App):
    """Server-Sent Events: new messages, typing indicators, failed replies, corrections."""

    async def stream() -> AsyncIterator[str]:
        with app.events.subscribe() as queue:
            yield "retry: 2000\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), HEARTBEAT_SECONDS)
                except TimeoutError:
                    yield ": still here\n\n"
                    continue
                data = json.dumps(jsonable_encoder(event.data), ensure_ascii=False)
                yield f"event: {event.type}\ndata: {data}\n\n"

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


# --- Review ---


@router.get("/conversations/{conversation_id}/reviews")
async def conversation_reviews(app: App, conversation_id: str):
    return await app.review.of_conversation(conversation_id)


@router.get("/reviews")
async def reviews(app: App):
    return await app.review.to_go_over()


@router.post("/reviews/{message_id}/dismiss", status_code=204)
async def dismiss_review(app: App, message_id: str):
    await app.review.dismiss(message_id)


@router.get("/opened-words")
async def opened_words(app: App):
    return await app.review.opened_words()


@router.delete("/opened-words/{language}/{headword:path}", status_code=204)
async def forget_word(app: App, language: Language, headword: str):
    await app.review.forget_word(language, headword)


# --- Dictionary ---


@router.post("/messages/{message_id}/words")
async def open_word(app: App, message_id: str, body: schemas.WordInMessageBody):
    return await app.dictionary.open_in_message(message_id, body.word, body.language)


@router.get("/dictionary/{language}/recent")
async def recent_entries(app: App, language: Language):
    return await app.dictionary.recent(language)


@router.get("/dictionary/{language}")
async def look_up(app: App, language: Language, word: str, refresh: bool = False):
    return await app.dictionary.look_up(word, language, refresh)


# --- News ---


@router.get("/news-editor")
async def get_editor(app: App):
    return {"editor": await app.news.editor(), "suggested": SUGGESTED_SOURCES}


@router.put("/news-editor")
async def save_editor(app: App, body: schemas.EditorBody):
    return await app.news.save_editor(body.to_domain())


@router.post("/news-sources/find")
async def find_source(app: App, body: schemas.AddressBody):
    return await app.news.find_source(body.address)


@router.get("/news/{language}")
async def news(app: App, language: Language):
    return await app.news.page(language)


@router.post("/news/{language}/refresh")
async def refresh_news(app: App, language: Language):
    return await app.news.refresh(language)


@router.post("/headlines/{headline_id}/open")
async def open_headline(app: App, headline_id: str):
    return await app.news.open(headline_id)


@router.post("/headlines/{headline_id}/words")
async def open_word_in_news(app: App, headline_id: str, body: schemas.WordBody):
    return await app.dictionary.open_in_news(headline_id, body.word)


# --- Exercises ---


@router.get("/exercises")
async def list_exercises(app: App):
    return await app.tutoring.all()


@router.post("/exercises", status_code=201)
async def propose_exercise(app: App, body: schemas.ExerciseBody):
    return await app.tutoring.propose(body.teacher_id, body.kind, body.topic)


@router.post("/exercises/{exercise_id}/answer")
async def submit_answer(app: App, exercise_id: str, body: schemas.AnswerBody):
    return await app.tutoring.submit(exercise_id, body.answer)
