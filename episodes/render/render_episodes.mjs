#!/usr/bin/env node
/**
 * Deterministic CPU-only studio video renderer for the 3-episode PKE-01 playlist.
 * Uses headless Chromium via native Node v26 WebSocket CDP -> pipes PNG frames into ffmpeg.
 *
 * Modes:
 *   node render_episodes.mjs --preview   -> Render 5 keyframe PNGs per episode into ../qa_frames/
 *   node render_episodes.mjs             -> Render all 3 full 1280x720 30fps H.264/AAC MP4s in parallel
 */

import fs from "fs";
import os from "os";
import path from "path";
import { spawn, spawnSync } from "child_process";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const OUT_DIR = path.resolve(__dirname, "..");
const QA_DIR = path.join(OUT_DIR, "qa_frames");
const FFMPEG = process.env.FFMPEG_BIN || "ffmpeg";
const SCENE_URL = "file://" + path.join(__dirname, "scene_player.html");
const SPEC = JSON.parse(fs.readFileSync(path.join(__dirname, "timeline_spec.json"), "utf8"));
const FPS = 30;

function resolveChrome() {
  if (process.env.CHROME_BIN && fs.existsSync(process.env.CHROME_BIN)) {
    return process.env.CHROME_BIN;
  }
  for (const name of ["chrome-headless-shell", "chromium", "chromium-browser", "google-chrome", "google-chrome-stable"]) {
    const res = spawnSync("which", [name], { encoding: "utf8" });
    if (res.status === 0 && res.stdout.trim()) {
      return res.stdout.trim().split("\n")[0];
    }
  }
  const pwCache = path.join(os.homedir(), ".cache", "ms-playwright");
  if (fs.existsSync(pwCache)) {
    for (const dir of fs.readdirSync(pwCache).sort().reverse()) {
      if (!dir.startsWith("chromium_headless_shell-")) continue;
      for (const sub of ["chrome-headless-shell-linux64/chrome-headless-shell", "chrome-linux/headless_shell"]) {
        const cand = path.join(pwCache, dir, sub);
        if (fs.existsSync(cand)) return cand;
      }
    }
  }
  throw new Error("Headless Chromium not found; set CHROME_BIN or install chromium / playwright chromium_headless_shell.");
}

const PREVIEW_TIMES = {
  ep01: [2.0, 23.0, 36.2, 48.0, 64.2],
  ep02: [2.0, 29.0, 36.5, 49.5, 61.5],
  ep03: [2.0, 19.0, 31.8, 41.0, 55.5]
};

async function launchPage() {
  const chromeBin = resolveChrome();
  const proc = spawn(chromeBin, [
    "--no-sandbox",
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--disable-extensions",
    "--disable-background-networking",
    "--mute-audio",
    "--remote-debugging-port=0",
    "--window-size=1280,720",
    SCENE_URL
  ], { stdio: ["ignore", "pipe", "pipe"] });

  const wsUrl = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Chrome launch timeout")), 15000);
    proc.stderr.on("data", (d) => {
      const m = d.toString().match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (m) { clearTimeout(timer); resolve(m[1]); }
    });
  });

  const port = new URL(wsUrl).port;
  const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
  const pageTarget = targets.find((t) => t.type === "page");
  const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r));

  let id = 1;
  const pending = new Map();
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      pending.get(msg.id)(msg);
      pending.delete(msg.id);
    }
  });

  const send = (method, params = {}) => new Promise((res, rej) => {
    const cur = id++;
    pending.set(cur, (msg) => msg.error ? rej(new Error(msg.error.message)) : res(msg));
    ws.send(JSON.stringify({ id: cur, method, params }));
  });

  await send("Emulation.setDeviceMetricsOverride", {
    width: 1280, height: 720, deviceScaleFactor: 1, mobile: false
  });
  await new Promise((r) => setTimeout(r, 450));
  await send("Runtime.evaluate", {
    expression: `window.loadSpec(${JSON.stringify(SPEC)});`
  });

  return {
    send,
    close() {
      try { ws.close(); } catch {}
      try { proc.kill("SIGTERM"); } catch {}
    }
  };
}

async function renderPreview() {
  fs.mkdirSync(QA_DIR, { recursive: true });
  const page = await launchPage();
  try {
    for (const [epId, times] of Object.entries(PREVIEW_TIMES)) {
      for (let i = 0; i < times.length; i++) {
        const t = times[i];
        await page.send("Runtime.evaluate", { expression: `window.renderAt("${epId}", ${t});` });
        const shot = await page.send("Page.captureScreenshot", { format: "png" });
        const outPath = path.join(QA_DIR, `preview_${epId}_kf${i + 1}_${String(Math.round(t)).padStart(2, "0")}s.png`);
        fs.writeFileSync(outPath, Buffer.from(shot.result.data, "base64"));
        console.log("Preview:", path.basename(outPath));
      }
    }
  } finally {
    page.close();
  }
}

async function renderEpisode(page, epId) {
  const ep = SPEC.episodes[epId];
  const totalFrames = Math.round(ep.duration * FPS);
  const wavPath = path.join(__dirname, `${epId}_audio.wav`);
  const outMp4 = path.join(OUT_DIR, ep.filename);
  const tmpMp4 = path.join(OUT_DIR, `.${ep.filename}.tmp.mp4`);

  const ff = spawn(FFMPEG, [
    "-y",
    "-loglevel", "error",
    "-threads", "2",
    "-f", "image2pipe",
    "-vcodec", "png",
    "-framerate", String(FPS),
    "-i", "-",
    "-i", wavPath,
    "-c:v", "libx264",
    "-threads", "2",
    "-preset", "fast",
    "-crf", "18",
    "-pix_fmt", "yuv420p",
    "-r", String(FPS),
    "-c:a", "aac",
    "-b:a", "192k",
    "-ar", "48000",
    "-movflags", "+faststart",
    "-shortest",
    tmpMp4
  ], { stdio: ["pipe", "inherit", "inherit"] });

  const ffDone = new Promise((resolve, reject) => {
    ff.on("exit", (code) => code === 0 ? resolve() : reject(new Error(`ffmpeg ${epId} exited ${code}`)));
  });

  const t0 = Date.now();
  for (let f = 0; f < totalFrames; f++) {
    const t = f / FPS;
    await page.send("Runtime.evaluate", { expression: `window.renderAt("${epId}", ${t.toFixed(4)});` });
    const shot = await page.send("Page.captureScreenshot", { format: "png" });
    const buf = Buffer.from(shot.result.data, "base64");
    if (!ff.stdin.write(buf)) {
      await new Promise((r) => ff.stdin.once("drain", r));
    }
    if ((f + 1) % 300 === 0 || f + 1 === totalFrames) {
      const elapsed = ((Date.now() - t0) / 1000).toFixed(1);
      console.log(`[${epId}] ${f + 1}/${totalFrames} frames (${elapsed}s)`);
    }
  }
  ff.stdin.end();
  await ffDone;
  fs.renameSync(tmpMp4, outMp4);
  console.log(`[${epId}] DONE -> ${outMp4}`);
}

async function main() {
  const args = process.argv.slice(2);
  if (args.includes("--preview")) {
    await renderPreview();
    return;
  }
  const only = args.filter((a) => !a.startsWith("--"));
  const epIds = only.length ? only : Object.keys(SPEC.episodes);
  // Strictly serialized single Chrome + 2-thread ffmpeg to stay polite on CPU & RAM
  const page = await launchPage();
  try {
    for (const id of epIds) {
      await renderEpisode(page, id);
    }
  } finally {
    page.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
