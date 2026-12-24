// A headless Chrome, Chromium or Edge, driven over the DevTools protocol. No libraries.
// Used by page.test.mjs and record.mjs. BROWSER_PATH picks the browser.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

export const PAGE = new URL("./index.html", import.meta.url).href;
const { env, platform } = process;
const windows = ["Google/Chrome/Application/chrome", "Chromium/Application/chrome", "Microsoft/Edge/Application/msedge"]
  .flatMap((app) => [env.ProgramFiles, env["ProgramFiles(x86)"], env.LOCALAPPDATA].map((root) => root && join(root, `${app}.exe`)));
const mac = ["Google Chrome", "Chromium", "Microsoft Edge"].map((name) => `/Applications/${name}.app/Contents/MacOS/${name}`);
const linux = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"]
  .flatMap((name) => [`/usr/bin/${name}`, `/snap/bin/${name}`]);
const usual = platform === "win32" ? windows : platform === "darwin" ? mac : linux;
export const browser = [env.BROWSER_PATH, ...usual].find((path) => path && existsSync(path));

let child, socket, profile, session;
let lastId = 0;
const pending = new Map();
export const errors = [];
export const requests = [];
export const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

export function send(method, params = {}) {
  socket.send(JSON.stringify({ id: ++lastId, method, params, sessionId: session }));
  return new Promise((resolve, reject) => pending.set(lastId, { resolve, reject }));
}

function receive({ data }) {
  const { id, result, error, method, params } = JSON.parse(data);
  if (id) {
    const call = pending.get(id);
    pending.delete(id);
    error ? call.reject(new Error(error.message)) : call.resolve(result);
  } else if (method === "Runtime.exceptionThrown") errors.push(params.exceptionDetails.exception?.description);
  else if (method === "Runtime.consoleAPICalled" && ["error", "warning", "assert"].includes(params.type)) {
    errors.push(JSON.stringify(params.args));
  } else if (method === "Log.entryAdded" && ["error", "warning"].includes(params.entry.level)) errors.push(params.entry.text);
  else if (method === "Network.requestWillBeSent") requests.push(params.request.url);
}

export async function open() {
  profile = mkdtempSync(join(tmpdir(), "unroll-page-"));
  const flags = ["--headless=new", "--disable-gpu", "--no-first-run", "--remote-debugging-port=0", `--user-data-dir=${profile}`];
  if (env.CI) flags.push("--no-sandbox");
  child = spawn(browser, [...flags, "about:blank"], { stdio: "ignore" });
  const portFile = join(profile, "DevToolsActivePort");
  let lines = [];
  // Up to a minute: on a fresh computer the first start of a browser can be very slow.
  for (let i = 0; i < 1200 && lines.length < 2; i++) {
    await sleep(50);
    if (existsSync(portFile)) lines = readFileSync(portFile, "utf8").trim().split("\n");
  }
  assert.equal(lines.length, 2, `the browser did not start (exit code ${child.exitCode})`);
  socket = new WebSocket(`ws://127.0.0.1:${lines[0]}${lines[1]}`);
  await new Promise((resolve, reject) => Object.assign(socket, { onopen: resolve, onerror: reject, onmessage: receive }));
  const { targetId } = await send("Target.createTarget", { url: "about:blank" });
  session = (await send("Target.attachToTarget", { targetId, flatten: true })).sessionId;
  for (const domain of ["Runtime", "Log", "Network", "Page"]) await send(`${domain}.enable`);
}

export async function close() {
  const exited = child && child.exitCode === null ? new Promise((done) => child.once("exit", done)) : null;
  if (socket?.readyState === WebSocket.OPEN) {
    session = undefined;
    send("Browser.close").catch(() => {});
  } else child?.kill();
  const timer = setTimeout(() => child?.kill(), 5000);
  await exited;
  clearTimeout(timer);
  socket?.close();
  if (profile) rmSync(profile, { recursive: true, force: true, maxRetries: 20, retryDelay: 100 });
}

/* ---------- what a visitor does and sees ---------- */

export async function run(expression) {
  const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, returnByValue: true });
  if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
  return result.value;
}

export async function until(expression, what = expression) {
  for (const end = Date.now() + 30000; Date.now() < end; await sleep(20)) if (await run(expression)) return;
  assert.fail(`timed out waiting for ${what}`);
}

export async function view(width, { height = 900, motion = "no-preference", scheme = "light" } = {}) {
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: width < 700 });
  const features = [{ name: "prefers-reduced-motion", value: motion }, { name: "prefers-color-scheme", value: scheme }];
  await send("Emulation.setEmulatedMedia", { features });
}

export async function go(hash = "") {
  await send("Page.navigate", { url: "about:blank" });
  await send("Page.navigate", { url: PAGE + hash });
  await until(`location.href.startsWith("file:") && document.readyState === "complete"`);
}

export async function click(selector) {
  const { x, y } = await run(`{ const node = document.querySelector('${selector}'); node.scrollIntoView({ block: "center" });
    const box = node.getBoundingClientRect(); ({ x: box.x + box.width / 2, y: box.y + box.height / 2 }) }`);
  for (const type of ["mousePressed", "mouseReleased"]) {
    await send("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1 });
  }
}

export async function press(key, code) {
  const event = { key, windowsVirtualKeyCode: code };
  await send("Input.dispatchKeyEvent", { ...event, type: "keyDown", text: key === "Enter" ? "\r" : undefined });
  await send("Input.dispatchKeyEvent", { ...event, type: "keyUp" });
}

export async function picture(clip) {
  const part = clip && { clip, captureBeyondViewport: true };
  const { data } = await send("Page.captureScreenshot", { format: "png", optimizeForSpeed: true, ...part });
  return Buffer.from(data, "base64");
}
