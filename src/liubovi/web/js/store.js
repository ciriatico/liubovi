import { get, put } from "./api.js";
import { setBaseLanguage } from "./i18n.js";

/** What several screens need. Screens reload it through these functions. */
export const store = {
  // Every account in this app, and the one in use.
  accounts: [],
  account: null,
  profile: null,
  agents: [],
  conversations: [],
  // Agents writing right now, and replies that failed: "conversation/agent" -> reason.
  typing: new Set(),
  failed: new Map(),
};

/** Small choices kept in the browser, for each account. */
export const recall = (key) => localStorage.getItem(`liubovi.${store.account.id}.${key}`);
export const remember = (key, value) => localStorage.setItem(`liubovi.${store.account.id}.${key}`, value);

export const loadAgents = async () => (store.agents = await get("/agents"));
export const loadConversations = async () => (store.conversations = await get("/conversations"));
export const agentById = (id) => store.agents.find((a) => a.id === id);
export const directWith = (agent) =>
  store.conversations.find((c) => !c.conversation.is_group && c.conversation.agent_ids[0] === agent.id)?.conversation;
export const languageOf = (conversation) => agentById(conversation.agent_ids[0])?.language;
export const unreadTotal = () => store.conversations.reduce((sum, c) => sum + c.unread, 0);
export const learned = () => Object.keys(store.profile.levels);

export async function saveProfile(changes) {
  store.profile = await put("/profile", { ...store.profile, ...changes });
  store.account.name = store.profile.name;
  setBaseLanguage(store.profile.base_language);
  window.dispatchEvent(new Event("languagechanged"));
}
