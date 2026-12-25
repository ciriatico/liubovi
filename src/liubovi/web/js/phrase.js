// Several words looked up together. With a mouse, dragging over them lights them up, and letting
// go opens the entry, as clicking on one does. A finger adjusts the selection little by little,
// and a long one is more likely to be copied: those get a button instead.

import { h } from "./dom.js";
import { t } from "./i18n.js";

const LONGEST = 80; // The dictionary takes no more than this.
const MOST_WORDS = 5; // To open without asking.
const DRAG = 5; // In pixels. Less than this is a click.
const pickers = new WeakMap(); // Element -> what to do with a selection inside it.
const button = h("button.main.look-up", { type: "button", hidden: true });
let pressed = null, waiting, choose, lit = [], opened = "";

/** `onpick` gets the expression and the elements of its words. */
export const pickPhrases = (el, onpick) => pickers.set(el, onpick);

function found() {
  const selection = getSelection();
  if (!selection.rangeCount || selection.isCollapsed) return null;
  const range = selection.getRangeAt(0);
  let el = range.commonAncestorContainer;
  if (!(el instanceof Element)) el = el.parentElement;
  // Inside one message or paragraph: an expression does not go over to the next one.
  const block = el?.closest(".bubble, .paragraph, .article h1");
  while (el && !pickers.has(el)) el = el.parentElement;
  if (!block || !el) return null;
  // Whoever drags seldom stops exactly at the end of a word. Take the whole of it.
  const words = [...block.querySelectorAll(".word")].filter((word) => {
    const inside = document.createRange();
    inside.selectNodeContents(word);
    return range.compareBoundaryPoints(Range.END_TO_START, inside) < 0 && range.compareBoundaryPoints(Range.START_TO_END, inside) > 0;
  });
  if (words.length < 2) return null;
  const whole = document.createRange();
  whole.setStartBefore(words[0]);
  whole.setEndAfter(words.at(-1));
  const text = whole.toString().replace(/\s+/g, " ").trim();
  return text.length > LONGEST ? null : { text, words, whole, pick: pickers.get(el) };
}

function light(words) {
  lit.forEach((word) => word.classList.remove("picked"));
  lit = words;
  lit.forEach((word) => word.classList.add("picked"));
}

/** The end of a drag. The words stay selected, whole, in case it was to copy them. */
function release(phrase) {
  opened = phrase.text;
  const selection = getSelection();
  selection.removeAllRanges();
  selection.addRange(phrase.whole);
  phrase.pick(phrase.text, phrase.words);
}

function offer() {
  const phrase = found();
  button.hidden = !phrase || phrase.text === opened;
  if (button.hidden) return;
  choose = phrase;
  button.textContent = t("searchPhrase", phrase.text);
  const { left, bottom } = phrase.words.at(-1).getBoundingClientRect();
  button.style.left = `${Math.max(8, Math.min(left, innerWidth - button.offsetWidth - 8))}px`;
  button.style.top = `${Math.min(bottom + 10, innerHeight - button.offsetHeight - 8)}px`;
}

const later = () => {
  clearTimeout(waiting);
  if (!pressed) waiting = setTimeout(offer, 150);
};
const hide = () => (button.hidden = true);

button.addEventListener("pointerdown", (event) => event.preventDefault()); // Keeps the selection.
button.addEventListener("click", () => {
  hide();
  getSelection().removeAllRanges();
  choose.pick(choose.text, choose.words);
});
document.addEventListener("selectionchange", () => {
  if (getSelection().isCollapsed) hide();
  if (pressed?.mouse) light(found()?.words ?? []);
  later();
});
document.addEventListener("pointerdown", ({ pointerType, button: which, shiftKey, target, clientX: x, clientY: y }) => {
  pressed = { mouse: pointerType === "mouse" && which === 0, x, y };
  opened = "";
  // Dragging what is already selected would carry the text around instead of selecting again.
  if (pressed.mouse && !shiftKey && target.closest(".bubble, .paragraph, .article h1")) getSelection().removeAllRanges();
});
document.addEventListener("pointerup", ({ clientX, clientY }) => {
  const from = pressed;
  pressed = null;
  light([]);
  const dragged = from?.mouse && Math.hypot(clientX - from.x, clientY - from.y) > DRAG;
  const phrase = dragged && found();
  if (phrase && phrase.words.length <= MOST_WORDS) release(phrase);
  else later();
});
document.addEventListener("pointercancel", () => {
  pressed = null;
  light([]);
  later();
});
document.addEventListener("scroll", hide, true);
window.addEventListener("hashchange", hide);
document.body.append(button);
