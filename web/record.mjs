// Plays the story of the page in a headless browser and writes demo.gif.
// Run with: node web/record.mjs   (PYTHON picks a Python that has Pillow)
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { click, close, errors, open, PAGE, picture, run, send, until, view } from "./browser.mjs";

const OUT = fileURLToPath(new URL("./demo.gif", import.meta.url));
// Identical frames become one longer frame; all frames share one palette of 64 colours.
const BUILD = `
import sys
from pathlib import Path
from PIL import Image, ImageChops
folder, out = Path(sys.argv[1]), sys.argv[2]
frames, times = [], []
for line in (folder / "times.txt").read_text().split():
    name, time = line.split(":")
    frame = Image.open(folder / name).convert("RGB")
    if frames and ImageChops.difference(frame, frames[-1]).getbbox() is None:
        continue
    frames.append(frame)
    times.append(int(time))
times.append(int(sys.argv[3]))
sample = Image.new("RGB", (frames[0].width, frames[0].height * 3 + 300))
for row, frame in enumerate((frames[0], frames[len(frames) // 2], frames[-1])):
    sample.paste(frame, (0, row * frame.height))
# Thin orange lines cover few pixels: give the signal colours enough weight in the palette.
for column, colour in enumerate(("#f47230", "#fbb315", "#0aac23", "#191919")):
    sample.paste(colour, (column * 180, frames[0].height * 3, column * 180 + 180, sample.height))
palette = sample.quantize(64, method=Image.Quantize.MEDIANCUT)
small = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
durations = [max(20, b - a) for a, b in zip(times, times[1:])]
small[0].save(out, save_all=True, append_images=small[1:], duration=durations, loop=0, optimize=True)
print(len(small), "frames,", sum(durations) / 1000, "seconds")
`;

const WON = `document.querySelector("#tried td.winner") !== null`;
const folder = mkdtempSync(join(tmpdir(), "unroll-frames-"));
const times = [];
let clip, start;

async function frame() {
  const time = Date.now() - start;
  const name = `${String(times.length).padStart(4, "0")}.png`;
  writeFileSync(join(folder, name), await picture(clip));
  times.push(`${name}:${time}`);
}

/* Takes pictures for this many milliseconds, about ten a second. */
async function film(milliseconds, stop = "") {
  for (const end = Date.now() + milliseconds; Date.now() < end; ) {
    const next = Date.now() + 100;
    await frame();
    if (stop && (await run(stop))) return;
    await new Promise((done) => setTimeout(done, Math.max(0, next - Date.now())));
  }
}

try {
  await open();
  await view(860, { height: 1100 });
  await send("Page.navigate", { url: PAGE });
  await until(`document.getElementById("lamp")?.textContent.length > 0`);
  // The animation is small, so it leaves out the small notes under the pictures.
  await run(`document.querySelectorAll("figcaption .small").forEach((note) => (note.style.visibility = "hidden"))`);
  // From the buttons to the last line under a picture. Longer texts need more lines, so the
  // story is played once before, to see how much room it takes.
  const edge = (side, selectors) => run(`${JSON.stringify(selectors)}.map((s) =>
    document.querySelector(s).getBoundingClientRect().${side} + scrollY)`);
  const lowest = async () => Math.max(...(await edge("bottom", ["#error-line", "#graph-line"])));
  const bottoms = [await lowest()];
  await click("#add");
  bottoms.push(await lowest());
  await click("#repair");
  await until(WON, "the end of the repair");
  bottoms.push(await lowest());
  const y = Math.floor((await edge("top", [".actions"]))[0]) - 8;
  clip = { x: 0, y, width: 860, height: Math.ceil(Math.max(...bottoms)) + 8 - y, scale: 1 };
  await click("#again");
  // A touch stops the slow turning: a still picture keeps the file small.
  await click("#space");
  start = Date.now();
  await film(3200);
  await click("#add");
  await film(3300);
  await click("#repair");
  await film(8000, WON);
  await film(3200);
  if (errors.length) throw new Error(errors.join("\n"));
  writeFileSync(join(folder, "times.txt"), times.join("\n"));
  const built = spawnSync(process.env.PYTHON ?? "python", ["-c", BUILD, folder, OUT, String(Date.now() - start)], { encoding: "utf8" });
  if (built.status !== 0) throw new Error(built.stderr || String(built.error));
  console.log(`${built.stdout.trim()}, ${clip.width} x ${clip.height}, ${statSync(OUT).size} bytes`);
} finally {
  await close();
  rmSync(folder, { recursive: true, force: true });
}
