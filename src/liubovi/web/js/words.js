import { h } from "./dom.js";

/** The text with every word clickable. */
export function words(text, language, onclick) {
  return [...new Intl.Segmenter(language, { granularity: "word" }).segment(text)].map(({ segment, isWordLike }) =>
    isWordLike ? h("span.word", { onclick: (e) => onclick(segment, e.currentTarget) }, segment) : segment);
}

export const mistakes = (review) => review.pieces.filter((p) => p.correction !== null);
export const corrected = (review) => review.pieces.map((p) => p.correction ?? p.text).join("");
