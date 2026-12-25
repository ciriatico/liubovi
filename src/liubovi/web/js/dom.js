/** Builds an element. Children are always inserted as text or nodes, never as HTML. */
export function h(tag, props = {}, ...children) {
  const [name, ...classes] = tag.split(".");
  const el = document.createElement(name || "div");
  if (classes.length) el.className = classes.join(" ");
  for (const [key, value] of Object.entries(props ?? {})) {
    if (value == null || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key in el && key !== "list" && key !== "style") el[key] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.flat(Infinity).filter((c) => c != null && c !== false));
  return el;
}

const PATHS = {
  settings: "M4 7h9M17 7h3M4 17h3M11 17h9M15 9.500a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM9 19.500a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  play: "M4 9.500v5h3.500L12 18V6L7.5 9.500zM15.5 9a4 4 0 0 1 0 6M18 6.500a8 8 0 0 1 0 11",
  close: "M6 6l12 12M18 6L6 18",
  call: "M6.500 4h3l1.500 4-2 1.500a11 11 0 0 0 5.500 5.500l1.500-2 4 1.500v3A2 2 0 0 1 18 19.500 14.500 14.500 0 0 1 4.500 6a2 2 0 0 1 2-2z",
  back: "M14 6l-6 6 6 6",
  trash: "M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13",
};

export function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  const path = document.createElementNS(ns, "path");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": true })) svg.setAttribute(k, v);
  path.setAttribute("d", PATHS[name]);
  svg.append(path);
  return svg;
}

export function iconButton(name, label, onclick, props = {}) {
  return h("button.icon.bare", { type: "button", title: label, ariaLabel: label, onclick, ...props }, icon(name));
}

/** A bubble with the initial. The same key always gets the same colour. */
export function avatar(name, key, language, big = false) {
  const colour = [...key].reduce((sum, c) => sum + c.charCodeAt(0), 0) % 3;
  return h(`div.avatar.c${colour}${big ? ".big" : ""}`, { ariaHidden: "true", lang: language }, [...name][0]?.toUpperCase());
}

/** Shown on phones, where the menu is a screen of its own. */
export const homeLink = (label) =>
  h("a.home-link", { href: "#/chats", ariaLabel: label }, icon("back"), h("img", { src: "img/symbol.svg", alt: "" }));

export function toast(text, href) {
  const el = h(href ? "a.toast" : "div.toast", href ? { href } : {}, text);
  el.addEventListener("click", () => el.remove());
  // A lively group shows its latest message, not a pile of them.
  if (href) document.querySelectorAll("a.toast").forEach((old) => old.hash === el.hash && old.remove());
  document.getElementById("toasts").append(el);
  setTimeout(() => el.remove(), 6000);
}

/** Runs an action with its button disabled, and shows what went wrong, if anything. */
export async function busy(button, label, action) {
  const before = [...button.childNodes];
  button.disabled = true;
  if (label) button.replaceChildren(label);
  try {
    return await action();
  } catch (error) {
    toast(error.message);
  } finally {
    button.disabled = false;
    button.replaceChildren(...before);
  }
}
