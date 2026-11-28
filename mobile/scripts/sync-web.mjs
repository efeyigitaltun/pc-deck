import { cp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const scriptDirectory = dirname(fileURLToPath(import.meta.url));
const mobileDirectory = resolve(scriptDirectory, "..");
const projectDirectory = resolve(mobileDirectory, "..");
const webDirectory = resolve(mobileDirectory, "www");

await rm(webDirectory, { recursive: true, force: true });
await mkdir(webDirectory, { recursive: true });
await cp(resolve(projectDirectory, "frontend"), webDirectory, { recursive: true });

const indexPath = resolve(webDirectory, "index.html");
let html = await readFile(indexPath, "utf8");
const appScript = /(<script src="\/app\.js\?v=\d+" defer><\/script>)/;
if (!appScript.test(html)) {
  throw new Error("Could not find the versioned frontend app script in mobile/www/index.html");
}
html = html.replace(appScript, '<script src="/capacitor-bridge.js" defer></script>\n    $1');
await writeFile(indexPath, html, "utf8");

await build({
  entryPoints: [resolve(mobileDirectory, "src", "capacitor-bridge.js")],
  outfile: resolve(webDirectory, "capacitor-bridge.js"),
  bundle: true,
  format: "iife",
  platform: "browser",
  target: "es2020",
  legalComments: "none",
});

console.log("Synced frontend and Capacitor bridge to mobile/www");
