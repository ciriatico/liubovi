import { del, post, put } from "../api.js";
import { busy, h, toast } from "../dom.js";
import { languageName, t } from "../i18n.js";
import { languageOf, learned, loadConversations, store } from "../store.js";
import { options } from "./fields.js";

const path = (id) => `/conversations/${encodeURIComponent(id)}`;
const BANTER = [[0, "banterNone"], [3, "banterSome"], [6, "banterLots"], [12, "banterMax"]];

export function editGroup(group) {
  const title = h("input", { id: "group-title", maxLength: 80, value: group?.title ?? "" });
  const codes = [...new Set([...learned(), ...store.agents.map((a) => a.language)])];
  const language = h("select", { id: "group-language" }, options(codes.map((c) => [c, languageName(c)]), group && languageOf(group)));
  const banter = h("select", { id: "group-banter" }, options(BANTER.map(([n, label]) => [String(n), t(label, n)]), String(group?.banter ?? 3)));
  const members = h("div");
  const draw = () =>
    members.replaceChildren(...store.agents.filter((a) => a.language === language.value).map((a) =>
      h("label.check", {}, h("input", { type: "checkbox", value: a.id, checked: group?.agent_ids.includes(a.id) }), a.name)));
  language.addEventListener("change", draw);
  draw();
  const button = h("button.main", {}, t(group ? "save" : "create"));
  const submit = (event) => {
    event.preventDefault();
    busy(button, null, async () => {
      const agent_ids = [...members.querySelectorAll(":checked")].map((c) => c.value);
      const body = { title: title.value, agent_ids, banter: Number(banter.value) };
      const saved = await (group ? put(path(group.id), body) : post("/conversations", body));
      await loadConversations();
      dialog.close();
      if (group) window.dispatchEvent(new Event("hashchange"));
      else location.hash = `#/chats/${saved.id}`;
    });
  };
  const remove = async () => {
    if (!confirm(t("removeGroupSure"))) return;
    try {
      await del(path(group.id));
      await loadConversations();
      dialog.close();
      location.hash = "#/chats";
    } catch (error) {
      toast(error.message);
    }
  };
  const dialog = h("dialog", { onclose: () => dialog.remove() },
    h("form", { onsubmit: submit },
      h("h2", {}, group ? group.title : t("newGroup")),
      h("label.field", {}, t("groupName"), title),
      h("label.field", {}, t("language"), language),
      h("div.group", {}, h("strong", {}, t("groupMembers")), members),
      h("label.field", {}, t("banter"), banter),
      h("div.row", {}, button, h("button", { type: "button", onclick: () => dialog.close() }, t("cancel")),
        group && h("button.bare", { type: "button", onclick: remove }, t("removeGroup")))));
  document.body.append(dialog);
  dialog.showModal();
}
