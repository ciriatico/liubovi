import { restart } from "../account.js";
import { post, put } from "../api.js";
import { busy, h, toast } from "../dom.js";
import { setBaseLanguage, t } from "../i18n.js";
import { store } from "../store.js";
import { baseLanguagePicker, levelsPicker, modelPicker } from "./fields.js";

export function open() {
  const { profile } = store;
  const name = h("input", { id: "name", value: profile.name, maxLength: 60 });
  const base = baseLanguagePicker(profile.base_language);
  const levels = levelsPicker(profile.levels);
  const initiative = h("input", { type: "checkbox", id: "initiative", checked: profile.initiative_enabled });
  const model = modelPicker(profile.default_model, false);
  const corrections = h("input", { type: "checkbox", id: "corrections", checked: profile.corrections_enabled });
  const correctionModel = modelPicker(profile.correction_model, true);
  const button = h("button.main", {}, t("save"));
  const connections = h("div.cards");
  const submit = (event) => {
    event.preventDefault();
    const chosen = levels.value();
    if (!Object.keys(chosen).length) return toast(t("pickLanguage"));
    busy(button, null, async () => {
      store.profile = await put("/profile", {
        name: name.value, base_language: base.value, levels: chosen,
        default_model: model.value(), initiative_enabled: initiative.checked,
        corrections_enabled: corrections.checked, correction_model: correctionModel.value(),
      });
      store.account.name = store.profile.name;
      setBaseLanguage(store.profile.base_language);
      window.dispatchEvent(new Event("languagechanged"));
      toast(t("saved"));
    });
  };
  model.capabilities.then((c) =>
    connections.replaceChildren(
      ...c.providers.map((p) => h("div.card", {}, h("h3", {}, p.name), p.problem ? h("p", {}, p.problem) : h("p", {}, t("ready")), h("small", {}, p.default_model))),
      h("div.card", {}, h("h3", {}, t("audio")), h("p", {}, t(c.speech_to_text ? "sttOn" : "sttOff")), h("p", {}, t(c.text_to_speech ? "ttsOn" : "ttsOff"))),
    )).catch((error) => connections.replaceChildren(h("p.error", {}, error.message)));
  return {
    title: t("settings"),
    el: h("section.page", {}, h("h1", {}, t("settings")),
      h("form", { onsubmit: submit },
        h("label.field", {}, t("yourName"), name),
        h("label.field", {}, t("baseLanguage"), base),
        h("div.group", {}, h("strong", {}, t("learning")), levels.el),
        h("label.check", {}, initiative, t("initiativeOn")),
        h("div.group", {}, h("strong", {}, t("defaultModel")), model.el),
        h("div.group", {}, h("h2", {}, t("corrections")), h("label.check", {}, corrections, t("correctionsOn")),
          h("strong", {}, t("correctionModel")), correctionModel.el, h("small", {}, t("correctionHint"))),
        h("div.row", {}, button)),
      h("div.group", {}, h("h2", {}, t("notifications")), notifications()),
      h("div.group", {}, h("h2", {}, t("providers")), connections),
      accountSection()),
  };
}

function accountSection() {
  const { has_password } = store.account;
  const field = (id, autocomplete) => h("input", { id, type: "password", maxLength: 200, autocomplete });
  const current = field("current-password", "current-password");
  const next = field("new-password", "new-password");
  const button = h("button", {}, t(has_password ? "changePassword" : "setPassword"));
  const submit = (event) => {
    event.preventDefault();
    if (!has_password && !next.value) return next.focus();
    busy(button, null, async () => {
      await put("/account/password", { current: current.value, new: next.value });
      store.account.has_password = next.value !== "";
      section.replaceWith(accountSection());
      toast(t("saved"));
    });
  };
  const erase = h("button", { type: "button", onclick: () => {
    if (confirm(t("deleteAccountSure"))) busy(erase, null, async () => {
      await post("/account/delete", { password: current.value });
      restart("deleted");
    });
  } }, t("deleteAccount"));
  const section = h("form.group", { onsubmit: submit },
    h("h2", {}, t("account")),
    has_password && h("label.field", {}, t("currentPassword"), current),
    h("label.field", {}, t("newPassword"), next, h("small", {}, t(has_password ? "removePasswordHint" : "passwordHint"))),
    h("div.row", {}, button, erase));
  return section;
}

function notifications() {
  const box = h("div");
  const draw = () => {
    const state = window.Notification?.permission ?? "denied";
    box.replaceChildren(
      state === "default"
        ? h("button", { onclick: () => Notification.requestPermission().then(draw) }, t("enable"))
        : h("p", {}, t(state === "granted" ? "enabled" : "blocked")));
  };
  draw();
  return box;
}
