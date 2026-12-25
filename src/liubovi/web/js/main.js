import { enter, hasLeft } from "./account.js";
import { get, post } from "./api.js";
import { h, homeLink, toast } from "./dom.js";
import { APP, setBaseLanguage, t } from "./i18n.js";
import { agentById, loadAgents, loadConversations, store, unreadTotal } from "./store.js";
import { makeResizable } from "./resize.js";
import * as accounts from "./views/accounts.js";
import * as chats from "./views/chats.js";
import * as dictionary from "./views/dictionary.js";
import { drawNav as fillNav } from "./views/nav.js";
import * as news from "./views/news.js";
import * as onboarding from "./views/onboarding.js";
import * as people from "./views/people.js";
import * as review from "./views/review.js";
import * as settings from "./views/settings.js";
import * as tasks from "./views/tasks.js";

const VIEWS = { chats, news, review, dictionary, people, settings, tasks };
const app = document.getElementById("app");
const phone = matchMedia("(max-width: 760px)");
let shell, main, nav, view, route = [];

function drawNav() {
  const unread = unreadTotal();
  document.title = unread ? `(${unread}) ${APP}` : APP;
  // Exercises are reached from "To review".
  fillNav(nav, route[0] === "tasks" ? ["review"] : route);
}

async function show() {
  route = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  if (!VIEWS[route[0]]) route = ["chats"];
  if (route[0] === "chats" && !route[1] && !phone.matches && store.conversations.length) {
    route[1] = store.conversations[0].conversation.id;
    history.replaceState(null, "", `#/chats/${route[1]}`);
  }
  view?.leave?.();
  const next = VIEWS[route[0]].open(...route.slice(1));
  view = next;
  makeResizable(next.el);
  // On a phone, the menu with the conversations is the first screen.
  shell.classList.toggle("home", route[0] === "chats" && !route[1]);
  main.replaceChildren(...(next.title ? [h("div.topbar", {}, homeLink(t("chats")), next.title)] : []), next.el);
  drawNav();
}

/** The same screen in another language, with what was being typed. */
async function translate() {
  const typed = new Map([...main.querySelectorAll("textarea[id], input[id]:not([type=checkbox], [type=password])")].map((field) => [field.id, field.value]));
  await show();
  for (const [id, value] of typed) {
    const field = document.getElementById(id);
    if (field) field.value = value;
  }
}

const openConversation = () => (route[0] === "chats" && !document.hidden ? route[1] : null);

async function refresh() {
  await Promise.all([loadAgents(), loadConversations()]);
  view?.update?.();
  drawNav();
}

async function readOpenConversation() {
  const id = openConversation();
  if (!store.conversations.find((c) => c.conversation.id === id)?.unread) return;
  await post(`/conversations/${encodeURIComponent(id)}/read`);
  await loadConversations();
  view?.update?.();
  drawNav();
}

function announce(message) {
  const text = message.text.length > 120 ? `${message.text.slice(0, 120)}…` : message.text;
  const href = `#/chats/${message.conversation_id}`;
  if (document.hidden && window.Notification?.permission === "granted") {
    const note = new Notification(message.author_name, { body: text, icon: "img/icon-192.png", tag: message.conversation_id });
    note.onclick = () => {
      window.focus();
      location.hash = href;
      note.close();
    };
  } else if (!document.hidden) toast(`${message.author_name}: ${text}`, href);
}

function listen() {
  const events = new EventSource("/api/events");
  let connectedBefore = false;
  events.onopen = () => {
    // Whatever happened while disconnected is only on the server.
    if (connectedBefore) {
      store.typing.clear();
      refresh().then(() => view?.reload?.()).catch(() => {});
    }
    connectedBefore = true;
  };
  const on = (type, handle) => events.addEventListener(type, (e) => handle(JSON.parse(e.data)));
  const key = (d) => `${d.conversation_id}/${d.agent_id}`;
  on("typing", (data) => {
    store.failed.delete(key(data));
    store.typing.add(key(data));
    view?.update?.();
  });
  on("reply_failed", (data) => {
    store.typing.delete(key(data));
    store.failed.set(key(data), data.reason);
    view?.update?.();
  });
  on("review", (data) => view?.review?.(data));
  on("message", async ({ message }) => {
    store.typing.delete(`${message.conversation_id}/${message.author_id}`);
    view?.message?.(message);
    if (message.author_id && message.conversation_id !== openConversation() && agentById(message.author_id)) announce(message);
    await loadConversations();
    view?.update?.();
    drawNav();
    await readOpenConversation();
  });
}

async function start() {
  const found = await get("/accounts");
  store.accounts = found.accounts;
  store.account = found.accounts.find((a) => a.id === found.current);
  if (!store.accounts.length) return app.replaceChildren(onboarding.open());
  if (!store.account) {
    const [first, ...others] = store.accounts;
    setBaseLanguage(first.base_language);
    // Someone alone on their computer never sees the list.
    if (!others.length && !first.has_password && !hasLeft()) return enter(first.id, "", location.hash);
    return app.replaceChildren(accounts.choose());
  }
  store.profile = await get("/profile");
  setBaseLanguage(store.profile.base_language);
  nav = h("nav", { ariaLabel: APP });
  main = h("main");
  shell = h("div.shell", {}, nav, main);
  app.replaceChildren(shell);
  await Promise.all([loadAgents(), loadConversations()]);
  window.addEventListener("hashchange", () => show().then(readOpenConversation));
  window.addEventListener("languagechanged", translate);
  phone.addEventListener("change", show);
  document.addEventListener("visibilitychange", readOpenConversation);
  listen();
  await show();
  await readOpenConversation();
}

start().catch((error) => app.replaceChildren(h("div.empty", {}, error.message)));
