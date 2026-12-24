import { toast } from "./dom.js";
import { languageName, t } from "./i18n.js";

let player;

export function playUrl(url) {
  player?.pause();
  speechSynthesis?.cancel();
  player = new Audio(url);
  return player.play();
}

/** Voices load late in some browsers: wait for them once. */
async function voices() {
  const now = speechSynthesis.getVoices();
  if (now.length) return now;
  await new Promise((done) => {
    speechSynthesis.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, 1000);
  });
  return speechSynthesis.getVoices();
}

export async function speak(text, language) {
  player?.pause();
  const prefix = language.split("-")[0];
  const known = "speechSynthesis" in window ? await voices() : [];
  const voice = known.find((v) => v.lang.replace("_", "-") === language) ?? known.find((v) => v.lang.startsWith(prefix));
  if (!voice) return toast(t("noVoice", languageName(language)));
  speechSynthesis.cancel();
  const line = new SpeechSynthesisUtterance(text);
  line.voice = voice;
  line.lang = voice.lang;
  line.rate = 0.95;
  speechSynthesis.speak(line);
}

/** Starts recording. Returns a function that stops and gives the audio. */
export async function record() {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const recorder = new MediaRecorder(stream);
  const chunks = [];
  recorder.addEventListener("dataavailable", (e) => chunks.push(e.data));
  recorder.start();
  return () =>
    new Promise((done) => {
      recorder.addEventListener("stop", () => {
        stream.getTracks().forEach((track) => track.stop());
        done(new Blob(chunks, { type: recorder.mimeType }));
      });
      recorder.stop();
    });
}
