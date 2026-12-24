import { post } from "./api.js";

/** Tells this browser's other tabs that the account changed: they share the session. */
const CHOSEN = "liubovi.account";
const LEFT = "left";

export const hasLeft = () => localStorage.getItem(CHOSEN) === LEFT;

/** Starts over in the new account, so that nothing of the previous one stays on screen. */
export function restart(account, hash = "") {
  localStorage.setItem(CHOSEN, account);
  history.replaceState(null, "", `${location.pathname}${hash}`);
  location.reload();
}

export async function enter(id, password = "", hash = "") {
  await post(`/accounts/${id}/enter`, { password });
  restart(id, hash);
}

export async function leave() {
  await post("/session/leave");
  restart(LEFT);
}

addEventListener("storage", (event) => {
  if (event.key !== CHOSEN) return;
  history.replaceState(null, "", location.pathname);
  location.reload();
});
