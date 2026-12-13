// Dados do mapa, gerados por scripts/preparar_dados.py (metros, origem no canto de cima à esquerda do "mundo").
import bruto from "./dados/mapa.json";

type Sensor = { x: number; y: number; s: number; z: number; nome: string; fonte: string };
type Mapa = {
  mundo: { w: number; h: number };
  agua: string;
  cidade: string;
  bairros: string;
  municipio: string;
  brs: string[];
  avenidas: string[];
  ruas: string;
  rios: { d: string; grosso: boolean }[];
  canais: string;
  arroio: { x: number[]; y: number[]; s: number[]; z: number[] };
  sensores: { montante: Sensor; jusante: Sensor };
  manchas: Record<string, string>;
  casas: Record<string, number>;
  evento: { data: string; fonte: string; hora: number[]; chuva_mm: number[]; subida_m: (number | null)[] };
  lugares: { nome: string; tipo: string; x: number; y: number }[];
};

export const M = bruto as unknown as Mapa;

// camadas juntadas num caminho só (menos nós no SVG)
export const RIOS_GROSSOS = M.rios.filter((r) => r.grosso).map((r) => r.d).join("");
export const RIOS_FINOS = M.rios.filter((r) => !r.grosso).map((r) => r.d).join("");
export const BRS = M.brs.join("");
export const AVENIDAS = M.avenidas.join("");

export const NIVEIS_MANCHA = Object.keys(M.manchas).map(Number).sort((a, b) => a - b);

// ---------- o arroio como linha com distância ao longo dele ----------
const A = M.arroio;
export const RIO_L = A.s[A.s.length - 1];

// pontos a cada 100 m para a fita do rio (largura varia com a cheia)
const PASSO = 2;
export const FITA = (() => {
  const idx: number[] = [];
  for (let i = 0; i < A.x.length; i += PASSO) idx.push(i);
  if (idx[idx.length - 1] !== A.x.length - 1) idx.push(A.x.length - 1);
  const x = idx.map((i) => A.x[i]);
  const y = idx.map((i) => A.y[i]);
  const s = idx.map((i) => A.s[i]);
  // normal suavizada (média das tangentes num trecho de ~600 m)
  const nx: number[] = [];
  const ny: number[] = [];
  const K = 3;
  for (let i = 0; i < x.length; i++) {
    const a = Math.max(0, i - K);
    const b = Math.min(x.length - 1, i + K);
    const tx = x[b] - x[a];
    const ty = y[b] - y[a];
    const n = Math.hypot(tx, ty) || 1;
    nx.push(-ty / n);
    ny.push(tx / n);
  }
  return { x, y, s, nx, ny };
})();

export const RIO_D = (() => {
  let d = `M${A.x[0]} ${A.y[0]}`;
  for (let i = 1; i < A.x.length; i++) d += ` L${A.x[i]} ${A.y[i]}`;
  return d;
})();

// ponto e direção do rio na distância s (m da nascente)
export function noRio(s: number) {
  const passo = A.s[1] - A.s[0];
  const f = Math.max(0, Math.min(A.x.length - 1.001, s / passo));
  const i = Math.floor(f);
  const t = f - i;
  const x = A.x[i] + (A.x[i + 1] - A.x[i]) * t;
  const y = A.y[i] + (A.y[i + 1] - A.y[i]) * t;
  const a = Math.max(0, i - 2);
  const b = Math.min(A.x.length - 1, i + 3);
  return { x, y, ang: Math.atan2(A.y[b] - A.y[a], A.x[b] - A.x[a]), z: A.z[i] + (A.z[i + 1] - A.z[i]) * t };
}

// ---------- 16/08/2026 na estação da zona rural ----------
const E = M.evento;
// subida (m acima do normal) na hora h; antes da série, 0; depois do último dado, o último dado
const SERIE = E.subida_m.flatMap((x, i) => (x == null ? [] : [{ h: E.hora[i], v: Math.max(0, x) }]));
const SH = SERIE.map((x) => x.h);
const SV = SERIE.map((x) => x.v);
const PASSO_SERIE = SH[1] - SH[0];
export function subidaReal(h: number) {
  if (h <= SH[0]) return 0;
  if (h >= SH[SH.length - 1]) return SV[SV.length - 1];
  const i = Math.min(SH.length - 2, Math.floor((h - SH[0]) / PASSO_SERIE));
  const t = (h - SH[i]) / (SH[i + 1] - SH[i]);
  return SV[i] + (SV[i + 1] - SV[i]) * t;
}
export const SUBIDA_MAX = Math.max(...E.subida_m.map((x) => x ?? 0));
export const HORA_ULTIMO_DADO = (() => {
  let h = 0;
  E.subida_m.forEach((x, i) => {
    if (x != null) h = E.hora[i];
  });
  return h;
})();

// chuva acumulada desde as 06:00 até h
export function chuvaAte(h: number) {
  let soma = 0;
  for (let i = 0; i < E.hora.length; i++) {
    if (E.hora[i] <= h) soma += E.chuva_mm[i];
  }
  return soma;
}
// chuva da última hora (para a intensidade da animação)
export function chuvaUltimaHora(h: number) {
  return chuvaAte(h) - chuvaAte(h - 1);
}
// primeira hora em que a estação já subiu 10 cm
export const HORA_COMECA_SUBIR = (() => {
  for (let h = 6; h < 12; h += 1 / 60) if (subidaReal(h) >= 0.1) return h;
  return 7.5;
})();
// primeira leitura acima do normal (para "subiu X m desde as HH:MM")
export const HORA_SAI_DO_NORMAL = (() => {
  for (let i = 0; i < SV.length; i++) if (SV[i] >= 0.015) return SH[i];
  return 7.33;
})();
