import { del, get, post } from "../api.js";
import { h, iconButton, toast } from "../dom.js";
import { languageName, t, when } from "../i18n.js";
import { agentById, languageOf, store } from "../store.js";
import { corrected, mistakes } from "../words.js";
import { href } from "./dictionary.js";

/** What conversations left behind: corrections, words looked up, and the exercises of a teacher. */
export function open() {
  const fixes = h("div", {}, h("p", {}, t("loading")));
  const words = h("div.stack");
  const exercises = h("section");
  const load = () => Promise.all([
    get("/reviews").then((items) => drawFixes(fixes, items, load)),
    get("/opened-words").then((items) => drawWords(words, items, load)),
    get("/exercises").then((items) => drawExercises(exercises, items)),
  ]).catch((error) => toast(error.message));
  load();
  return {
    title: t("review"),
    el: h("div.view", {}, h("section.page", {}, fixes, exercises), h("aside.side", {}, words)),
    review: load,
    reload: load,
  };
}

const act = (action, load) => () => action().then(load).catch((error) => toast(error.message));

function drawFixes(target, items, load) {
  const total = items.reduce((sum, { review }) => sum + mistakes(review).length, 0);
  const title = h("h1", {}, total === 0 ? t("reviewNone") : total === 1 ? t("reviewOne") : t("reviewMany", total));
  if (!total) return target.replaceChildren(title, h("p.group-title", {}, t(store.profile.corrections_enabled ? "reviewEmpty" : "reviewOff")));
  const groups = Map.groupBy ? Map.groupBy(items, (i) => i.message.conversation_id) : groupBy(items);
  const models = [...new Set(items.map((i) => i.review.reviewed_by))];
  target.replaceChildren(title,
    ...[...groups].flatMap(([id, found]) => {
      const conversation = store.conversations.find((c) => c.conversation.id === id)?.conversation;
      if (!conversation) return [];
      const language = languageOf(conversation);
      return [
        h("p.group-title", {}, t("fromChat"), h("a", { href: `#/chats/${id}`, lang: language }, conversation.title), conversation.is_group && [t("withPeople"), names(conversation)], "."),
        h("ul.cards", {}, found.map((item) => card(item, language, load))),
      ];
    }),
    h("p.group-title", {}, h("small", {}, t("reviewedBy", models.join(", ")))));
}

function groupBy(items) {
  const groups = new Map();
  items.forEach((i) => groups.set(i.message.conversation_id, [...(groups.get(i.message.conversation_id) ?? []), i]));
  return groups;
}

function names(conversation) {
  const people = conversation.agent_ids.map(agentById).filter(Boolean).map((a) => a.name);
  return people.length > 1 ? `${people.slice(0, -1).join(", ")}${t("and")}${people.at(-1)}` : people.join();
}

function card({ message, review }, language, load) {
  return h("li.card.fix", {},
    h("p", { lang: language }, review.pieces.map((p) => (p.correction === null ? p.text : h("s", {}, p.text)))),
    h("p.right", { lang: language }, corrected(review)),
    h("div.why", {}, mistakes(review).filter((p) => p.explanation).map((p) => h("p", {}, p.explanation))),
    h("button.bare", { onclick: act(() => post(`/reviews/${message.id}/dismiss`), load) }, t("dropCard")));
}

/** "ticket (for transport); note" -> "ticket". */
const brief = (gloss) => gloss.replace(/\s*\([^)]*\)/g, "").split(/[;:]/)[0].trim() || gloss;

function drawWords(target, items, load) {
  const language = items[0]?.language;
  const speaker = store.agents.find((a) => a.language === language && a.initiative_minutes);
  const back = store.conversations.find((c) => c.conversation.id === items[0]?.message?.conversation_id) ?? store.conversations[0];
  target.replaceChildren(...[
    h("h2", {}, t("openedWords")),
    items.length
      ? h("ul.opened", {}, items.map((w) => h("li", {},
          h("a", { href: href(w.language, w.form), lang: w.language }, w.headword),
          h("div", {}, h("span", { title: w.gloss }, brief(w.gloss))),
          iconButton("close", t("forget", w.headword), act(() => del(`/opened-words/${w.language}/${encodeURIComponent(w.headword)}`), load)))))
      : h("p", {}, t("noOpenedWords")),
    speaker && store.profile.initiative_enabled && h("p", {}, t("bringBack", speaker.name)),
    back && h("a.button.main", { href: `#/chats/${back.conversation.id}` }, t("backToChat")),
  ].filter(Boolean));
}

function drawExercises(target, items) {
  target.replaceChildren(
    h("div.row", {}, h("h2.grow", {}, t("tasks")), h("a.button", { href: "#/tasks/new" }, t("newTask"))),
    items.length
      ? h("div.exercises", {}, items.map((e) => h("a", { href: `#/tasks/${e.id}` },
          h("strong", {}, e.title),
          h("small", {}, `${languageName(e.language)}, ${t(e.kind).toLowerCase()}, ${when(e.created_at)}: ${e.correction ? t("score", e.correction.score) : t("toDo").toLowerCase()}`))))
      : h("p.group-title", {}, t("noTasks")));
}
