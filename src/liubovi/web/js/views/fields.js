import { get } from "../api.js";
import { h } from "../dom.js";
import { BASE_LANGUAGES, LANGUAGES, languageName, LEVELS, t } from "../i18n.js";

export const options = (pairs, selected) =>
  pairs.map(([value, label]) => h("option", { value, selected: value === selected }, label));

export const languagePicker = (selected, codes = LANGUAGES, props = {}) =>
  h("select", props, options(codes.map((c) => [c, languageName(c)]), selected));

export const baseLanguagePicker = (selected) => languagePicker(selected, BASE_LANGUAGES, { id: "base-language" });

export function levelsPicker(levels) {
  const rows = LANGUAGES.map((code) => {
    const check = h("input", { type: "checkbox", id: `learn-${code}`, checked: code in levels });
    const level = h("select", { ariaLabel: languageName(code) }, options(LEVELS.map((l) => [l, l]), levels[code] ?? "A2"));
    const sync = () => (level.style.visibility = check.checked ? "visible" : "hidden");
    check.addEventListener("change", sync);
    sync();
    return { code, check, level, el: h("div.row", {}, h("label.check", {}, check, languageName(code)), level) };
  });
  return {
    el: h("div.levels.picker", {}, rows.map((r) => r.el)),
    value: () => Object.fromEntries(rows.filter((r) => r.check.checked).map((r) => [r.code, r.level.value])),
  };
}

/** Provider + model. `ref` null means the app's default, offered when `optional`. */
export function modelPicker(ref, optional) {
  const provider = h("select", { ariaLabel: t("provider") });
  const datalist = h("datalist", { id: `models-${Math.random().toString(36).slice(2)}` });
  const model = h("input", { ariaLabel: t("model"), value: ref?.model ?? "" });
  model.setAttribute("list", datalist.id);
  const fill = (providers) => {
    const names = providers.map((p) => p.name);
    if (ref && !names.includes(ref.provider)) names.push(ref.provider);
    const chosen = provider.value || ref?.provider || "";
    provider.replaceChildren(...options([...(optional ? [["", t("appDefault")]] : []), ...names.map((n) => [n, n])], chosen));
    const sync = () => {
      const info = providers.find((p) => p.name === provider.value);
      model.hidden = !provider.value;
      model.placeholder = info ? t("modelDefault", info.default_model) : "";
      datalist.replaceChildren(...(info?.models ?? []).map((m) => h("option", { value: m })));
    };
    provider.onchange = () => {
      model.value = "";
      sync();
    };
    sync();
  };
  fill([]);
  const capabilities = get("/capabilities").then((c) => (fill(c.providers), c));
  capabilities.catch(() => {});
  return {
    el: h("div.row", {}, h("div.grow", {}, provider), h("div.grow", {}, model), datalist),
    value: () => (provider.value ? { provider: provider.value, model: model.value } : null),
    capabilities,
  };
}
