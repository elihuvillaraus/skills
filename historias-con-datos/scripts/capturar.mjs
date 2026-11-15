#!/usr/bin/env node
// Recorre una historia por scroll paso a paso y captura cada estado a viewport real.
// Complementa `ghostex visual check` (que fotografía la página entera de una vez, con un
// viewport tan alto como el documento: las unidades dvh y el scroll no se ven ahí).
//
// Uso: node capturar.mjs <historia.html> [carpeta-salida]
// Salida: <ancho>-<tema>[-rm]-paso-<n>.png y un resumen con errores de consola,
// desbordes horizontales, pasos que no se activaron y texto que no llega a opacidad 1.
import { execSync } from "node:child_process";
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";

const [, , entrada, salida = "capturas"] = process.argv;
if (!entrada) { console.error("Uso: node capturar.mjs <historia.html> [carpeta-salida]"); process.exit(2); }

let pw;
try { pw = await import("playwright"); }
catch { pw = createRequire(join(execSync("npm root -g").toString().trim(), "_"))("playwright"); }
const { chromium } = pw;

const url = pathToFileURL(resolve(entrada)).href;
const out = resolve(salida); mkdirSync(out, { recursive: true });
const casos = [
  { w: 1280, h: 800, tema: "light" }, { w: 1280, h: 800, tema: "dark" },
  { w: 390, h: 844, tema: "light" }, { w: 390, h: 844, tema: "dark" },
  { w: 390, h: 844, tema: "light", rm: true },
];

const browser = await chromium.launch({ channel: "chrome" }).catch(() => chromium.launch());
let fallos = 0;
for (const c of casos) {
  const ctx = await browser.newContext({ viewport: { width: c.w, height: c.h }, colorScheme: c.tema, reducedMotion: c.rm ? "reduce" : "no-preference", deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  const errores = [];
  page.on("console", (m) => m.type() === "error" && errores.push(m.text()));
  page.on("pageerror", (e) => errores.push(String(e)));
  await page.goto(url, { waitUntil: "load" });
  const ids = await page.$$eval(".paso", (ps) => ps.map((p) => p.id));
  const etiqueta = `${c.w}-${c.tema}${c.rm ? "-rm" : ""}`;
  const problemas = [];
  // Modo dirección: todo dentro de la primera pantalla, sin scroll y sin recortes internos.
  const dir = await page.$('[data-modo="direccion"]');
  if (dir) {
    await page.waitForTimeout(c.rm ? 250 : 1100);
    const r = await dir.evaluate((el) => {
      const b = el.getBoundingClientRect();
      const fuera = [...el.querySelectorAll("*")].filter((x) => { const q = x.getBoundingClientRect(); return q.height && (q.bottom > innerHeight + 1 || q.right > innerWidth + 1); });
      return { bajo: Math.round(b.bottom - innerHeight), recorte: el.scrollHeight - el.clientHeight, fuera: fuera.length };
    });
    if (r.bajo > 1 || r.recorte > 1 || r.fuera) problemas.push(`modo dirección no cabe en ${c.w}×${c.h} (sobra ${Math.max(r.bajo, r.recorte)} px, ${r.fuera} elementos fuera)`);
    await page.screenshot({ path: join(out, `${etiqueta}-direccion.png`) });
  }
  for (const [i, id] of ids.entries()) {
    // Coloca el centro de la tarjeta sobre la línea de activación de la plantilla
    // (50 % en escritorio, 75 % en móvil ≤ 860 px), que es donde la lee una persona.
    await page.$eval(`#${id} .tarjeta`, (t) => {
      const linea = innerWidth <= 860 ? 0.75 : 0.5, r = t.getBoundingClientRect();
      scrollBy({ top: r.top + r.height / 2 - innerHeight * linea, behavior: "instant" });
    });
    await page.waitForTimeout(c.rm ? 250 : 1100); // 650 ms de transición + conteo de 700 ms
    const r = await page.evaluate((id) => {
      const sec = document.getElementById(id), t = sec.querySelector(".tarjeta");
      return { activo: sec.classList.contains("activo"), opacidad: +getComputedStyle(t).opacity,
        desborde: document.documentElement.scrollWidth - innerWidth };
    }, id);
    if (!r.activo) problemas.push(`${id} no se activó`);
    if (r.opacidad < 0.99) problemas.push(`${id} opacidad ${r.opacidad}`);
    if (r.desborde > 0) problemas.push(`${id} desborda ${r.desborde}px en horizontal`);
    await page.screenshot({ path: join(out, `${etiqueta}-paso-${i + 1}.png`) });
  }
  if (errores.length) problemas.push(...errores.map((e) => `consola: ${e}`));
  fallos += problemas.length;
  console.log(`${etiqueta}: ${ids.length} pasos · ${problemas.length ? problemas.join(" | ") : "sin problemas"}`);
  await ctx.close();
}
await browser.close();
console.log(`Capturas en ${out}`);
process.exit(fallos ? 1 : 0);
