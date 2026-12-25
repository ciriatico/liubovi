// Both sides can talk at once, and the transcript comes in pieces that do not say where a
// sentence ends. This turns the pieces into lines of a chat, in the order they were started.

const PAUSE_MS = 1200; // In the call: a pause that the other one filled ends the line.
const QUIET_MS = 2000; // On the clock: how long to wait for late pieces of a line.

export function transcript({ changed, finished }) {
  let lines = []; // { mine, text, start, end, heard, closed }, by when they started.

  const lastSaid = new Map(); // Whose -> when, in the call, their last piece ended.
  const answered = (line) => (lastSaid.get(!line.mine) ?? 0) > line.end;

  function piece(mine, { delta, start_ms: start, end_ms: end }) {
    let line = lines.findLast((l) => l.mine === mine && !l.closed);
    if (line && start - line.end > PAUSE_MS && answered(line)) {
      line.closed = true;
      line = null;
    }
    if (!line) {
      line = { mine, text: "", start, end };
      lines.push(line);
      lines.sort((a, b) => a.start - b.start);
    }
    line.text += delta;
    line.end = Math.max(line.end, end);
    line.heard = Date.now();
    lastSaid.set(mine, line.end);
    flush();
  }

  /** Gives out what is over. A line waits for the ones that started before it. */
  function flush() {
    for (const line of lines) line.closed ||= Date.now() - line.heard > QUIET_MS && answered(line);
    const open = lines.findIndex((l) => !l.closed);
    const done = lines.splice(0, open < 0 ? lines.length : open);
    changed(lines);
    for (const line of done) if (line.text.trim()) finished({ mine: line.mine, text: line.text.trim() });
  }

  const timer = setInterval(flush, 500);
  return {
    piece,
    close() {
      clearInterval(timer);
      for (const line of lines) line.closed = true;
      flush();
    },
  };
}
