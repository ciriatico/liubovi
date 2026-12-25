import { del, get, post, put } from "../api.js";
import { avatar, busy, h, iconButton, toast } from "../dom.js";
import { languageName, t } from "../i18n.js";
import { directWith, learned, loadAgents, loadConversations, store } from "../store.js";
import { languagePicker, modelPicker, options } from "./fields.js";

const INTERVALS = [0, 30, 60, 120, 240, 480, 1440];
const interval = (m) => (m === 0 ? t("never") : m < 60 ? t("minutes", m) : t("hours", m / 60));

export function open(id) {
  const agent = store.agents.find((a) => a.id === id);
  const editing = agent || id === "new";
  return {
    title: t("people"),
    el: h(editing ? "div.view.editing" : "div.view", {},
      h("section.page", {},
        h("div.row", {}, h("h1.grow", {}, t("whoYouTalkTo")), h("a.button.main", { href: "#/people/new" }, t("newAgent"))),
        store.agents.length ? h("div.people", {}, store.agents.map((a) => card(a, a === agent))) : h("p", {}, t("noPeople"))),
      editing && edit(agent)),
  };
}

function card(agent, current) {
  return h("a.person", { href: `#/people/${agent.id}`, "aria-current": current && "true" },
    avatar(agent.name, agent.id, agent.language, true),
    h("div", {},
      h("h2", { lang: agent.language }, agent.name),
      h("small", {}, languageName(agent.language) + (agent.role === "teacher" ? `, ${t("teacher").toLowerCase()}` : "")),
      h("p", {}, agent.personality)));
}

function edit(agent) {
  const name = h("input", { id: "agent-name", required: true, maxLength: 40, pattern: "\\S+", value: agent?.name ?? "" });
  const role = h("select", { id: "agent-role" }, options([["colleague", t("colleague")], ["teacher", t("teacher")]], agent?.role));
  const language = languagePicker(agent?.language ?? learned()[0], undefined, { id: "agent-language" });
  const personality = h("textarea", { id: "agent-personality", rows: 4, maxLength: 2000, value: agent?.personality ?? "", placeholder: t("personalityHint") });
  const interests = h("textarea", { id: "agent-interests", rows: 2, value: agent?.interests.join(", ") ?? "", placeholder: t("interestsHint") });
  const goals = h("textarea", { id: "agent-goals", rows: 3, maxLength: 2000, value: agent?.goals ?? "", placeholder: t("goalsHint") });
  const instructions = h("textarea", { id: "agent-instructions", rows: 3, maxLength: 4000, value: agent?.instructions ?? "", placeholder: t("instructionsHint") });
  const minutes = agent?.initiative_minutes ?? 240;
  const choices = [...new Set([...INTERVALS, minutes])].sort((a, b) => a - b);
  const initiative = h("select", { id: "agent-initiative" }, options(choices.map((m) => [String(m), interval(m)]), String(minutes)));
  const voice = h("input", { id: "agent-voice", maxLength: 80, value: agent?.voice ?? "", placeholder: t("automatic") });
  const known = h("datalist", { id: "voices" });
  voice.setAttribute("list", "voices");
  const suggest = async () => {
    const { call_voices } = await get("/capabilities");
    const fits = (v) => !v.language || v.language === language.value;
    known.replaceChildren(...(call_voices ?? []).filter(fits).map((v) =>
      h("option", { value: v.name }, v.language ? `${t(v.presentation)}, ${languageName(v.language)}` : t("anyLanguage"))));
  };
  suggest().catch(() => {});
  language.addEventListener("change", () => suggest().catch(() => {}));
  const model = modelPicker(agent?.model, true);
  const button = h("button.main", {}, t("save"));
  const finish = async (target) => {
    await Promise.all([loadAgents(), loadConversations()]);
    if (location.hash === target) window.dispatchEvent(new Event("hashchange"));
    else location.hash = target;
  };
  const submit = (event) => {
    event.preventDefault();
    busy(button, null, async () => {
      const body = {
        name: name.value, role: role.value, language: language.value, personality: personality.value,
        goals: goals.value.trim(), instructions: instructions.value.trim(),
        interests: interests.value.split(","), initiative_minutes: Number(initiative.value), voice: voice.value, model: model.value(),
      };
      const saved = await (agent ? put(`/agents/${agent.id}`, body) : post("/agents", body));
      toast(t("saved"));
      await finish(`#/people/${saved.id}`);
    });
  };
  const remove = async () => {
    if (!confirm(t("removeAgentSure", agent.name))) return;
    try {
      await del(`/agents/${agent.id}`);
      await finish("#/people");
    } catch (error) {
      toast(error.message);
    }
  };
  const chat = agent && directWith(agent);
  return h("aside.side.plain", {},
    h("form", { onsubmit: submit },
      h("div.row", {}, h("h2.grow", { lang: agent?.language }, agent ? agent.name : t("newAgent")), iconButton("close", t("close"), () => (location.hash = "#/people"))),
      chat && h("a.button", { href: `#/chats/${chat.id}` }, t("talk")),
      !agent && templatePicker((chosen) => {
        name.value = chosen.name;
        role.value = chosen.role;
        language.value = chosen.language;
        personality.value = chosen.personality;
        interests.value = chosen.interests.join(", ");
        initiative.value = String(chosen.initiative_minutes);
      }),
      h("label.field", {}, t("name"), name),
      h("div.row", {}, h("label.field.grow", {}, t("role"), role), h("label.field.grow", {}, t("language"), language)),
      h("label.field", {}, t("personality"), personality),
      h("label.field", {}, t("interests"), interests),
      h("label.field", {}, t("goals"), goals),
      h("label.field", {}, t("instructions"), instructions),
      h("label.field", {}, t("initiative"), initiative),
      h("div.group", {}, h("strong", {}, t("provider")), model.el),
      h("label.field", {}, t("voice"), voice, known, h("small", {}, t("voiceHint"))),
      button,
      agent && h("button.bare", { type: "button", onclick: remove }, t("remove"))));
}

/** Fills the form in. Everything can still be changed before saving. */
function templatePicker(apply) {
  const select = h("select", { id: "agent-template" }, options([["", t("fromScratch")]]));
  let templates = [];
  get("/agent-templates").then((found) => {
    templates = found;
    select.append(...options(found.map((a) => [a.id, `${a.name} (${languageName(a.language)}, ${t(a.role)})`])));
  }).catch(() => {});
  select.addEventListener("change", () => {
    const chosen = templates.find((a) => a.id === select.value);
    if (chosen) apply(chosen);
  });
  return h("label.field", {}, t("startFrom"), select);
}
