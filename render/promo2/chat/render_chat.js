// Renders promo2 clip greet_chat: greet_chat.html at 1920x1080, 30 fps, frame by frame
// (render(t) sets the page for time t), piped into ffmpeg.
//     node render_chat.js <out.mp4> [compact]   (compact: the split-screen window, 1100x500 at 410,90)
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const path = require("path");

(async () => {
  const out = process.argv[2];
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 },
                                      deviceScaleFactor: Number(process.env.REC_SCALE || 1) });   // 2: a 3840x2160 clip
  await page.goto("file://" + path.join(__dirname, "greet_chat.html") + (process.argv[3] === "compact" ? "?compact" : ""));
  await page.evaluate(() => document.fonts.ready);
  const total = await page.evaluate(() => window.SEG * window.N);
  const ff = spawn("ffmpeg", ["-v", "error", "-y", "-f", "image2pipe", "-framerate", "30", "-i", "-",
                              "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", out], { stdio: ["pipe", "inherit", "inherit"] });
  const n = Math.round(total * 30);
  for (let i = 0; i < n; i++) {
    await page.evaluate(t => render(t), i / 30);
    const png = await page.screenshot({ type: "png" });
    if (!ff.stdin.write(png)) await new Promise(r => ff.stdin.once("drain", r));
  }
  ff.stdin.end();
  await new Promise(r => ff.on("close", r));
  await browser.close();
  console.log(out, n, "frames");
})();
