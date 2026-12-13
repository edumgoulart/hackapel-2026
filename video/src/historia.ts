// O roteiro: relógio, quanto o arroio subiu em cada ponto, estado dos sensores e câmera.
// Tudo é função do segundo do vídeo; os componentes só desenham.
import { Easing, interpolate } from "remotion";
import { HORA_COMECA_SUBIR, M, noRio, subidaReal, SUBIDA_MAX } from "./dados";
import type { Estado } from "./tema";

export type Props = {
  horasAteCidade: number; // quanto a cheia leva da estação da zona rural até a ponte da Adolfo Fetter
  nivelPrevistoCidade: number; // subida prevista na cidade (m), um dos níveis da mancha (0,5 a 3,0)
};

export const DURACAO_S = 38;

// marcos do vídeo (s)
export const T = {
  rio: [0.3, 3.3] as const, // o arroio se desenha da nascente à foz
  fluxo: 2.4, // a água começa a correr
  perfil: 3.6, // cartão com a altitude do leito
  sensorCima: 6.8,
  sensorBaixo: 7.4,
  painel: 8.2,
  perfilSai: 22.2,
  mensagem: 31.5,
};

export const SUP = M.sensores.montante;
export const SDOWN = M.sensores.jusante;
const LIM_ATENCAO = 0.5;
const LIM_PERIGO = 1.2;
const LIM_AVISO_CIDADE = 0.8; // com a estação de cima 80 cm acima do normal, a cidade já recebe o aviso
const NIVEL_NORMAL_CIDADE = 0; // subida acima do normal, como no modelo de canal da plataforma

const suave = Easing.inOut(Easing.cubic);
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export function horaChega(p: Props) {
  return HORA_COMECA_SUBIR + p.horasAteCidade;
}

// segundo do vídeo -> hora do dia
export function relogio(seg: number, p: Props) {
  const hc = horaChega(p);
  return interpolate(seg, [0, 8.2, 10.5, 14.5, 21.5, 28.5, 34.5, DURACAO_S], [6.0, 6.6, 6.92, 7.8, 11.67, hc, hc + 4.2, hc + 5], clamp);
}

// primeira hora em que a estação passou do limite
function horaEm(lim: number) {
  for (let h = 6; h < 12; h += 1 / 120) if (subidaReal(h) >= lim) return h;
  return 12;
}
export const HORA_AVISO_CIDADE = horaEm(LIM_AVISO_CIDADE);
export const HORA_ATENCAO_CIMA = horaEm(LIM_ATENCAO);
export const HORA_PERIGO_CIMA = horaEm(LIM_PERIGO);

export function antecedencia(p: Props) {
  return horaChega(p) - HORA_AVISO_CIDADE;
}

// a cheia desce o arroio como a curva da estação, atrasada pelo caminho (velocidade constante)
function velocidade(p: Props) {
  return (SDOWN.s - SUP.s) / p.horasAteCidade; // m por hora
}

// subida (m) no ponto s do arroio na hora h
export function subidaEm(s: number, h: number, p: Props) {
  // abaixo da estação a cheia desce com o atraso do caminho; acima, a chuva cai junto e a cabeceira (mais
  // íngreme) responde só um pouco antes da estação
  const atraso = s >= SUP.s ? (s - SUP.s) / velocidade(p) : -Math.min(1.2, (SUP.s - s) / (3 * velocidade(p)));
  const r = subidaReal(h - atraso);
  let fator;
  if (s <= SUP.s) {
    fator = interpolate(s, [4000, 34000], [0, 1], { ...clamp, easing: suave }); // cabeceira: canal pequeno
  } else {
    fator = interpolate(s, [SUP.s, SDOWN.s], [1, 0.85], clamp);
  }
  return r * fator;
}

export function nivelCidade(h: number, p: Props) {
  const r = subidaReal(h - p.horasAteCidade);
  return NIVEL_NORMAL_CIDADE + (r / SUBIDA_MAX) * (p.nivelPrevistoCidade - NIVEL_NORMAL_CIDADE);
}

export function estadoCima(h: number): Estado {
  const r = subidaReal(h);
  return r >= LIM_PERIGO ? "perigo" : r >= LIM_ATENCAO ? "atencao" : "normal";
}
export function estadoBaixo(h: number): Estado {
  return h >= HORA_AVISO_CIDADE ? "perigo" : "normal";
}

// onde está a frente da cheia (primeiros 10 cm) na hora h
export function frente(h: number, p: Props) {
  return SUP.s + (h - HORA_COMECA_SUBIR) * velocidade(p);
}

// ---------- câmera (centro e largura em metros do mapa) ----------
export type Camera = { cx: number; cy: number; w: number };
export const LARG = 1920;
export const ALT = 1080;

export function camera(seg: number, p: Props): Camera {
  const cidade = { x: SDOWN.x + 600, y: SDOWN.y - 700 };
  const hViagem = relogio(25.5, p);
  const fr = noRio(Math.min(frente(hViagem, p), SDOWN.s));
  const meio = { x: (fr.x + cidade.x) / 2, y: (fr.y + cidade.y) / 2 };
  const K: [number, Camera][] = [
    [0, { cx: 53500, cy: 36000, w: 104000 }],
    [6.0, { cx: 54000, cy: 36200, w: 98000 }],
    [8.6, { cx: 61800, cy: 45600, w: 57000 }],
    [21.5, { cx: 62200, cy: 46000, w: 54500 }],
    [25.5, { cx: meio.x + 1500, cy: meio.y, w: 34000 }],
    [29.5, { cx: cidade.x, cy: cidade.y, w: 17500 }],
    [DURACAO_S, { cx: cidade.x + 200, cy: cidade.y + 1500, w: 14500 }], // sobe a mancha para cima da mensagem final
  ];
  let i = 0;
  while (i < K.length - 2 && seg > K[i + 1][0]) i++;
  const [t0, a] = K[i];
  const [t1, b] = K[i + 1];
  const t = interpolate(seg, [t0, t1], [0, 1], { ...clamp, easing: suave });
  const w = Math.exp(Math.log(a.w) + (Math.log(b.w) - Math.log(a.w)) * t);
  return { cx: a.cx + (b.cx - a.cx) * t, cy: a.cy + (b.cy - a.cy) * t, w };
}

export const escala = (c: Camera) => LARG / c.w; // px por metro
export function tela(c: Camera, x: number, y: number) {
  const k = escala(c);
  return { X: (x - c.cx) * k + LARG / 2, Y: (y - c.cy) * k + ALT / 2 };
}

export const fmtHora = (h: number) => {
  const m = Math.floor(((h % 24) + 24) % 24 * 60);
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
};
export const fmtNum = (v: number, casas = 1) => v.toFixed(casas).replace(".", ",");
