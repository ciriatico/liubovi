<p align="center">
  <img src="docs/banner.png" alt="Liubovi: practise languages by chatting with a crew of agents, with a dictionary always at hand" width="860">
</p>

<p align="center">
  <b>Russian · Polish · French · English · Brazilian Portuguese</b><br>
  Runs on your computer, with local models, Claude or OpenAI
</p>

<p align="center">
  <a href="#getting-started">Getting started</a> ·
  <a href="#models">Models</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#design-decisions">Design decisions</a> ·
  <a href="#development">Development</a>
</p>

![A group chat in Russian: a mistake is underlined and explained below the message, and the entry of the word clicked on is open beside it](docs/chat.png)

## What it does

- **Chats.** Message agents with their own personalities and interests, one to one or in groups, by text or voice. They answer, write first, and talk among themselves as much as you let them.
- **People.** You create each agent: personality, interests, goals, how they behave with you, when they write first and which model they run on. There are ready-made ones to start from.
- **Dictionary.** Like Wiktionary, but straight to the point: meaning, pronunciation, examples, and the conjugation or declension already open. Click any word in a chat to see its entry beside it.
- **To review.** Your messages corrected, with the reason, and the words you looked up. Corrections stay out of the conversation unless you ask for them right away. A teacher agent can also give you writing, translation and gap exercises.
- **Accounts.** One per person, or one per language, each with its own people, chats and settings. Passwords are optional.

The interface is available in English and Brazilian Portuguese.

| To review | Dictionary |
| --- | --- |
| ![Corrected messages in three languages, and the words that were looked up](docs/review.png) | ![The entry for the Polish verb iść, with its conjugation](docs/dictionary.png) |

## Getting started

You need Docker and, for local models, [Ollama](https://ollama.com) on the host.

```sh
ollama pull qwen3:8b
cp .env.example .env
docker compose up -d --build
```

Open <http://localhost:8300>. The first time, a helper container downloads Whisper (about 500 MB) to transcribe recordings. Everything else works in the meantime.

The container reaches Ollama at `host.docker.internal`. This works out of the box with Docker Desktop. With Docker Engine on Linux, Ollama must also listen on Docker's network (`OLLAMA_HOST`).

## Models

| Connection | What to set in `.env` |
| --- | --- |
| `local` | `LOCAL_BASE_URL` and `LOCAL_MODEL`. Any server with an OpenAI-compatible API will do |
| `claude` | `ANTHROPIC_API_KEY` |
| `openai` | `OPENAI_API_KEY`, which also gives the agents a voice |

Run `docker compose up -d` after changing `.env`. These connections are shared by every account. The default model is chosen in Settings, and each agent can have its own.

### Which one to pick

A small model is enough for small talk. Correcting and following instructions take a larger one. These are small, informal tests with two local models:

| Test | qwen3:8b | Gemma, 12B |
| --- | --- | --- |
| 12 chat messages in four languages, 6 of them right | Found most mistakes. Marked 3 right messages as wrong and explained several rules badly | Found most mistakes. Marked 1 right message as wrong |
| A Polish exercise with 4 planted mistakes | Missed 1, marked a right form as wrong and made rules up | Found all 4, and 2 that were not there |
| "Correct all my mistakes" as an instruction | Ignored it | Followed it |

**Settings > Who corrects** takes a model just for corrections. If the two do not fit on the graphics card together, each switch costs a few seconds.

### Audio

- **You speak**: transcribed by the local Whisper (`COMPOSE_PROFILES=audio`) or by OpenAI.
- **Agents speak**: with OpenAI's voice if there is a key. Otherwise with the browser's, which depends on the languages installed on your system.

## Architecture

Clean architecture: dependencies only point inwards, and `tests/test_architecture.py` fails if anything breaks the rule.

```
src/liubovi/
  domain/           Pure rules: who answers in a group, when to write first, corrections, entries
  application/      Use cases (accounts, chat, review, dictionary, tutoring, community), prompts and ports.py
  infrastructure/   Adapters: Claude, OpenAI and local models, Wiktionary, speech, SQLite, events
  interface/http/   FastAPI and real-time events (SSE)
  web/              Interface in ES modules, with no build step
  bootstrap.py      The only place that knows the concrete classes
```

`domain` and `application` use nothing but the standard library. What they need from outside is in [`application/ports.py`](src/liubovi/application/ports.py).

To extend it:

- **A new AI provider**: implement `LanguageModel` and register it in `connect_outside`, in `bootstrap.py`.
- **A new language**: add it to `domain/language.py`, `agent_templates.py`, `wiktionary/labels.py`, `wiktionary/kaikki.py` and `web/js/i18n.js`.
- **Another database**: implement the repositories in `ports.py`.

## Design decisions

- **Language models never supply word forms.** Conjugations, declensions and pronunciation come from Wiktionary, as extracted by [kaikki.org](https://kaikki.org). The model only translates definitions into Portuguese. In a test, qwen3:8b got the conjugation of *iść* wrong, and a learner has no way to notice.
- **Corrections are checked before they are shown.** The app drops those that quote words you did not write, or only change punctuation and capitals. You can take any wrong one off the list.
- **Each message of yours costs two model calls**: the answer and the correction. The second can be turned off in Settings.
- **Words you looked up come back.** An agent that writes first gets up to three of them, starting with those that have come back the least.
- **Agents do not pile up messages.** After an opener with no answer, nobody writes first again in that chat. This also limits what paid APIs cost.
- **Talk between agents has a limit.** Each group sets how many messages they exchange after answering you (3 by default, up to 12), and they stop as soon as you write.
- **Each account has its own database**, in `accounts/<id>/` on the volume. No query has to remember to filter by account, and deleting an account deletes its folder.

## Privacy and security

- Words you look up go to kaikki.org. Chats, corrections and exercises go to the provider of the chosen model; with `local`, they go to the server in `LOCAL_BASE_URL`.
- **Liubovi is made for use at home.** The port only opens on `127.0.0.1`. Anyone who can reach it sees the list of accounts and can create another, and password attempts are not limited. Solve that, and add HTTPS, before putting it online.
- Passwords are stored as scrypt hashes and session tokens as SHA-256 hashes, but the data itself is not encrypted: whoever can read the volume can read everything.

## Development

```sh
docker compose watch                    # copies changes in src/ into the container
docker compose run --rm --build tests   # lint, formatting and tests
```

### Visual identity

Colours, fonts and corners live in [`web/css/tokens.css`](src/liubovi/web/css/tokens.css). Rules for new screens:

- `--pen` (red) is for corrections only: never a button, a notice or a system error.
- `--sky` is the dictionary, `--lilac` is the brand and your messages, and white is the agents.
- The straight corner of a bubble points at whoever speaks. Avatars are bubbles with an initial.
- Geologica for the interface; Gentium Book Plus for entries, pronunciation and tables.
- Touch targets of at least 44 px, contrast of at least 4.5:1, and `lang` on text in another language.

## Credits

- Dictionary content and the files in `tests/fixtures` come from Wiktionary, under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Geologica and Gentium Book Plus are under the SIL Open Font License. The texts are in `src/liubovi/web/fonts`.
