// node render.js en|de [name]        -> out/reel_<lang>.mp4
// node render.js en --stills 4,45,55 -> out/still_<t>.png
const puppeteer = require("puppeteer-core");
const { spawn } = require("child_process");
const path = require("path");
const FPS = 30;
const fs = require("fs");
// your own screenshot wins over the generated picture of the email
const email = ["assets/email.png", "assets/email.jpg"].find(f => fs.existsSync(require("path").join(__dirname, f))) || "assets/email_preview.png";
const [lang = "en", ...rest] = process.argv.slice(2);
const stills = rest[0] === "--stills" ? rest[1].split(",").map(Number) : null;
const name = stills ? "" : rest[0] || "";

(async () => {
  const browser = await puppeteer.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
  const page = await browser.newPage();
  await page.setViewport({ width: 1080, height: 1920 });
  await page.goto("file://" + path.join(__dirname, "reel.html") + `?lang=${lang}&name=${encodeURIComponent(name)}&email=${email}`);
  const DUR = await page.evaluate(() => window.DUR);
  if (stills) {
    for (const t of stills) { await page.evaluate(t => render(t), t); await page.screenshot({ path: `out/still_${lang}_${t}.png` }); }
  } else {
    const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(FPS), "-i", "-",
      "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", `out/reel_${lang}.mp4`], { stdio: ["pipe", "inherit", "inherit"] });
    for (let i = 0; i < Math.round(DUR * FPS); i++) {
      await page.evaluate(t => render(t), i / FPS);
      const frame = await page.screenshot({ type: "jpeg", quality: 92 });
      if (!ff.stdin.write(frame)) await new Promise(r => ff.stdin.once("drain", r));
    }
    ff.stdin.end();
    await new Promise(r => ff.on("close", r));
    console.log("done", lang);
  }
  await browser.close();
})();
