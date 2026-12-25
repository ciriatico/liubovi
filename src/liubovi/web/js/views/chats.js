import { get, post } from "../api.js";
import { startCall } from "../call.js";
import { avatar, busy, h, homeLink, icon, iconButton, toast } from "../dom.js";
import { clock, languageName, t } from "../i18n.js";
import { pickPhrases } from "../phrase.js";
import { playUrl, record, speak } from "../speech.js";
import { agentById, languageOf, recall, remember, store } from "../store.js";
import { mistakes, words } from "../words.js";
import { editGroup } from "./group.js";
import { wordPanel } from "./panel.js";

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
  let opened = null; // What is in the panel: { message id, positions in the message }.
  const messages = h("div.messages", { role: "log" });
  const speaking = h("div.speaking", { hidden: true }); // What is being said in a call.
  const status = h("div.status", { hidden: true });
  const nearEnd = () => messages.scrollHeight - messages.scrollTop - messages.clientHeight < 160;
  const scroll = () => (messages.scrollTop = messages.scrollHeight);
  const composer = openComposer(id, conversation, language, add);
  const answer = () => {
    panel.close();
    composer.focus();
  };
  const panel = wordPanel({
    scroller: messages, language, onclose: () => (opened = null),
    action: h("button.main", { onclick: answer }, t("reply")),
  });

  function add(message) {
    if (shown.has(message.id)) return;
    const atEnd = nearEnd();
    const el = draw(message);
    shown.set(message.id, { message, el });
    messages.querySelector(".none")?.remove();
    messages.insertBefore(el, speaking);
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
    const clickable = (text) => words(text, language, (word, el) => lookUp(message, word, [el]));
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
    if (opened?.message === message.id) bubble.querySelectorAll(".word").forEach((el, i) => opened.positions.includes(i) && el.classList.add("open"));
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
  function lookUp(message, word, els) {
    const all = [...els[0].closest(".bubble").querySelectorAll(".word")];
    opened = { message: message.id, positions: els.map((el) => all.indexOf(el)) };
    panel.open(word, els, () => post(`/messages/${message.id}/words`, { word, language }));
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

  let call = null;
  const callButton = h("button.call", { type: "button", title: t("callHint"), onclick: () => ring() }, icon("call"), h("span", {}, t("call")));
  async function ring() {
    if (call) return;
    try {
      capabilities ??= await get("/capabilities");
    } catch (error) {
      return toast(error.message);
    }
    if (!capabilities.call_voices) return toast(t("callNeedsKey"));
    if (call) return;
    let saving = Promise.resolve();
    const atEnd = (draw) => {
      const follow = nearEnd();
      draw();
      if (follow) scroll();
    };
    const bar = callBar(agentById(conversation.agent_ids[0]), language, {
      hangUp: () => call?.hangUp(),
      mute: (muted) => call?.mute(muted),
    });
    composer.el.hidden = true;
    callButton.hidden = true;
    composer.el.after(bar.el);
    call = startCall({
      connect: async (offer) => (await post(`${path(id)}/call`, { offer })).answer,
      started: bar.started,
      level: bar.level,
      heard: (lines) => atEnd(() => {
        if (lines.length) messages.querySelector(".none")?.remove();
        speaking.hidden = !lines.length;
        speaking.replaceChildren(...lines.map((l) => h(l.mine ? "div.msg.mine" : "div.msg", {}, h("p.bubble", { lang: language }, l.text))));
      }),
      // One at a time, so that they are kept in order.
      said: ({ mine, text }) => (saving = saving
        .then(() => post(`${path(id)}/call/lines`, { text, by_agent: !mine }))
        .then(add, (error) => toast(error.message))),
      ended: (problem) => {
        call = null;
        bar.close();
        speaking.hidden = true;
        composer.el.hidden = false;
        callButton.hidden = false;
        if (problem) toast(problem);
      },
    });
  }

  pickPhrases(messages, (phrase, els) => {
    const item = [...shown.values()].find(({ el }) => el.contains(els[0]));
    if (item) lookUp(item.message, phrase, els);
  });
  messages.append(speaking, status);
  const el = h("div.view.talking", {},
    h("section.thread", {},
      h("header", {},
        homeLink(t("chats")),
        h("h1.clip", { lang: language }, conversation.is_group ? conversation.title : h("a", { href: `#/people/${conversation.agent_ids[0]}` }, conversation.title)),
        conversation.is_group && h("button.more", { title: t("carryOnHint"), onclick: (e) => busy(e.currentTarget, null, () => post(`${path(id)}/carry-on`)) }, t("carryOn")),
        conversation.is_group && iconButton("settings", t("editGroup"), () => editGroup(conversation)),
        !conversation.is_group && callButton,
        store.profile.corrections_enabled && choices),
      messages, composer.el),
    panel.el);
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
    leave: () => {
      composer.leave();
      call?.hangUp();
    },
  };
}

/** Takes the place of the composer during a call. */
function callBar(agent, language, { hangUp, mute }) {
  const face = avatar(agent.name, agent.id, language, true);
  const state = h("span.soft", { role: "status" }, t("calling"));
  const time = h("span.time", { hidden: true });
  let timer, muted = false;
  const muteButton = h("button", { type: "button", ariaPressed: "false", disabled: true, onclick: () => {
    muted = !muted;
    mute(muted);
    muteButton.ariaPressed = String(muted);
    muteButton.textContent = t(muted ? "unmute" : "mute");
    state.textContent = t(muted ? "muted" : "inCall");
  } }, t("mute"));
  return {
    el: h("div.composer.calling", {}, face, h("div.who", {}, h("strong", { lang: language }, agent.name), h("span", {}, state, time)),
      muteButton, h("button.main", { type: "button", onclick: () => {
        state.textContent = t("hangingUp");
        hangUp();
      } }, t("hangUp"))),
    started() {
      const from = Date.now();
      const tick = () => {
        const seconds = Math.floor((Date.now() - from) / 1000);
        time.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
      };
      tick();
      timer = setInterval(tick, 500);
      time.hidden = false;
      muteButton.disabled = false;
      state.textContent = t("inCall");
    },
    level: (value) => face.style.setProperty("--level", value),
    close() {
      clearInterval(timer);
      this.el.remove();
    },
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
