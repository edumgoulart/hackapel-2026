// Camadas fixas do mapa, no estilo da plataforma (mapa/base.js). A espessura das linhas é em px de tela
// (non-scaling-stroke); só a visibilidade de ruas e bairros muda com o zoom.
import React from "react";
import { interpolate } from "remotion";
import { AVENIDAS, BRS, M, RIOS_FINOS, RIOS_GROSSOS } from "../dados";
import { P } from "../tema";
import { Tracejado } from "./Tracejado";

const ns = { vectorEffect: "non-scaling-stroke" } as const;
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// 0 = o arroio inteiro na tela (~100 km), 1 = a cidade de perto (~15 km)
export const nivelZoom = (k: number) => interpolate(Math.log(k), [Math.log(1920 / 100000), Math.log(1920 / 15000)], [0, 1], clamp);

export const Fundo: React.FC<{ k: number }> = ({ k }) => {
  const z = nivelZoom(k);
  const ruas = interpolate(z, [0.55, 0.85], [0, 1], clamp);
  return (
    <>
      <rect x={-50000} y={-50000} width={M.mundo.w + 100000} height={M.mundo.h + 100000} fill={P.mato} />
      <path d={M.cidade} fill={P.cidade} stroke={P.cidade} strokeWidth={1} {...ns} />
      <path d={M.agua} fill={P.agua} stroke={P.agua} strokeWidth={1} {...ns} />
      {ruas > 0 ? (
        <g opacity={ruas}>
          <path d={M.ruas} fill="none" stroke={P.ruaBorda} strokeWidth={1 + 1.6 * z} strokeLinecap="round" strokeLinejoin="round" {...ns} />
          <path d={M.ruas} fill="none" stroke={P.rua} strokeWidth={0.4 + 1.1 * z} strokeLinecap="round" strokeLinejoin="round" {...ns} />
          <Tracejado d={M.bairros} k={k} traco={4} vao={4} largura={1.2} cor={P.bairro} />
        </g>
      ) : null}
    </>
  );
};

export const Rios: React.FC<{ k: number }> = ({ k }) => {
  const z = nivelZoom(k);
  const canais = interpolate(z, [0.45, 0.8], [0, 1], clamp);
  return (
    <g fill="none" stroke={P.agua} strokeLinecap="round" strokeLinejoin="round" opacity={0.8}>
      <path d={RIOS_FINOS} strokeWidth={1.4 + 1.2 * z} {...ns} />
      <path d={RIOS_GROSSOS} strokeWidth={2.6 + 1.6 * z} {...ns} />
      {canais > 0 ? <path d={M.canais} strokeWidth={1.6 + 1.4 * z} opacity={canais} {...ns} /> : null}
    </g>
  );
};

export const Vias: React.FC<{ k: number }> = ({ k }) => {
  const z = nivelZoom(k);
  const av = interpolate(z, [0.4, 0.75], [0, 1], clamp);
  const wBr = 2.6 + 2 * z;
  const wAv = 1.6 + 1.8 * z;
  return (
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      {av > 0 ? (
        <g opacity={av}>
          <path d={AVENIDAS} stroke={P.viaBorda} strokeWidth={wAv + 1.4} {...ns} />
          <path d={AVENIDAS} stroke={P.via} strokeWidth={wAv} {...ns} />
        </g>
      ) : null}
      <path d={BRS} stroke={P.brBorda} strokeWidth={wBr + 2} {...ns} />
      <path d={BRS} stroke={P.br} strokeWidth={wBr} {...ns} />
      <Tracejado d={M.municipio} k={k} traco={7} vao={5} largura={1.6} cor="#55504a" opacidade={0.55} />
    </g>
  );
};
