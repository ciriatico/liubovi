import { enter, leave } from "../account.js";
import { avatar, busy, h } from "../dom.js";
import { APP, languageName, t } from "../i18n.js";
import { store } from "../store.js";
import * as onboarding from "./onboarding.js";

export const accountName = (account) => account.name || t("unnamed");
export const accountAvatar = (account) => avatar(accountName(account), account.id);

function create() {
  document.querySelector("dialog")?.close();
  document.getElementById("app").replaceChildren(onboarding.open(() => location.reload()));
}

/** The first screen when nobody is signed in. */
export function choose() {
  return h("div.welcome", {},
    h("div", {}, h("img", { src: "img/logo.svg", alt: APP }), h("p", {}, t("tagline"))),
    h("section", {}, h("h1", {}, t("whoIsIt")), list(store.accounts), h("button", { onclick: create }, t("newAccount"))));
}

/** The same, over the app, to change to another account. */
export function openSwitcher() {
  const others = store.accounts.filter((a) => a !== store.account);
  const out = h("button.bare", { onclick: () => busy(out, null, leave) }, t("leave"));
  const dialog = h("dialog", { onclose: () => dialog.remove() },
    h("div.stack", {},
      h("div.row", {}, accountAvatar(store.account), h("h2.grow", {}, accountName(store.account))),
      others.length > 0 && h("div.group", {}, h("strong", {}, t("switchTo")), list(others)),
      h("div.row", {}, h("button.main", { onclick: create }, t("newAccount")), out, h("button.bare", { onclick: () => dialog.close() }, t("close")))));
  document.body.append(dialog);
  dialog.showModal();
}

function list(accounts) {
  return h("ul.accounts", {}, accounts.map((account) => {
    const form = h("form.row", { hidden: true, onsubmit: (event) => {
      event.preventDefault();
      busy(go, null, () => enter(account.id, password.value));
    } });
    const password = h("input", { type: "password", autocomplete: "current-password", placeholder: t("password"), ariaLabel: t("password"), maxLength: 200 });
    const go = h("button.main", {}, t("enter"));
    form.append(h("div.grow", {}, password), go);
    const open = () => {
      if (!account.has_password) return busy(row, null, () => enter(account.id));
      form.hidden = false;
      password.focus();
    };
    const row = h("button.account", { type: "button", onclick: open }, accountAvatar(account),
      h("span", {}, h("strong.clip", {}, accountName(account)), h("small.clip", {}, account.languages.map(languageName).join(", "))));
    return h("li", {}, row, form);
  }));
}
