// Gráfico de linha (SVG) do tamanho do cartão, com cruz e dica ao passar o mouse. Um eixo só; grade discreta.
// Desenha na largura real do elemento (1 px = 1 px): texto não cresce quando o cartão é largo.
import { esc } from "../util.js";

function passos(min, max, n = 4) {
  const bruto = (max - min) / n || 1, mag = 10 ** Math.floor(Math.log10(bruto));
  const p = [1, 2, 2.5, 5, 10].map(k => k * mag).find(k => k >= bruto);
  const out = [];
  for (let v = Math.ceil(min / p) * p; v <= max + 1e-9; v += p) out.push(+v.toFixed(6));
  return out;
}

// pontos: [{x, y}] em ordem de x. marcas: linhas verticais [{x, rotulo, cor}]; linhasH: horizontais [{y, rotulo, cor}]
// previsao: segunda série, tracejada (continua a primeira). corDe(p, anterior): cor de cada trecho da linha.
// faixas: trechos de x sombreados com rótulo [{x0, x1, rotulo}] (ex.: onde o modelo não é confiável)
export function grafico(el, { pontos, cor = "#1d2329", yZero = false, fmtX, fmtY, ticksX, marcas = [], linhasH = [], faixas = [],
                              previsao = [], corPrevisao = cor, dica, area = false, altura = 150, corDe = null, pontoFinal = false }) {
  if (!pontos.length) { el.innerHTML = `<p class="sem">Sem dados.</p>`; return; }
  el.innerHTML = "";
  const W = Math.max(240, Math.round(el.clientWidth || 340)), H = altura, M = { e: 40, d: 12, t: 14, b: 24 };
  const todos = [...pontos, ...previsao];
  const xs = todos.map(p => p.x), ys = [...todos.map(p => p.y), ...linhasH.map(l => l.y)].filter(v => v != null);
  const x0 = Math.min(...xs, ...marcas.map(m => m.x)), x1 = Math.max(...xs, ...marcas.map(m => m.x));
  let y0 = yZero ? 0 : Math.min(...ys), y1 = Math.max(...ys);
  if (y1 - y0 < 1e-6) { y1 += 1; if (!yZero) y0 -= 1; }
  const folga = (y1 - y0) * .08; y1 += folga; if (!yZero) y0 -= folga;
  const sx = x => M.e + (x - x0) / ((x1 - x0) || 1) * (W - M.e - M.d);
  const sy = y => H - M.b - (y - y0) / (y1 - y0) * (H - M.t - M.b);
  const ty = passos(y0, y1), tx = ticksX ? ticksX(x0, x1) : passos(x0, x1, Math.max(3, Math.round(W / 110)));
  const caminho = ps => ps.filter(p => p.y != null).map((p, i) => `${i ? "L" : "M"}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join("");
  const seg = caminho(pontos);
  const base = sy(yZero ? 0 : y0);
  // linha em trechos de cor (ex.: normal / subindo / alagado); sem corDe, uma cor só
  let linha = `<path d="${seg}" fill="none" stroke="${cor}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>`;
  if (corDe) {
    const v = pontos.filter(p => p.y != null);
    linha = v.slice(1).map((p, i) => `<line x1="${sx(v[i].x).toFixed(1)}" y1="${sy(v[i].y).toFixed(1)}" x2="${sx(p.x).toFixed(1)}"
      y2="${sy(p.y).toFixed(1)}" stroke="${corDe(p, v[i])}" stroke-width="2.6" stroke-linecap="round"/>`).join("");
  }
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img">
    <defs><pattern id="listras" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="6" height="6" fill="#f4f5f6"/><line x1="0" y1="0" x2="0" y2="6" stroke="#dfe2e5" stroke-width="2"/></pattern></defs>
    ${faixas.map(f => `<rect x="${sx(f.x0)}" y="${M.t}" width="${Math.max(sx(f.x1) - sx(f.x0), 0)}" height="${H - M.t - M.b}" fill="url(#listras)"/>
      <text class="eixo" x="${(sx(f.x0) + sx(f.x1)) / 2}" y="${(M.t + H - M.b) / 2 + 4}" text-anchor="middle">${esc(f.rotulo)}</text>`).join("")}
    ${ty.map(v => `<line x1="${M.e}" x2="${W - M.d}" y1="${sy(v)}" y2="${sy(v)}" stroke="#eceef0"/>
      <text class="eixo" x="${M.e - 6}" y="${sy(v) + 3.5}" text-anchor="end">${fmtY(v)}</text>`).join("")}
    ${tx.map(v => `<text class="eixo" x="${sx(v)}" y="${H - 6}" text-anchor="middle">${fmtX(v)}</text>`).join("")}
    ${area ? `<path d="${seg}L${sx(pontos.at(-1).x)},${base}L${sx(pontos[0].x)},${base}Z" fill="${cor}" opacity=".08"/>` : ""}
    ${linhasH.map(l => `<line x1="${M.e}" x2="${W - M.d}" y1="${sy(l.y)}" y2="${sy(l.y)}" stroke="${l.cor}" stroke-width="1.4" stroke-dasharray="5 3"/>
      <text class="rot" x="${M.e + 4}" y="${sy(l.y) - 4}" style="fill:${l.cor}">${esc(l.rotulo)}</text>`).join("")}
    ${linha}
    ${previsao.length ? `<path d="${caminho(previsao)}" fill="none" stroke="${corPrevisao}" stroke-width="2.2" stroke-dasharray="4 3" stroke-linecap="round"/>` : ""}
    ${marcas.map((m, i) => `<line x1="${sx(m.x)}" x2="${sx(m.x)}" y1="${M.t - 4}" y2="${H - M.b}" stroke="${m.cor}" stroke-width="1.4" ${m.tracejada ? 'stroke-dasharray="4 3"' : ""}/>
      <text class="rot" x="${sx(m.x) + (m.esq ? -4 : 4)}" y="${M.t + 2 + i * 13}" text-anchor="${m.esq ? "end" : "start"}" style="fill:${m.cor}">${esc(m.rotulo)}</text>`).join("")}
    ${pontos.at(-1)?.y != null && corDe && pontoFinal ? `<circle cx="${sx(pontos.at(-1).x)}" cy="${sy(pontos.at(-1).y)}" r="5" fill="${corDe(pontos.at(-1), pontos.at(-2) || pontos.at(-1))}" stroke="#fff" stroke-width="2"/>` : ""}
    <line class="cruz" y1="${M.t}" y2="${H - M.b}" stroke="#8a929a" stroke-width="1" visibility="hidden"/>
    <circle class="ponto" r="4" fill="${cor}" stroke="#fff" stroke-width="2" visibility="hidden"/>
    <rect class="alvo" x="${M.e}" y="0" width="${W - M.e - M.d}" height="${H - M.b}"/>
  </svg><div class="dica-graf"></div>`;
  const svg = el.querySelector("svg"), cruz = svg.querySelector(".cruz"), pt = svg.querySelector(".ponto"), d = el.querySelector(".dica-graf");
  const validos = todos.filter(p => p.y != null);
  const mostrar = ev => {
    const r = svg.getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * W;
    const p = validos.reduce((a, b) => Math.abs(sx(b.x) - px) < Math.abs(sx(a.x) - px) ? b : a);
    cruz.setAttribute("x1", sx(p.x)); cruz.setAttribute("x2", sx(p.x));
    pt.setAttribute("cx", sx(p.x)); pt.setAttribute("cy", sy(p.y));
    cruz.setAttribute("visibility", "visible"); pt.setAttribute("visibility", "visible");
    d.innerHTML = dica(p); d.style.display = "block";
    d.style.left = `${sx(p.x) / W * r.width}px`; d.style.top = `${sy(p.y) / H * r.height}px`;
  };
  const esconder = () => { cruz.setAttribute("visibility", "hidden"); pt.setAttribute("visibility", "hidden"); d.style.display = "none"; };
  const alvo = svg.querySelector(".alvo");
  alvo.addEventListener("pointermove", mostrar);
  alvo.addEventListener("pointerdown", mostrar);
  alvo.addEventListener("pointerleave", esconder);
}

// Curvinha do cartão de tempo: linha fina, grade leve, valores mín/máx à direita, marca de "agora".
export function faisca(el, { valores, agoraI, fmt = v => v, cor = "#3d3fb8", min, max }) {
  el.innerHTML = "";  // mede o espaço livre, não o desenho anterior
  const W = Math.max(120, Math.round(el.clientWidth || 140)), H = Math.max(70, Math.round(el.clientHeight || 90));
  const v = valores.map(x => x ?? null), ok = v.filter(x => x != null);
  if (!ok.length) { el.innerHTML = ""; return; }
  let a = min ?? Math.min(...ok), b = max ?? Math.max(...ok);
  if (b - a < 1e-6) { a -= 1; b += 1; }
  const D = 30, T = 6, B = 14, sx = i => (i / Math.max(v.length - 1, 1)) * (W - D - 2) + 1, sy = y => T + (1 - (y - a) / (b - a)) * (H - T - B);
  const d = v.map((y, i) => y == null ? "" : `${i && v[i - 1] != null ? "L" : "M"}${sx(i).toFixed(1)},${sy(y).toFixed(1)}`).join("");
  const grade = [0, .25, .5, .75, 1].map(f => `<line x1="${sx(f * (v.length - 1))}" x2="${sx(f * (v.length - 1))}" y1="${T}" y2="${H - B}" stroke="#eef0f2"/>`).join("")
    + [0, .5, 1].map(f => `<line x1="1" x2="${W - D}" y1="${T + f * (H - T - B)}" y2="${T + f * (H - T - B)}" stroke="#eef0f2"/>`).join("");
  const rot = [0, 6, 12, 18].map(hh => `<text x="${sx(hh * (v.length - 1) / 23)}" y="${H - 2}" text-anchor="middle">${hh}</text>`).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">${grade}
    <text x="${W - D + 4}" y="${T + 7}">${fmt(b)}</text><text x="${W - D + 4}" y="${H - B}">${fmt(a)}</text>${rot}
    <path d="${d}" fill="none" stroke="${cor}" stroke-width="1.6" stroke-linejoin="round"/>
    ${agoraI != null && v[agoraI] != null ? `<circle cx="${sx(agoraI)}" cy="${sy(v[agoraI])}" r="3.5" fill="${cor}" stroke="#fff" stroke-width="1.5"/>` : ""}</svg>`;
}
