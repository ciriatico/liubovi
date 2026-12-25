import { get } from "../api.js";
import { avatar, h, iconButton } from "../dom.js";
import { baseLanguage, LANGUAGES, languageName, t } from "../i18n.js";
import { speak } from "../speech.js";
import { agentById, directWith, languageOf, learned, recall, remember, store } from "../store.js";
import { languagePicker } from "./fields.js";
import { searching } from "./panel.js";

const REMEMBERED = "dictionary-language";
export const href = (language, word) => `#/dictionary/${language}/${encodeURIComponent(word)}`;

/** What to say when a word could not be shown. */
export const failure = (error, word, language) =>
  error.status === 404 ? t("wordNotFound", word, languageName(language)) : error.message;

export function open(code, word) {
  const saved = recall(REMEMBERED);
  const language = [code, saved, learned()[0]].find((c) => LANGUAGES.includes(c)) ?? "en";
  remember(REMEMBERED, language);
  const input = h("input", { id: "word", type: "search", value: word ?? "", maxLength: 80, placeholder: t("searchWord"), ariaLabel: t("searchWord"), lang: language, autocapitalize: "none" });
  const picker = languagePicker(language, LANGUAGES, { id: "dictionary-language", ariaLabel: t("language") });
  picker.addEventListener("change", () => (location.hash = href(picker.value, input.value.trim())));
  const body = h("div");
  const seen = h("div.stack", { hidden: true });
  const recent = h("div");
  const search = (event) => {
    event.preventDefault();
    const target = href(language, input.value.trim());
    if (input.value.trim() && location.hash !== target) location.hash = target;
  };
  const drawRecent = async () => {
    const entries = await get(`/dictionary/${language}/recent`).catch(() => []);
    recent.replaceChildren(...(entries.length ? [h("h2", {}, t("recent")), chips(language, entries.map((e) => [e.query, e.headword]))] : []));
  };
  const lookUp = async (refresh = false) => {
    body.replaceChildren(...searching(word));
    try {
      const entry = await get(`/dictionary/${language}?${new URLSearchParams({ word, refresh })}`);
      body.replaceChildren(drawEntry(entry, { again: () => lookUp(true) }));
      const opened = await get("/opened-words").catch(() => []);
      const where = opened.find((w) => w.language === language && w.headword === entry.headword);
      seen.replaceChildren(...[...whereSeen(where), ...useIt(where, language)]);
      seen.hidden = !seen.childNodes.length;
    } catch (error) {
      body.replaceChildren(h("div.error.row", {}, h("p.grow", {}, failure(error, word, language)), h("button", { onclick: () => lookUp() }, t("retry"))));
    }
    drawRecent();
  };
  if (word) lookUp();
  else {
    body.append(h("h1", {}, t("dictionary")), h("p", {}, t("dictionaryIntro")));
    drawRecent();
    setTimeout(() => input.focus());
  }
  return {
    title: t("dictionary"),
    el: h("div.view", {},
      h("section.page", {}, h("form.search", { onsubmit: search }, input, picker, h("button.main", {}, t("search"))), body),
      h("aside.side", {}, seen, recent)),
  };
}

/** The message or the piece of news where the word was clicked on. */
function whereSeen(opened) {
  if (opened?.headline) {
    const { id, language, title, source } = opened.headline;
    return [h("h2", {}, t("whereSeen")), h("a.seen", { href: `#/news/${language}/${id}` }, h("strong", { lang: language }, title), h("small", {}, source))];
  }
  if (!opened?.message) return [];
  const { message, form, language } = opened;
  const at = message.text.toLocaleLowerCase(language).indexOf(form.toLocaleLowerCase(language));
  const text = at < 0 ? message.text : [message.text.slice(0, at), h("strong", {}, message.text.slice(at, at + form.length)), message.text.slice(at + form.length)];
  const bubble = h("p.bubble", { lang: language }, text);
  return [
    h("h2", {}, t("whereSeen")),
    message.author_id
      ? h("div.msg", {}, avatar(message.author_name, message.author_id, language), h("div", {}, h("span.by", {}, h("strong", { lang: language }, message.author_name)), bubble))
      : h("div.msg.mine", {}, h("div", {}, bubble)),
  ];
}

