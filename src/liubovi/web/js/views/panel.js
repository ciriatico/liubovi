import { h, iconButton } from "../dom.js";
import { t } from "../i18n.js";
import { store } from "../store.js";
import { drawEntry, failure, href } from "./dictionary.js";

const wide = () => matchMedia("(min-width: 1121px)").matches;

/** The entry of the word clicked on, beside the text it is in. `scroller` is what scrolls the text. */
export function wordPanel({ scroller, language, action, onclose }) {
  const el = h("aside.side.panel", { hidden: true, ariaLabel: t("dictionary") });
  let current = null;
  const unmark = () => scroller.querySelectorAll(".word.open").forEach((word) => word.classList.remove("open"));

  function close() {
    current = null;
    el.hidden = true;
    scroller.classList.remove("under");
    unmark();
    onclose?.();
  }

  /** `targets` are the elements of its words. `request` asks the server for the entry. */
  async function open(word, targets, request) {
    unmark();
    targets.forEach((target) => target.classList.add("open"));
    const mine = (current = {});
    const body = h("div", {}, searching(word));
    el.hidden = false;
    el.replaceChildren(iconButton("close", t("close"), close, { className: "icon bare shut" }), body,
      h("footer.row", {}, h("a.button", { href: href(language, word) }, t("seeAll")), action));
    el.scrollTop = 0;
    // On a sheet, the word clicked on must not end up underneath.
    scroller.classList.add("under");
    if (!wide()) targets[0].scrollIntoView({ block: "start" });
    try {
      const entry = await request();
      if (current === mine) body.replaceChildren(drawEntry(entry, { compact: true }));
    } catch (error) {
      if (current === mine) body.replaceChildren(h("p.error", {}, failure(error, word, language)));
    }
  }
  return { el, open, close };
}

export const searching = (word) => [
  h("p", {}, t("searching", word)),
  store.profile.definitions === "base" && h("p", {}, h("small", {}, t("slowHint"))),
].filter(Boolean);
