import { restart } from "../account.js";
import { get, post } from "../api.js";
import { busy, h, toast } from "../dom.js";
import { APP, baseLanguage, setBaseLanguage, t } from "../i18n.js";
import { store } from "../store.js";
import { baseLanguagePicker, levelsPicker } from "./fields.js";

/** Creates an account. `back` returns to the ones that already exist. */
export function open(back) {
  const root = h("div.welcome");
  const draw = (name = "") => {
    const nameInput = h("input", { id: "name", value: name, maxLength: 60, autocomplete: "nickname" });
    const password = h("input", { id: "password", type: "password", minLength: 8, maxLength: 200, autocomplete: "new-password" });
    const base = baseLanguagePicker(baseLanguage());
    base.addEventListener("change", () => {
      setBaseLanguage(base.value);
      draw(nameInput.value);
    });
    const levels = levelsPicker({});
    const button = h("button.main", {}, t("start"));
    const submit = (event) => {
      event.preventDefault();
      const chosen = levels.value();
      if (!Object.keys(chosen).length) return toast(t("pickLanguage"));
      busy(button, t("starting"), async () => {
        await post("/accounts", { name: nameInput.value, base_language: base.value, levels: chosen, password: password.value });
        restart((await get("/accounts")).current, "#/people/new");
      });
    };
    root.replaceChildren(
      h("div", {}, h("img", { src: "img/logo.svg", alt: APP }), h("p", {}, t("tagline"))),
      h("form", { onsubmit: submit },
        store.accounts.length > 0 && h("h1", {}, t("newAccount")),
        h("label.field", {}, t("baseLanguage"), base),
        h("label.field", {}, t("yourName"), nameInput),
        h("div.group", {}, h("strong", {}, t("learning")), h("small", {}, t("levelHint")), levels.el),
        h("label.field", {}, t("passwordOptional"), password, h("small", {}, t("passwordHint"))),
        button,
        store.accounts.length > 0 && h("button.bare", { type: "button", onclick: back }, t("back"))),
    );
  };
  draw();
  return root;
}
