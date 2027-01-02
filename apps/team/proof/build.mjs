/** proof/ -> one single file that can be opened on a phone. node proof/build.mjs <out.html> */
import { build } from "vite"; import { readFileSync, writeFileSync } from "node:fs"; import { dirname, join } from "node:path"; import { fileURLToPath } from "node:url";
const here = dirname(fileURLToPath(import.meta.url)), data = (f, t) => `data:${t};base64,${readFileSync(join(here, f)).toString("base64")}`;
const r = await build({ root: here, configFile: false, logLevel: "warn", build: { write: false, target: "es2022", assetsInlineLimit: 1e7, rolldownOptions: { input: join(here, "main.ts") } } });
const js = (Array.isArray(r) ? r[0] : r).output.find((f) => f.type === "chunk").code;
const html = readFileSync(join(here, "index.html"), "utf8").replace("BIG", data("big.webp", "image/webp")).replace("LITTLE", data("car.webp", "image/webp"))
  .replace('<script type="module" src="./main.ts"></script>', () => `<script type="module">${js.replaceAll("</script", "<\\/script")}</script>`).replace("<style>", () => `<style>@font-face{font-family:"Mona Sans Variable";src:url(${data("../node_modules/@fontsource-variable/mona-sans/files/mona-sans-latin-wght-normal.woff2", "font/woff2")}) format("woff2");font-weight:200 900}`);
writeFileSync(process.argv[2], html); console.log(process.argv[2], Math.round(html.length / 1024), "kB");
