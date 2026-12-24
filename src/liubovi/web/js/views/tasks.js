import { get, post } from "../api.js";
import { busy, h } from "../dom.js";
import { languageName, t } from "../i18n.js";
import { store } from "../store.js";
import { options } from "./fields.js";

const KINDS = ["writing", "translation", "fill_gaps"];

/** One exercise, or the form that asks for a new one. The list is in "To review". */
export function open(id) {
  const page = h("section.page");
  const load = async () => {
    try {
      const exercise = (await get("/exercises")).find((e) => e.id === id);
      page.replaceChildren(...(exercise ? drawExercise(exercise, load) : newTask()));
    } catch (error) {
      page.replaceChildren(h("p.error", {}, error.message));
    }
  };
  load();
  return { title: t("tasks"), el: page };
}

function newTask() {
  const teachers = store.agents.filter((a) => a.role === "teacher");
  if (!teachers.length) return [backLink(), h("h1", {}, t("newTask")), h("p", {}, t("noTeacher")), h("a.button.main", { href: "#/people/new" }, t("newAgent"))];
  const teacher = h("select", { id: "teacher" }, options(teachers.map((a) => [a.id, `${a.name} (${languageName(a.language)})`])));
  const kind = h("select", { id: "kind" }, options(KINDS.map((k) => [k, t(k)])));
  const topic = h("input", { id: "topic", maxLength: 300 });
  const button = h("button.main", {}, t("propose"));
  const submit = (event) => {
    event.preventDefault();
    busy(button, t("preparing"), async () => {
      const exercise = await post("/exercises", { teacher_id: teacher.value, kind: kind.value, topic: topic.value });
      location.hash = `#/tasks/${exercise.id}`;
    });
  };
  return [backLink(), h("h1", {}, t("newTask")),
    h("form", { onsubmit: submit },
      h("label.field", {}, t("withTeacher"), teacher),
      h("label.field", {}, t("kind"), kind),
      h("label.field", {}, t("topic"), topic),
      h("div.row", {}, button))];
}

const backLink = () => h("p", {}, h("a", { href: "#/review" }, t("review")));

function drawExercise(exercise, reload) {
  const { correction } = exercise;
  return [backLink(),
    h("header", {}, h("h1", {}, exercise.title), h("p.soft", {}, `${languageName(exercise.language)} ${exercise.level}, ${t(exercise.kind)}`)),
    h("p.pre", {}, exercise.instructions),
    h("p.pre.card", {}, exercise.content),
    correction ? drawCorrection(exercise) : answerForm(exercise, reload)];
}

function answerForm(exercise, reload) {
  const answer = h("textarea", { id: "answer", rows: 9, maxLength: 8000, value: exercise.answer, lang: exercise.language, required: true });
  const button = h("button.main", {}, t("submit"));
  const submit = (event) => {
    event.preventDefault();
    busy(button, t("correcting"), async () => {
      await post(`/exercises/${exercise.id}/answer`, { answer: answer.value });
      await reload();
    });
  };
  return h("form", { onsubmit: submit }, h("label.field", {}, t("yourAnswer"), answer), h("div.row", {}, button));
}

function drawCorrection({ answer, correction, language }) {
  return h("div.stack", {},
    h("div.row", {}, h("span.score", {}, correction.score), h("p.grow.pre", {}, correction.feedback)),
    h("h2", {}, t("yourAnswer")), h("p.pre", { lang: language }, answer),
    h("h2", {}, t("corrected")), h("p.pre", { lang: language }, correction.corrected_text),
    h("h2", {}, t("mistakes")),
    correction.mistakes.length
      ? h("ul.cards", {}, correction.mistakes.map((m) =>
          h("li.card.fix", {}, h("p", { lang: language }, h("s", {}, m.excerpt)), h("p.right", { lang: language }, m.correction), h("p.why", {}, m.explanation))))
      : h("p", {}, t("noMistakes")));
}
