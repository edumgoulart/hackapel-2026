// Desenho do sensor (design do time): bola na cor do estado, onda branca, seta da tendência no canto.
import { ESTADO } from "./config.js";

const SETA = {
  sobe: "M8,-3 L8,-23 M0.5,-15.5 L8,-23 L15.5,-15.5",
  desce: "M8,-26 L8,-6 M0.5,-13.5 L8,-6 L15.5,-13.5",
  estavel: "M5,-15 L22,-15",  // traço: variação irrelevante
};
const ONDA = "M-9,1.5 C-6.5,-3.5 -3.5,-3.5 -1,1.5 S4.5,6.5 9,1.5";

// tamanho = diâmetro da bola em px; a seta sai para fora, no canto de cima à direita
export function svgSensor({ estado, tendencia, mede_nivel = true, provisorio = false }, tamanho = 30) {
  const cor = (ESTADO[estado] || ESTADO.sem_dado).cor;
  const seta = SETA[tendencia];
  const traco = (d, branco) => `<path d="${d}" fill="none" stroke="${branco ? "#fff" : "#111"}" stroke-width="${branco ? 7.5 : 3.6}"
    stroke-linecap="${branco ? "round" : "butt"}" stroke-linejoin="miter"/>`;
  return `<svg width="${tamanho}" height="${tamanho}" viewBox="-15 -15 30 30" style="overflow:visible">
    ${provisorio ? `<circle r="18" fill="none" stroke="#333" stroke-width="1.3" stroke-dasharray="3 2.5"/>` : ""}
    <circle r="15" fill="${cor}"/>
    ${mede_nivel ? `<path d="${ONDA}" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/>` : ""}
    ${seta ? `<g>${traco(seta, true)}${traco(seta, false)}</g>` : ""}
  </svg>`;
}

// Seta do vento no rótulo: aponta para onde o vento sopra (o texto diz de onde vem, como no boletim).
export function setaVento(dirGraus, tamanho = 12) {
  if (dirGraus == null) return "";
  return `<svg width="${tamanho}" height="${tamanho}" viewBox="-8 -8 16 16"><g transform="rotate(${(dirGraus + 180) % 360})">
    <polygon points="0,-7.5 6,7 0,3 -6,7" fill="#111"/></g></svg>`;
}

export const setaTexto = { sobe: "↑", desce: "↓", estavel: "—" };
