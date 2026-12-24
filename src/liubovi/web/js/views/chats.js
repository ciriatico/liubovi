import { get, post } from "../api.js";
import { avatar, busy, h, homeLink, iconButton, toast } from "../dom.js";
import { clock, languageName, t } from "../i18n.js";
import { playUrl, record, speak } from "../speech.js";
import { agentById, languageOf, recall, remember, store } from "../store.js";
import { mistakes, words } from "../words.js";
import { drawEntry, href } from "./dictionary.js";
import { editGroup } from "./group.js";

const LIVE = "correct-live";
const path = (id) => `/conversations/${encodeURIComponent(id)}`;
const wide = () => matchMedia("(min-width: 1121px)").matches;
let capabilities;

export function open(id) {
  const found = store.conversations.find((c) => c.conversation.id === id);
  return found ? openThread(found.conversation) : { el: emptyState(), title: t("chats") };
}

function emptyState() {
  if (store.agents.length) return h("div.empty", {}, h("p", {}, t("noChat")));
  return h("div.empty", {}, h("p", {}, t("noPeople")), h("a.button.main", { href: "#/people/new" }, t("newAgent")));
}

function openThread(conversation) {
  const { id } = conversation;
  const language = languageOf(conversation);
  const shown = new Map(); // Message id -> { message, el }.
  const reviews = new Map(); // Message id -> review.
  let live = recall(LIVE) === "yes";
  let opened = null; // The word in the panel: { message id, position in the message }.
  const messages = h("div.messages", { role: "log" });
  const status = h("div.status", { hidden: true });
  const panel = h("aside.side.panel", { hidden: true, ariaLabel: t("dictionary") });
  const nearEnd = () => messages.scrollHeight - messages.scrollTop - messages.clientHeight < 160;
  const scroll = () => (messages.scrollTop = messages.scrollHeight);
  const composer = openComposer(id, conversation, language, add);

  function add(message) {
    if (shown.has(message.id)) return;
    const atEnd = nearEnd();
    const el = draw(message);
    shown.set(message.id, { message, el });
    messages.querySelector(".none")?.remove();
    messages.insertBefore(el, status);
    if (message.author_id) composer.replyTo(message.author_name);
    if (atEnd || !message.author_id) scroll();
  }

  function redraw(messageId) {
    const item = shown.get(messageId);
    if (!item) return;
    const atEnd = nearEnd();
    const el = draw(item.message);
    item.el.replaceWith(el);
    item.el = el;
    if (atEnd) scroll();
  }

  function draw(message) {
    const mine = !message.author_id;
    const review = live && mine ? reviews.get(message.id) : null;
    const fixes = review && !review.dismissed ? mistakes(review) : [];
    const clickable = (text) => words(text, language, (word, el) => lookUp(message, word, el));
    const play = async () => {
      capabilities ??= await get("/capabilities");
      if (message.audio_id || capabilities.text_to_speech) await playUrl(`/api/messages/${message.id}/audio`);
      else await speak(message.text, language);
    };
    const listen = iconButton("play", t("listen"), () => play().catch((e) => toast(e.message)));
    const time = clock(message.created_at);
    const bubble = h("p.bubble", { lang: language, title: time },
      fixes.length
        ? review.pieces.map((p) => (p.correction === null ? clickable(p.text) : h("span.slip", {}, clickable(p.text))))
        : clickable(message.text));
    if (opened?.message === message.id) bubble.querySelectorAll(".word")[opened.position]?.classList.add("open");
    if (mine) return h("div.msg.mine", {}, message.audio_id && listen, h("div", {}, bubble, fixes.length > 0 && drawFixes(message, fixes)));
    return h("div.msg", {},
      avatar(message.author_name, message.author_id, language),
      h("div", {}, h("span.by", {}, h("strong", { lang: language }, message.author_name), h("span.soft", {}, time)), bubble),
      listen);
  }

  function drawFixes(message, fixes) {
    const drop = async () => {
      try {
        await post(`/reviews/${message.id}/dismiss`);
        reviews.get(message.id).dismissed = true;
        redraw(message.id);
      } catch (error) {
        toast(error.message);
      }
    };
    return h("ul.fixes", {}, fixes.map((fix, i) =>
      h("li", {},
        h("span", {}, h("s", { lang: language }, fix.text), " ", h("strong", { lang: language }, fix.correction), ". ", fix.explanation),
        i === 0 && iconButton("close", t("dropFix"), drop))));
  }

  /** Any word opens its entry, which is remembered to go over later. */
  async function lookUp(message, word, el) {
    messages.querySelector(".word.open")?.classList.remove("open");
    el.classList.add("open");
    const mine = { message: message.id, position: [...el.closest(".bubble").querySelectorAll(".word")].indexOf(el) };
    opened = mine;
    const body = h("div", {}, h("p", {}, t("searching", word)), h("p", {}, h("small", {}, t("slowHint"))));
    const answer = () => {
      close();
      composer.focus();
    };
    panel.hidden = false;
    panel.replaceChildren(iconButton("close", t("close"), close, { className: "icon bare shut" }), body,
      h("footer.row", {}, h("a.button", { href: href(language, word) }, t("seeAll")), h("button.main", { onclick: answer }, t("reply"))));
    panel.scrollTop = 0;
    // On a sheet, the word clicked on must not end up underneath.
    messages.classList.add("under");
    if (!wide()) el.scrollIntoView({ block: "start" });
    try {
      const entry = await post(`/messages/${message.id}/words`, { word, language });
      if (opened === mine) body.replaceChildren(drawEntry(entry, { compact: true }));
    } catch (error) {
      if (opened === mine) body.replaceChildren(h("p.error", {}, error.message));
    }
  }

  function close() {
    opened = null;
    panel.hidden = true;
    messages.classList.remove("under");
    messages.querySelector(".word.open")?.classList.remove("open");
  }

  function update() {
    const here = (key) => key.startsWith(`${id}/`);
    const agent = (key) => agentById(key.split("/")[1]);
    const typing = [...store.typing].filter((key) => here(key) && agent(key));
    const failed = [...store.failed].filter(([key]) => here(key));
    const atEnd = nearEnd();
    status.hidden = !typing.length && !failed.length;
    status.replaceChildren(
      ...typing.map((key) => h("div.msg", { ariaLabel: t("typing", agent(key).name) },
        avatar(agent(key).name, agent(key).id, language), h("p.bubble.dots", {}, h("span"), h("span"), h("span")))),
      ...failed.map(([key, reason]) => h("div.error", { role: "alert" },
        h("span", {}, `${t("replyFailed", agent(key)?.name ?? "")} ${reason}`),
        h("button", { onclick: (e) => busy(e.currentTarget, null, () => post(`${path(id)}/retry`, { agent_id: key.split("/")[1] })) }, t("retry")))));
    if (atEnd) scroll();
  }

  async function load() {
    try {
      const [history, found] = await Promise.all([get(`${path(id)}/messages`), get(`${path(id)}/reviews`)]);
      found.forEach((r) => reviews.set(r.message_id, r));
      if (!history.length && !shown.size && !messages.querySelector(".none")) messages.prepend(h("p.none", {}, t("noMessages")));
      history.forEach((m) => (shown.has(m.id) ? redraw(m.id) : add(m)));
      scroll();
    } catch (error) {
      toast(error.message);
    }
  }

  const choice = (value, label) => h("button", { type: "button", ariaPressed: String(live === value), onclick: () => correct(value) }, t(label));
  const choices = h("div.pair", { role: "group", ariaLabel: t("whenToCorrect") });
  const drawChoices = () => choices.replaceChildren(h("span", {}, t("correct")), choice(false, "later"), choice(true, "live"));
  function correct(value) {
    live = value;
    remember(LIVE, value ? "yes" : "no");
    drawChoices();
    reviews.forEach((_, messageId) => redraw(messageId));
  }
  drawChoices();

  messages.append(status);
  const el = h("div.view.talking", {},
    h("section.thread", {},
      h("header", {},
        homeLink(t("chats")),
        h("h1.clip", { lang: language }, conversation.is_group ? conversation.title : h("a", { href: `#/people/${conversation.agent_ids[0]}` }, conversation.title)),
        conversation.is_group && h("button.more", { title: t("carryOnHint"), onclick: (e) => busy(e.currentTarget, null, () => post(`${path(id)}/carry-on`)) }, t("carryOn")),
        conversation.is_group && iconButton("settings", t("editGroup"), () => editGroup(conversation)),
        store.profile.corrections_enabled && choices),
      messages, composer.el),
    panel);
  load();
  update();
  if (wide()) setTimeout(composer.focus);
  return {
    el, update, load,
    message: (m) => m.conversation_id === id && add(m),
    review: ({ conversation_id, review }) => {
      if (conversation_id !== id) return;
      reviews.set(review.message_id, review);
      redraw(review.message_id);
    },
    reload: load,
    leave: composer.leave,
  };
}

