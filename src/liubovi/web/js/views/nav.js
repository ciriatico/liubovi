import { avatar, h, toast } from "../dom.js";
import { APP, baseLanguage, BASE_LANGUAGES, languageName, t } from "../i18n.js";
import { agentById, languageOf, saveProfile, store } from "../store.js";
import { accountAvatar, accountName, openSwitcher } from "./accounts.js";
import { editGroup } from "./group.js";

const PLACES = ["chats", "news", "review", "dictionary", "people", "settings"];

/** The menu and, below it, the conversations. */
export function drawNav(nav, [place, id]) {
  const scrolled = nav.querySelector(".talks")?.scrollTop ?? 0;
  const link = (name) => h("a.place", { href: `#/${name}`, "aria-current": place === name && "page" }, t(name));
  const talks = h("div.talks", {},
    store.conversations.map((summary) => talk(summary, place === "chats" && summary.conversation.id === id)),
    !store.agents.length && h("a.button", { href: "#/people/new" }, t("newAgent")),
    store.agents.length > 1 && h("button.new", { onclick: () => editGroup(null) }, t("newGroup")));
  nav.replaceChildren(h("a.logo", { href: "#/chats" }, h("img", { src: "img/logo.svg", alt: APP })), ...PLACES.slice(0, -1).map(link), talks, link("settings"),
    h("div.foot", {},
      h("button.me", { title: t("switchAccount"), onclick: openSwitcher }, accountAvatar(store.account), h("span.clip", {}, accountName(store.account))),
      h("div.pair", { role: "group", ariaLabel: t("baseLanguage") }, BASE_LANGUAGES.map((code) =>
        h("button", { ariaPressed: String(code === baseLanguage()), ariaLabel: languageName(code), title: languageName(code), onclick: () => speakTo(code) }, code.slice(0, 2).toUpperCase())))));
  talks.scrollTop = scrolled;
}

/** Changes the language of the app. */
async function speakTo(code) {
  if (code === baseLanguage()) return;
  try {
    await saveProfile({ base_language: code });
  } catch (error) {
    toast(error.message);
  }
}

function talk({ conversation: c, last_message: last, unread }, current) {
  const language = languageOf(c);
  const who = last && (!last.author_id ? `${t("you")}: ` : c.is_group ? `${last.author_name}: ` : "");
  return h("a.talk", { href: `#/chats/${c.id}`, "aria-current": current && "page" },
    avatar(c.title, c.is_group ? c.id : c.agent_ids[0], language),
    h("span", {},
      h("strong.clip", { lang: language }, c.title),
      h("small.clip", {}, last ? [who, h("span", { lang: language }, last.text)] : c.is_group && c.agent_ids.map((a) => agentById(a)?.name).join(", "))),
    unread > 0 && h("span.dot", { role: "img", ariaLabel: t("unread") }));
}
