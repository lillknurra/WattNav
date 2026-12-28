import { copyFile, mkdir, stat } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const source = resolve(root, "test-results/screenshots");
const destination = resolve(root, "docs/images/wattnav-v0.3.5");
const screenshots = [
  "390-light.png", "390-dark.png", "768-light.png", "768-dark.png",
  "1280-light.png", "1280-dark.png", "1920-light.png", "1920-dark.png",
  "states-1280-light.png", "charger-deadline-390.png",
];

await mkdir(destination, { recursive: true });
for (const name of screenshots) {
  const path = resolve(source, name);
  const info = await stat(path);
  if (!info.isFile() || info.size === 0) throw new Error(`Missing rendered screenshot: ${name}`);
  await copyFile(path, resolve(destination, name));
}
console.log(`Updated ${screenshots.length} reviewed full-page screenshot files in docs/images/wattnav-v0.3.5`);
