import { h } from "./dom.js";
import { t } from "./i18n.js";
import { recall, remember } from "./store.js";

const WIDTH = "side-width";
const MIN = 280;
// The text beside it keeps at least this much. The style sheet enforces it too.
const ROOM = 420;
const STEP = 24;

const root = document.documentElement;
const apply = (width) => (width ? root.style.setProperty("--side", `${width}px`) : root.style.removeProperty("--side"));

/** Lets the learner set the width of the panels at the side of a screen: one for all of them. */
export function makeResizable(view) {
  apply(Number(recall(WIDTH)));
  for (const side of view.querySelectorAll(":scope > .side")) side.before(grip(side));
}

function grip(side) {
  const limit = (width) => Math.round(Math.max(MIN, Math.min(width, side.parentElement.clientWidth - ROOM)));
  const set = (width) => {
    apply(limit(width));
    el.ariaValueNow = String(limit(width));
  };
  const save = () => remember(WIDTH, Math.round(side.offsetWidth));
  const el = h("div.grip", {
    role: "separator", tabIndex: 0, title: t("resize"), ariaLabel: t("resize"), ariaOrientation: "vertical", ariaValueMin: String(MIN),
    onfocus: () => {
      el.ariaValueNow = String(side.offsetWidth);
      el.ariaValueMax = String(side.parentElement.clientWidth - ROOM);
    },
    onpointerdown: (event) => {
      if (event.button) return;
      event.preventDefault(); // No text gets selected on the way.
      el.setPointerCapture(event.pointerId);
      const edge = side.getBoundingClientRect().right;
      const offset = side.getBoundingClientRect().left - event.clientX;
      el.onpointermove = (move) => set(edge - move.clientX - offset);
      el.onlostpointercapture = () => {
        if (el.onpointermove && moved()) save();
        el.onpointermove = el.onlostpointercapture = null;
      };
      const before = side.offsetWidth;
      const moved = () => side.offsetWidth !== before;
    },
    ondblclick: () => {
      remember(WIDTH, "");
      apply(0);
    },
    onkeydown: (event) => {
      const step = { ArrowLeft: STEP, ArrowRight: -STEP }[event.key];
      if (!step) return;
      event.preventDefault();
      set(side.offsetWidth + step);
      save();
    },
  });
  return el;
}
