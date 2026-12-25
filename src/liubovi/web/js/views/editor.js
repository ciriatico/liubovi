import { get, post, put } from "../api.js";
import { busy, h, toast } from "../dom.js";
import { languageName, t } from "../i18n.js";
import { learned } from "../store.js";
import { modelPicker } from "./fields.js";

/** Who the news editor is, what it knows about the reader, and where it looks. */
export function open() {
  const root = h("section.page", {}, h("p", {}, t("loading")));
  get("/news-editor").then((found) => root.replaceChildren(...draw(found)))
    .catch((error) => root.replaceChildren(h("p.error", {}, error.message)));
  return { title: t("news"), el: root };
}

function draw({ editor, suggested }) {
  const area = (value, placeholder) => h("textarea", { value, placeholder, rows: 3, maxLength: 2000 });
  const name = h("input", { value: editor.name, maxLength: 40, required: true });
  const likes = area(editor.likes, t("likesHint"));
  const avoids = area(editor.avoids, t("avoidsHint"));
  const model = modelPicker(editor.model, true);
  const pickers = learned().map((code) => sourcesPicker(code, editor.sources[code], suggested[code]));
  const save = h("button.main", {}, t("save"));
  const submit = (event) => {
    event.preventDefault();
    busy(save, null, async () => {
      const sources = { ...editor.sources, ...Object.fromEntries(pickers.map((p) => [p.code, p.value()])) };
      await put("/news-editor", { name: name.value, likes: likes.value, avoids: avoids.value, model: model.value(), sources });
      toast(t("saved"));
      location.hash = "#/news";
    });
  };
  return [
    h("a.back", { href: "#/news" }, t("backToNews")),
    h("h1", {}, t("yourEditor")),
    h("form", { onsubmit: submit },
      h("label.field", {}, t("name"), name),
      h("label.field", {}, t("youLike"), likes),
      h("label.field", {}, t("youAvoid"), avoids),
      h("div.group", {}, h("strong", {}, t("provider")), model.el, h("small", {}, t("editorModelHint"))),
      h("h2", {}, t("sources")),
      pickers.map((p) => p.el),
      h("div.row", {}, save)),
  ];
}

function sourcesPicker(code, chosen, suggested) {
  const list = h("ul");
  const rows = [];
  const add = (source, checked) => {
    const known = rows.find((r) => r.source.url === source.url);
    if (known) return (known.check.checked = true);
    const check = h("input", { type: "checkbox", checked });
    rows.push({ source, check });
    list.append(h("li", {}, h("label.check", {}, check, source.name)));
  };
  const isChosen = (source) => chosen.some((c) => c.url === source.url);
  suggested.forEach((s) => add(s, isChosen(s)));
  chosen.forEach((s) => add(s, true));
  const address = h("input", { type: "text", inputMode: "url", placeholder: t("addSource"), ariaLabel: `${t("addSource")} (${languageName(code)})`, maxLength: 500 });
  const find = () => address.value.trim() && busy(button, t("lookingForFeed"), async () => {
    add(await post("/news-sources/find", { address: address.value }), true);
    address.value = "";
  });
  const button = h("button", { type: "button", onclick: find }, t("add"));
  address.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    find();
  });
  return {
    code,
    el: h("div.group", {}, h("h3", {}, languageName(code)), list, h("div.row", {}, h("div.grow", {}, address), button)),
    value: () => rows.filter((r) => r.check.checked).map((r) => r.source),
  };
}
