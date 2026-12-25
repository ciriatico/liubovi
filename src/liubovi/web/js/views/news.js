import { get, post } from "../api.js";
import { avatar, h, toast } from "../dom.js";
import { dayAndTime, LANGUAGES, languageName, t } from "../i18n.js";
import { learned, recall, remember, store } from "../store.js";
import { pickPhrases } from "../phrase.js";
import { words } from "../words.js";
import { options } from "./fields.js";
import * as editor from "./editor.js";
import { wordPanel } from "./panel.js";

const REMEMBERED = "news-language";
const ORDER = "news-order";
const STATE = "news-state";
const LEVELS = ["easy", "medium", "hard"];
const page = (language) => `#/news/${language}`;
// Refreshes go on when the learner leaves the screen: language -> promise of its news.
const refreshing = new Map();
// The site chosen in each language stays after reading an article: language -> its name.
const chosenSource = new Map();

export function open(code, id) {
  if (code === "editor") return editor.open();
  const language = [code, recall(REMEMBERED), learned()[0]].find((c) => LANGUAGES.includes(c));
  remember(REMEMBERED, language);
  return id ? openArticle(language, id) : openList(language);
}

// --- The headlines ---

function openList(language) {
  const list = h("div.stack");
  const about = h("aside.side");
  const button = h("button.main", { onclick: refresh }, t("refreshNews"));
  const codes = learned().includes(language) ? learned() : [language, ...learned()];
  let editorName = "";
  let left = false;
  let shown = null;
  const redraw = () => shown && draw(shown);
  const source = h("select", { id: "news-source", onchange: () => {
    chosenSource.set(language, source.value);
    redraw();
  } });
  const state = h("select", { id: "news-state", onchange: () => {
    remember(STATE, state.value);
    redraw();
  } });
  const order = h("select", { id: "news-order", onchange: () => {
    remember(ORDER, order.value);
    redraw();
  } });

  /** What the filters let through, in the order asked for. The ones nobody could tell about go last. */
  function sift(items) {
    const some = items.filter((item) =>
      (!source.value || item.source === source.value) && (!state.value || (state.value === "read") === Boolean(item.read_at)));
    if (!order.value) return some;
    const levels = order.value === "easy" ? LEVELS : LEVELS.toReversed();
    const place = order.value === "interest"
      ? (item) => -(item.interest ?? -1)
      : (item) => (item.difficulty ? levels.indexOf(item.difficulty) : LEVELS.length);
    return some.toSorted((a, b) => place(a) - place(b));
  }

  function draw(news) {
    shown = news;
    const { silent_sources: silent, editor_problem: problem } = news;
    const [picks, others] = [sift(news.picks), sift(news.others)];
    const nothing = !news.picks.length && !news.others.length ? "noNews"
      : !picks.length && !others.length ? "nothingHere"
      : !news.picks.length && "noPicks";
    list.replaceChildren(...[
      problem && h("p.error", {}, `${t("editorFailed", editorName)} ${problem}`),
      silent.length > 0 && h("p.error", {}, t("silentSources", silent.join(", "))),
      nothing && h("p", {}, t(nothing, editorName)),
      picks.length > 0 && h("h2", {}, t("pickedFor", editorName)),
      picks.length > 0 && h("ul.cards", {}, picks.map(card)),
      others.length > 0 && h("h2", {}, t("otherHeadlines")),
      others.length > 0 && h("ul.headlines", {}, others.map((item) => h("li", { className: item.read_at ? "read" : "" }, picture(item), link(item), meta(item)))),
    ].filter(Boolean));
  }

  async function refresh() {
    if (!refreshing.has(language)) {
      refreshing.set(language, post(`/news/${language}/refresh`).finally(() => refreshing.delete(language)));
    }
    button.disabled = true;
    button.textContent = t("editorReading", editorName);
    try {
      const news = await refreshing.get(language);
      if (!left) draw(news);
    } catch (error) {
      toast(error.message);
    }
    button.disabled = false;
    button.textContent = t("refreshNews");
  }

  async function load() {
    try {
      const [news, { editor: who }] = await Promise.all([get(`/news/${language}`), get("/news-editor")]);
      editorName = who.name;
      drawAbout(about, who, language);
      // One that was removed from the editor's sources is not there to be chosen.
      const names = who.sources[language].map((s) => s.name);
      source.replaceChildren(...options([["", t("everySource")], ...names.map((name) => [name, name])], chosenSource.get(language) ?? ""));
      state.replaceChildren(...options([["", t("everyState")], ["unread", t("onlyUnread")], ["read", t("onlyRead")]], recall(STATE) ?? ""));
      order.replaceChildren(...options([["", t("usualOrder")], ...(who.likes || who.avoids ? [["interest", t("interestFirst")]] : []), ["easy", t("easyFirst")], ["hard", t("hardFirst")]], recall(ORDER) ?? ""));
      draw(news);
      if (refreshing.has(language)) refresh();
    } catch (error) {
      list.replaceChildren(h("p.error", {}, error.message));
    }
  }
  load();
  return {
    title: t("news"),
    el: h("div.view", {},
      h("section.page", {},
        h("header.row", {}, h("h1.grow", {}, t("news")), button),
        codes.length > 1 && h("div.pair", { role: "group", ariaLabel: t("language") }, codes.map((c) =>
          h("button", { ariaPressed: String(c === language), onclick: () => (location.hash = page(c)) }, languageName(c)))),
        h("div.row.sift", {}, h("label", {}, t("fromSource"), source), h("label", {}, t("show"), state), h("label", {}, t("sortBy"), order)),
        list),
      about),
    leave: () => (left = true),
  };

  function link(item) {
    return h("a", { href: `${page(language)}/${item.id}`, lang: language }, item.title);
  }
  function card(item) {
    return h(`li.card.story${item.read_at ? ".read" : ""}`, {}, picture(item), h("h3", {}, link(item)), item.reason && h("p", {}, item.reason), meta(item));
  }
}

