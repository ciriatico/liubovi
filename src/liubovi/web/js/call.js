// A voice call over WebRTC: the sound goes straight from the browser to OpenAI and back.
// The server only introduces the two ends, so the API key never gets here.

import { t } from "./i18n.js";
import { transcript } from "./transcript.js";

const CONNECT_MS = 20_000;
const GOODBYE_MS = 5000;
// A forgotten call keeps being charged.
const SILENCE_MS = 120_000;

/**
 * `connect` takes our session description and gives the other one's. `started`, `heard` (the
 * lines still being said), `said` (a line that is over), `level` (how loud the agent is, from
 * 0 to 1) and `ended` (with what went wrong, if anything) tell how it goes.
 */
export function startCall({ connect, started, heard, said, level, ended }) {
  const peer = new RTCPeerConnection();
  const events = peer.createDataChannel("oai-events");
  const player = new Audio();
  const lines = transcript({ changed: heard, finished: said });
  let microphone, meter, silence, failing, goodbye, live = false, over = false, saidGoodbye = false;

  function finish(problem) {
    if (over) return;
    over = true;
    clearTimeout(failing);
    clearTimeout(silence);
    removeEventListener("pagehide", finish);
    meter?.();
    microphone?.getTracks().forEach((track) => track.stop());
    player.srcObject = null;
    peer.close();
    lines.close();
    ended(typeof problem === "string" ? problem : undefined);
  }

  /** The last words are still on their way when we hang up: wait a little for them. */
  function hangUp(reason) {
    if (!live || saidGoodbye || events.readyState !== "open") return finish(reason);
    saidGoodbye = true;
    clearTimeout(silence);
    player.muted = true;
    microphone.getTracks().forEach((track) => track.stop());
    events.send(JSON.stringify({ type: "session.close", event_id: "goodbye" }));
    failing = setTimeout(() => finish(reason), GOODBYE_MS);
    goodbye = reason;
  }

  const stillHere = () => {
    clearTimeout(silence);
    if (!saidGoodbye) silence = setTimeout(() => hangUp(t("callSilent")), SILENCE_MS);
  };

  events.addEventListener("message", ({ data }) => {
    const event = JSON.parse(data);
    switch (event.type) {
      case "session.started":
        live = true;
        clearTimeout(failing);
        stillHere();
        return started();
      case "session.input_transcript.delta":
        stillHere();
        return lines.piece(true, event);
      case "session.output_transcript.delta":
        stillHere();
        return lines.piece(false, event);
      case "session.delegation.created":
        // It is told not to ask for help. If it does, it must not wait for an answer.
        return events.send(JSON.stringify({
          type: "session.thinking.append", event_id: `no-help-${event.delegation.id}`, delegation_id: event.delegation.id,
          content: "Nobody can help with this. Carry on with what you know, and say so if you do not know.",
        }));
      case "session.closed":
        return finish(saidGoodbye ? goodbye : t(event.reason === "expired" ? "callExpired" : "callDropped"));
      case "error":
        console.warn("Call:", event.error);
        if (!live) finish(`${t("callFailed")} ${event.error?.message ?? ""}`);
    }
  });
  events.addEventListener("close", () => finish(saidGoodbye ? goodbye : t("callDropped")));
  peer.addEventListener("connectionstatechange", () => {
    if (peer.connectionState === "failed") finish(t(live ? "callDropped" : "callFailed"));
  });
  peer.addEventListener("track", ({ streams, track }) => {
    player.srcObject = streams[0] ?? new MediaStream([track]);
    player.play().catch(() => {});
    meter = measure(player.srcObject, level);
  });
  addEventListener("pagehide", finish);

  (async () => {
    try {
      microphone = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    } catch {
      return finish(t("micDenied"));
    }
    if (over) return microphone.getTracks().forEach((track) => track.stop());
    try {
      microphone.getTracks().forEach((track) => peer.addTrack(track, microphone));
      await peer.setLocalDescription(await peer.createOffer());
      await gathered(peer);
      if (over) return;
      const answer = await connect(peer.localDescription.sdp);
      if (over) return;
      failing = setTimeout(() => finish(t("callFailed")), CONNECT_MS);
      await peer.setRemoteDescription({ type: "answer", sdp: answer });
    } catch (error) {
      finish(error.message);
    }
  })();

  return {
    hangUp: () => hangUp(),
    mute: (muted) => microphone?.getAudioTracks().forEach((track) => (track.enabled = !muted)),
  };
}

/** The addresses we can be reached at go inside the description, so they come first. */
function gathered(peer) {
  if (peer.iceGatheringState === "complete") return;
  return new Promise((done) => {
    const check = () => peer.iceGatheringState === "complete" && done();
    peer.addEventListener("icegatheringstatechange", check);
    setTimeout(done, 5000);
  });
}

function measure(stream, level) {
  const context = new AudioContext();
  const analyser = context.createAnalyser();
  context.createMediaStreamSource(stream).connect(analyser);
  const samples = new Uint8Array(analyser.fftSize);
  const timer = setInterval(() => {
    analyser.getByteTimeDomainData(samples);
    const loudest = samples.reduce((max, s) => Math.max(max, Math.abs(s - 128)), 0);
    level(Math.min(1, loudest / 64));
  }, 80);
  return () => {
    clearInterval(timer);
    context.close();
  };
}