/** An invitation to use the word: where it came from or, failing that, with anyone who speaks the language. */
function useIt(opened, language) {
  const agent = store.agents.find((a) => a.language === language);
  const conversation = store.conversations.find((c) => c.conversation.id === opened?.message?.conversation_id)?.conversation ?? (agent && directWith(agent));
  if (!conversation) return [];
  const author = opened?.message?.author_id && agentById(opened.message.author_id);
  const { name } = author || agentById(conversation.agent_ids[0]);
  return [
    h("h2", {}, t("useIt")),
    h("p", {}, t("useItHint", name)),
    h("a.button.main", { href: `#/chats/${conversation.id}`, lang: languageOf(conversation) }, t("writeTo", name)),
  ];
}

const chips = (language, words) => h("div.chips", { lang: language }, words.map(([query, label]) => h("a", { href: href(language, query) }, label)));

/** `compact` is the panel beside a conversation: the essential, with the rest a click away. */
export function drawEntry(entry, { compact = false, again } = {}) {
  const { language } = entry;
  // The stress mark on Russian headwords is for reading, not for speaking.
  const plain = entry.headword.normalize("NFD").replace(/\u0301/g, language === "ru" ? "" : "\u0301").normalize("NFC");
  // Every edition of Wiktionary explains words in its own language.
  const native = entry.source_url.startsWith(`https://${language.slice(0, 2)}.wiktionary.org/`);
  const translatable = !native && baseLanguage() !== "en";
  const parts = compact ? entry.parts_of_speech.slice(0, 2) : entry.parts_of_speech;
  return h(compact ? "article.entry.compact" : "article.entry", {},
    h("header", {},
      h("h1", { lang: language }, entry.headword),
      h("div.row", {}, entry.pronunciation && h("p.ipa", {}, entry.pronunciation), iconButton("play", t("listen"), () => speak(plain, language)))),
    parts.map((part) => {
      const senses = compact ? part.senses.slice(0, 3) : part.senses;
      const tables = compact ? sideBySide(part.inflections).slice(0, 2) : sideBySide(part.inflections);
      return h("section.part", {},
        h("p.kind", {}, [part.name, part.grammar].filter(Boolean).join(" ")),
        h(senses.length > 1 ? "ol.senses.many" : "ol.senses", {}, senses.map((sense) =>
          h("li", {}, sense.definition, (compact ? sense.examples.slice(0, 1) : sense.examples).map((e) =>
            h("p", {}, h("em", { lang: language }, e.text), " ", e.translation))))),
        tables.length > 0 && h("div.tables", {}, tables.map((table) => drawTable(table, language))));
    }),
    !compact && [
      entry.synonyms.length > 0 && h("section", {}, h("h3", {}, t("synonyms")), chips(language, entry.synonyms.map((w) => [w, w]))),
      entry.see_also.length > 0 && h("section", {}, h("h3", {}, t("seeAlso")), chips(language, entry.see_also.map((w) => [w, w]))),
      h("footer", {},
        h("p", {}, h("a", { href: entry.source_url, target: "_blank", rel: "noreferrer" }, t("wiktionary")), " (CC BY-SA). ",
          entry.translated_by ? t("translatedBy", entry.translated_by) : translatable && t("notTranslated"),
          !native && store.profile.definitions === "word" && ` ${t("noNative", languageName(language))}`),
        translatable && h("button", { onclick: again }, t("translateAgain"))),
    ]);
}

// "Singular" and "plural" as the tables have them, in every language a word can be explained in.
const PLURALS = { singular: "plural", "ед. число": "мн. число", "l. poj.": "l. mn.", singulier: "pluriel", singolare: "plurale" };

/** Singular and plural with the same rows become two columns of one table. */
function sideBySide(tables) {
  const labels = (table) => table.rows.map(([label]) => label).join();
  const joined = [];
  for (const table of tables) {
    const last = joined.at(-1);
    if (last && PLURALS[last.titles[0]] === table.title && last.labels === labels(table)) {
      last.titles.push(table.title);
      last.rows.forEach((row, i) => row.push(table.rows[i][1]));
    } else joined.push({ titles: [table.title], labels: labels(table), rows: table.rows.map((row) => [...row]) });
  }
  return joined;
}

function drawTable({ titles, rows }, language) {
  const two = titles.length > 1;
  return h(two ? "table.numbers" : "table", {},
    two ? h("thead", {}, h("tr", {}, h("td"), titles.map((title) => h("th", { scope: "col" }, title)))) : h("caption", {}, titles[0]),
    h("tbody", {}, rows.map(([label, ...forms]) =>
      h("tr", {}, h(two ? "th.label" : "th", { scope: "row" }, label), forms.map((form) => h("td", { lang: language }, form))))));
}
