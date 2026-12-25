<p align="center">
  <img src="docs/banner.png" alt="Liubovi: practise languages by chatting with a crew of agents, with a dictionary always at hand" width="860">
</p>

<p align="center">
  <b>Russian · Polish · French · Italian · Spanish · English · Brazilian Portuguese</b><br>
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

- **Chats.** Message agents with their own personalities and interests, one to one or in groups, by text or voice, or call one and talk live. They answer, write first, and talk among themselves as much as you let them.
- **People.** You create each agent: personality, interests, goals, how they behave with you, when they write first and which model they run on. There are ready-made ones to start from.
- **Dictionary.** Like Wiktionary, but straight to the point: meaning, pronunciation, examples, and the conjugation or declension already open. Click any word in a chat or in the news to see its entry beside it, or select several to look up an expression (*coup d'envoi*), explained in your language or in the word's own.
- **News.** An editor agent reads the headlines of the sites you choose and picks some for you, based on what you like to read. The ones closest to your level take priority. Show one site at a time, only what you have not read yet, or sort by your interests or by difficulty. Open one and read it with the dictionary beside it, in the text size you like.
- **To review.** Your messages corrected, with the reason, and the words you looked up. Corrections stay out of the conversation unless you ask for them right away. A teacher agent can also give you writing, translation and gap exercises.
- **Accounts.** One per person, or one per language, each with its own people, chats and settings. Passwords are optional.

The interface is available in English and Brazilian Portuguese.

| News | Reading, with an expression looked up |
| --- | --- |
| ![The news picked by the editor, sorted by interest, with how hard each piece is to read](docs/news.png) | ![An article in French, with the expression coup d'envoi selected and its entry beside it](docs/reading.png) |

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
| `openai` | `OPENAI_API_KEY`, which also gives the agents a voice and turns on calls |

Run `docker compose up -d` after changing `.env`. Keys come from [platform.claude.com](https://platform.claude.com/settings/keys) and [platform.openai.com](https://platform.openai.com/api-keys): the APIs are paid apart from the Claude and ChatGPT subscriptions. These connections are shared by every account. The default model is chosen in Settings, and each agent can have its own.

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

### Calls

**Call**, at the top of a one-to-one chat, starts a live conversation with OpenAI's [GPT-Live](https://developers.openai.com/api/docs/guides/live), a model that listens and speaks by itself. Nothing is transcribed and read aloud along the way, so both sides can interrupt each other.

- The agent keeps its personality, goals and instructions, remembers the chat, and speaks at the pace of your level.
- What both say is written down in the chat, where you can click on words and see corrections.
- Whatever model the agent writes with, calls use `VOICE_CALL_MODEL`. Claude has no equivalent here.
- They cost about US$0.05 a minute, silence included (December 2026). The app hangs up when you leave the chat, or after two minutes without anyone speaking.
- French, Spanish, English and Portuguese have native voices. Pick one in each agent's **Voice** field.

## Architecture

Clean architecture: dependencies only point inwards, and `tests/test_architecture.py` fails if anything breaks the rule.

```
src/liubovi/
  domain/           Pure rules: who answers in a group, when to write first, corrections, entries
  application/      Use cases (accounts, chat, news, review, dictionary, tutoring, community), prompts and ports.py
  infrastructure/   Adapters: Claude, OpenAI and local models, Wiktionary, news sites, word frequencies, speech, SQLite, events
  interface/http/   FastAPI and real-time events (SSE)
  web/              Interface in ES modules, with no build step
  bootstrap.py      The only place that knows the concrete classes
```

`domain` and `application` use nothing but the standard library. What they need from outside is in [`application/ports.py`](src/liubovi/application/ports.py).

To extend it:

- **A new AI provider**: implement `LanguageModel` and register it in `connect_outside`, in `bootstrap.py`.
- **A new language**: add it to `domain/language.py`, `agent_templates.py`, `wiktionary/labels.py`, `wiktionary/kaikki.py`, `news_sources.py`, `domain/reading.py` and `web/js/i18n.js`.
- **Another database**: implement the repositories in `ports.py`.

## Design decisions

- **Language models never supply word forms.** Conjugations, declensions and pronunciation come from Wiktionary, as extracted by [kaikki.org](https://kaikki.org). The model only translates definitions into Portuguese. With definitions in the word's own language, they come from that language's Wiktionary and no model is involved. In a test, qwen3:8b got the conjugation of *iść* wrong, and a learner has no way to notice.
- **The editor only reads headlines.** It is quick even with a small model. It chooses more than are shown, and the app then keeps the ones closest to the learner's level: at most 20 new pieces of news for each language.
- **Interest is rated apart from the choice.** After choosing, the editor gives each headline on the screen a score from 0 to 10, from its title alone. Small models tell what you love from what you avoid, and are vaguer in between, so the score only sorts and is not shown.
- **News is not stored.** Each refresh replaces what was there with what the sites have at that moment. What you have read is remembered only by its address, for a week, or longer if it is still on the screen.
- **Reading difficulty is measured, not guessed by a model.** It combines how many of the words are among the most common ones with the length of the sentences. The three bands compare pieces of news with each other: they are not CEFR levels.
- **Sites that refuse automated readers are respected.** The app says who it is and never poses as a browser. When a site blocks the page but publishes text in its feed, that excerpt is shown.
- **Forms without a page lead to their base word.** Wiktionary has no page for чувствительными, so simplemma says it comes from чувствительный. It only finds the word: the forms still come from Wiktionary.
- **Corrections are checked before they are shown.** The app drops those that quote words you did not write, or only change punctuation and capitals. You can take any wrong one off the list.
- **Each message of yours costs two model calls**: the answer and the correction. The second can be turned off in Settings.
- **Words you looked up come back.** An agent that writes first gets up to three of them, starting with those that have come back the least.
- **Agents do not pile up messages.** After an opener with no answer, nobody writes first again in that chat. This also limits what paid APIs cost.
- **The server only introduces the two ends of a call.** It sends the persona and the history, with the key, and returns the answer. The audio goes straight from the browser to OpenAI.
- **Talk between agents has a limit.** Each group sets how many messages they exchange after answering you (3 by default, up to 12), and they stop as soon as you write.
- **Each account has its own database**, in `accounts/<id>/` on the volume. No query has to remember to filter by account, and deleting an account deletes its folder.

## Privacy and security

- Words you look up go to kaikki.org. News sites see the app download their feeds and the pages of the articles. Pictures are not downloaded by the app: your browser loads them from the sites, as if you had opened the page there, but without saying where they are shown. The editor's model receives the headlines and what you like to read. Chats, corrections and exercises go to the provider of the chosen model; with `local`, they go to the server in `LOCAL_BASE_URL`. A call sends your voice and the end of that chat to OpenAI, whatever the model of the agent.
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
- Word frequencies come from [wordfreq](https://github.com/rspeer/wordfreq), and dictionary forms from [simplemma](https://github.com/adbar/simplemma). Articles are extracted with [trafilatura](https://trafilatura.readthedocs.io).
- The news belongs to its publishers. The app only keeps the text of what is on the screen, until the next refresh, and shows pictures from where they are.
- Geologica and Gentium Book Plus are under the SIL Open Font License. The texts are in `src/liubovi/web/fonts`.
