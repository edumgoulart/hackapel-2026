// Renderiza alguns quadros do vídeo como PNG, para conferir sem abrir o Studio.
// Uso: node scripts/quadros.mjs 30 150 450   (ou sem números: um quadro a cada 3 s)
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import path from "node:path";
import fs from "node:fs";

const raiz = path.resolve(import.meta.dirname, "..");
const saida = path.join(raiz, "out", "quadros");
fs.mkdirSync(saida, { recursive: true });

const serveUrl = await bundle({ entryPoint: path.join(raiz, "src", "index.ts") });
const comp = await selectComposition({ serveUrl, id: "ArroioPelotas" });
const pedidos = process.argv.slice(2).map(Number);
const quadros = pedidos.length ? pedidos : Array.from({ length: Math.ceil(comp.durationInFrames / 90) }, (_, i) => i * 90);
for (const f of quadros) {
  const arq = path.join(saida, `q${String(f).padStart(4, "0")}.png`);
  await renderStill({ composition: comp, serveUrl, output: arq, frame: f });
  console.log(arq);
}
