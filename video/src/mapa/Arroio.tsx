// O Arroio Pelotas: se desenha da nascente à foz, a água corre (traços brancos descendo o rio) e,
// na cheia, a fita fica mais grossa e mais funda onde a água subiu.
import React, { useMemo } from "react";
import { interpolate, random } from "remotion";
import { FITA, noRio, RIO_D, RIO_L } from "../dados";
import { camera, escala, relogio, subidaEm, T, type Props } from "../historia";
import { P } from "../tema";

const ns = { vectorEffect: "non-scaling-stroke" } as const;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export const larguraBase = (k: number) => Math.max(8, 50 * k); // px
export const pxPorMetroDeCheia = (k: number) => Math.max(5.2, 30 * k);

const N_PART = 512; // potência de 2: de longe só aparecem os múltiplos de 2^n (ver traços abaixo)

// posição (m da nascente) de cada traço em cada frame: anda mais rápido onde o rio está cheio
export function useParticulas(p: Props, fps: number, total: number) {
  return useMemo(() => {
    const s = Array.from({ length: N_PART }, (_, i) => (i + random(`p${i}`) * 0.8) * (RIO_L / N_PART));
    const out: Float32Array[] = [];
    for (let f = 0; f < total; f++) {
      out.push(Float32Array.from(s));
      const seg = f / fps;
      const k = escala(camera(seg, p));
      const h = relogio(seg, p);
      for (let i = 0; i < N_PART; i++) {
        const e = subidaEm(s[i], h, p);
        const vpx = 55 + 230 * Math.min(1, e / 1.6); // px por segundo de vídeo
        s[i] += vpx / k / fps;
        if (s[i] > RIO_L) s[i] -= RIO_L;
      }
    }
    return out;
  }, [p, fps, total]);
}

export const Arroio: React.FC<{ seg: number; p: Props; k: number; particulas: Float32Array }> = ({ seg, p, k, particulas }) => {
  const h = relogio(seg, p);
  const desenho = interpolate(seg, T.rio, [0, 1], { ...clamp, easing: (t) => 1 - Math.pow(1 - t, 2.2) });
  const sDesenho = desenho * RIO_L;
  const wBase = larguraBase(k);
  const pxCheia = pxPorMetroDeCheia(k);

  // fita da cheia: só onde a água subiu
  const { fora, dentro } = useMemo(() => {
    let fora = "";
    let dentro = "";
    let trecho: number[] = [];
    const fechar = () => {
      if (trecho.length < 2) {
        trecho = [];
        return;
      }
      const lado = (frac: number, extra: number) => {
        const esq: string[] = [];
        const dir: string[] = [];
        for (const i of trecho) {
          const e = subidaEm(FITA.s[i], h, p);
          const meia = (extra * e * pxCheia + frac * wBase) / 2 / k;
          esq.push(`${(FITA.x[i] + FITA.nx[i] * meia).toFixed(1)} ${(FITA.y[i] + FITA.ny[i] * meia).toFixed(1)}`);
          dir.push(`${(FITA.x[i] - FITA.nx[i] * meia).toFixed(1)} ${(FITA.y[i] - FITA.ny[i] * meia).toFixed(1)}`);
        }
        return `M${esq.join(" L")} L${dir.reverse().join(" L")}Z`;
      };
      fora += lado(1, 1);
      dentro += lado(0, 0.62);
      trecho = [];
    };
    for (let i = 0; i < FITA.s.length; i++) {
      if (FITA.s[i] <= sDesenho && subidaEm(FITA.s[i], h, p) > 0.03) trecho.push(i);
      else fechar();
    }
    fechar();
    return { fora, dentro };
  }, [h, p, k, sDesenho, wBase, pxCheia]);

  // traços da água correndo: um a cada ~70 px de rio, qualquer que seja o zoom (os do meio entram aos poucos)
  const fluxo = interpolate(seg, [T.fluxo, T.fluxo + 1.2], [0, 1], clamp);
  const passo = Math.log2(Math.max(1, 70 / k / (RIO_L / particulas.length)));
  const nivel = Math.ceil(passo);
  const novos = nivel - passo;
  let tracos = "";
  let entrando = "";
  if (fluxo > 0) {
    const cheio = 2 ** nivel;
    const meio = 2 ** Math.max(0, nivel - 1);
    for (let i = 0; i < particulas.length; i += meio) {
      const s = particulas[i];
      if (s > sDesenho - 300) continue;
      const e = subidaEm(s, h, p);
      const comp = (9 + 18 * Math.min(1, e / 1.6)) / k;
      const a = noRio(s);
      const dx = (Math.cos(a.ang) * comp) / 2;
      const dy = (Math.sin(a.ang) * comp) / 2;
      const seg = `M${(a.x - dx).toFixed(1)} ${(a.y - dy).toFixed(1)}L${(a.x + dx).toFixed(1)} ${(a.y + dy).toFixed(1)}`;
      if (i % cheio === 0) tracos += seg;
      else entrando += seg;
    }
  }

  const ponta = noRio(sDesenho);
  return (
    <g>
      <path d={RIO_D} fill="none" stroke="#6ec2e6" strokeWidth={wBase} strokeLinecap="round" strokeLinejoin="round"
        pathLength={1} strokeDasharray={desenho < 1 ? "1 1" : undefined} strokeDashoffset={desenho < 1 ? 1 - desenho : undefined} {...ns} />
      <path d={fora} fill={P.agua} />
      <path d={dentro} fill={P.aguaFunda} opacity={0.9} />
      {fluxo > 0 ? (
        <g fill="none" stroke="#ffffff" strokeWidth={2.8} strokeLinecap="round">
          <path d={tracos} opacity={0.92 * fluxo} {...ns} />
          {nivel > 0 && novos > 0.01 ? <path d={entrando} opacity={0.92 * fluxo * novos} {...ns} /> : null}
        </g>
      ) : null}
      {desenho > 0 && desenho < 1 ? (
        <circle cx={ponta.x} cy={ponta.y} r={9 / k} fill="#ffffff" stroke={P.aguaTexto} strokeWidth={3} {...ns} />
      ) : null}
    </g>
  );
};