const meta = (item) => h("p.meta", {},
  h("span", {}, item.source), h("span", {}, dayAndTime(item.published_at)), difficulty(item), item.read_at && h("span", {}, t("alreadyRead")));

/** Straight from the site, which is not told where it is being shown. */
const picture = (item) => item.image && h("img.picture", {
  alt: "", loading: "lazy", decoding: "async", referrerPolicy: "no-referrer", onerror: (event) => event.target.remove(), src: item.image });

const difficulty = (item) => item.difficulty && h(`span.level.${item.difficulty}`, { title: t("levelExplained") }, t(`level_${item.difficulty}`));

function drawAbout(target, who, language) {
  target.replaceChildren(
    h("div.row", {}, avatar(who.name, who.name, null, true), h("div.grow", {}, h("h2", {}, who.name), h("small", {}, t("yourEditor")))),
    ...(who.likes ? [h("div", {}, h("strong", {}, t("youLike")), h("p.pre", {}, who.likes))] : [h("p", {}, t("tellEditor", who.name))]),
    ...(who.avoids ? [h("div", {}, h("strong", {}, t("youAvoid")), h("p.pre", {}, who.avoids))] : []),
    h("div", {}, h("strong", {}, t("sources")), h("p", {}, who.sources[language].map((s) => s.name).join(", ") || t("noSources"))),
    ...(store.profile.levels[language] ? [h("p", {}, h("small", {}, t("levelFirst", store.profile.levels[language])))] : []),
    h("a.button.main", { href: "#/news/editor" }, t("editEditor")));
}

// --- Reading ---

const TEXT_SIZE = "news-text-size";
const TEXT_SIZES = [16, 18, 20, 22, 25, 28, 32]; // In pixels.
const USUAL_SIZE = 22;

function openArticle(language, id) {
  const text = h("section.page.article", {}, h("p", {}, t("fetchingArticle")));
  const panel = wordPanel({ scroller: text, language, action: h("button.main", { onclick: () => panel.close() }, t("keepReading")) });
  const clickable = (string) => words(string, language, (word, el) => open(word, [el]));
  const open = (word, els) => panel.open(word, els, () => lookUp(word));
  pickPhrases(text, open);
  const lookUp = (word) => post(`/headlines/${id}/words`, { word }).catch((error) => {
    // A refresh may have taken this piece of news away in the meantime.
    if (error.status === 404) return get(`/dictionary/${language}?${new URLSearchParams({ word })}`);
    throw error;
  });
  const smaller = h("button.bare", { title: t("smallerText"), ariaLabel: t("smallerText"), onclick: () => resize(-1) }, "A−");
  const larger = h("button.bare", { title: t("largerText"), ariaLabel: t("largerText"), onclick: () => resize(1) }, "A+");
  const tools = h("div.tools", {}, h("a.back", { href: page(language) }, t("backToNews")), h("div.pair", {}, smaller, larger));
  function resize(steps) {
    const saved = TEXT_SIZES.indexOf(Number(recall(TEXT_SIZE)));
    const now = saved < 0 ? TEXT_SIZES.indexOf(USUAL_SIZE) : saved;
    const next = Math.min(Math.max(now + steps, 0), TEXT_SIZES.length - 1);
    if (steps) remember(TEXT_SIZE, String(TEXT_SIZES[next]));
    text.style.setProperty("--text", `${TEXT_SIZES[next]}px`);
    smaller.disabled = next === 0;
    larger.disabled = next === TEXT_SIZES.length - 1;
  }
  resize(0);

  async function load() {
    try {
      const { headline, paragraphs, whole } = await post(`/headlines/${id}/open`);
      const shown = paragraphs.length ? paragraphs : [headline.summary].filter(Boolean);
      const original = h("a.button", { href: headline.url, target: "_blank", rel: "noreferrer" }, t("readOnSite", headline.source));
      text.replaceChildren(...[
        tools,
        h("h1", { lang: language }, clickable(headline.title)),
        meta({ ...headline, read_at: null }),
        picture(headline),
        ...shown.map((paragraph) => h("p.paragraph", { lang: language }, clickable(paragraph))),
        !whole && h("p.error", {}, t(paragraphs.length ? "onlyExcerpt" : "noArticle", headline.source)),
        h("div.row", {}, original),
      ].filter(Boolean));
    } catch (error) {
      text.replaceChildren(tools, h("p.error", {}, error.message));
    }
  }
  load();
  return { title: t("news"), el: h("div.view.talking", {}, text, panel.el) };
}