function openComposer(id, conversation, language, add) {
  let stopRecording = null;
  const input = h("textarea", { id: "message", rows: 1, maxLength: 4000, lang: language, ariaLabel: t("writeIn", languageName(language)), placeholder: t("writeIn", languageName(language)) });
  const send = async () => {
    const text = input.value.trim();
    if (!text) return input.focus();
    input.value = "";
    resize();
    try {
      add(await post(`${path(id)}/messages`, { text }));
    } catch (error) {
      input.value ||= text;
      toast(error.message);
    }
  };
  const resize = () => {
    input.style.height = "auto";
    input.style.height = `${input.scrollHeight + 3}px`;
  };
  input.addEventListener("input", resize);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      send();
    }
  });
  const showMic = (recording) => {
    mic.textContent = t(recording ? "stop" : "record");
    mic.classList.toggle("recording", recording);
  };
  const toggle = async () => {
    if (stopRecording) {
      const stop = stopRecording;
      stopRecording = null;
      showMic(false);
      const blob = await stop();
      return busy(mic, t("transcribing"), async () => {
        const form = new FormData();
        form.append("file", blob, "recording");
        add(await post(`${path(id)}/audio`, form));
      });
    }
    try {
      capabilities ??= await get("/capabilities");
    } catch (error) {
      return toast(error.message);
    }
    if (!capabilities.speech_to_text) return toast(t("noRecording"));
    try {
      stopRecording = await record();
      showMic(true);
    } catch {
      toast(t("micDenied"));
    }
  };
  const mic = h("button", { type: "button", onclick: toggle }, t("record"));
  return {
    el: h("div.composer", {}, input, mic, h("button.main", { type: "button", onclick: send }, t("send"))),
    focus: () => input.focus(),
    replyTo: (name) => (input.placeholder = t("replyTo", name) + (conversation.is_group ? ` (${t("mentionHint")})` : "")),
    leave: () => stopRecording?.(),
  };
}
