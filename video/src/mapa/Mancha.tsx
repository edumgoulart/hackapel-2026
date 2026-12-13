// Mancha no curso baixo, com a semântica da plataforma (mapa/manchas.js):
// vermelho tracejado = zona de aviso (o que a água vai pegar no pico previsto), azul = o que já está alagado.
import React from "react";
import { interpolate } from "remotion";
import { M, NIVEIS_MANCHA } from "../dados";
import { HORA_AVISO_CIDADE, nivelCidade, relogio, SDOWN, type Props } from "../historia";
import { ESTADO, P } from "../tema";
import { Tracejado } from "./Tracejado";

const ns = { vectorEffect: "non-scaling-stroke" } as const;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

const nivelMaisPerto = (v: number) => NIVEIS_MANCHA.reduce((a, b) => (Math.abs(b - v) < Math.abs(a - v) ? b : a));
const chave = (v: number) => Object.keys(M.manchas).find((c) => Number(c) === v) ?? String(v); // as chaves são "1.0", "2.0"...

export const Mancha: React.FC<{ seg: number; p: Props; segAviso: number; k: number }> = ({ seg, p, segAviso, k }) => {
  const h = relogio(seg, p);
  const previsto = chave(nivelMaisPerto(p.nivelPrevistoCidade));
  const aviso = h >= HORA_AVISO_CIDADE;
  // a zona de aviso se abre como uma onda a partir do sensor
  const raio = interpolate(seg, [segAviso, segAviso + 1.6], [0, 9000], { ...clamp, easing: (t) => 1 - Math.pow(1 - t, 3) });
  const pulso = aviso ? 0.5 + 0.5 * Math.cos(((seg - segAviso) * Math.PI * 2) / 1.6) : 0;

  // quanto já alagou: o maior nível abaixo do atual inteiro e o seguinte entrando aos poucos
  const nivel = nivelCidade(h, p);
  const camadas: { d: string; o: number }[] = [];
  for (let i = 0; i < NIVEIS_MANCHA.length; i++) {
    const n = NIVEIS_MANCHA[i];
    const ant = i === 0 ? n - 0.25 : NIVEIS_MANCHA[i - 1];
    const o = interpolate(nivel, [ant, n], [0, 1], clamp);
    if (o > 0 && n <= Number(previsto) + 1e-6) camadas.push({ d: M.manchas[chave(n)], o });
  }
  const alagado = camadas.length ? camadas[camadas.length - 1] : null;

  if (!aviso) return null;
  return (
    <g>
      <defs>
        <clipPath id="abre-aviso">
          <circle cx={SDOWN.x} cy={SDOWN.y} r={raio} />
        </clipPath>
        <mask id="sem-alagado" maskUnits="userSpaceOnUse" x={-1e5} y={-1e5} width={4e5} height={4e5}>
          <rect x={-1e5} y={-1e5} width={4e5} height={4e5} fill="#fff" />
          {camadas.map((c, i) => (
            <path key={i} d={c.d} fill="#000" opacity={c.o} />
          ))}
        </mask>
      </defs>
      <g clipPath="url(#abre-aviso)" mask="url(#sem-alagado)">
        <path d={M.manchas[previsto]} fill={ESTADO.perigo.cor} fillOpacity={0.26 + 0.08 * pulso} />
        <Tracejado d={M.manchas[previsto]} k={k} traco={9} vao={6} largura={2.4} cor={ESTADO.perigo.cor} />
      </g>
      {camadas.map((c, i) => (
        <path key={i} d={c.d} fill={P.agua} fillOpacity={0.78 * c.o} stroke={P.alagadoBorda}
          strokeWidth={1.6} strokeOpacity={c === alagado ? c.o : 0} strokeLinejoin="round" {...ns} />
      ))}
    </g>
  );
};
