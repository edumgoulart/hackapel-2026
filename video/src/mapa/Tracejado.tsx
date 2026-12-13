// Linha tracejada presa ao mapa. Com non-scaling-stroke o padrão fica em px de tela e, quando a câmera dá zoom,
// os traços escorregam ao longo da linha. Aqui o padrão é em metros: a cada vez que o tamanho na tela dobra,
// o padrão da oitava seguinte entra aos poucos (como nos mapas da web), e os traços ficam parados no lugar.
import React from "react";

export const Tracejado: React.FC<{
  d: string;
  k: number; // px por metro
  traco: number; // px na tela
  vao: number; // px na tela
  largura: number; // px na tela
  cor: string;
  opacidade?: number;
}> = ({ d, k, traco, vao, largura, cor, opacidade = 1 }) => {
  const oitava = Math.log2((traco + vao) / k);
  const n = Math.floor(oitava);
  const f = oitava - n;
  const padrao = (periodo: number) => `${(periodo * traco) / (traco + vao)} ${(periodo * vao) / (traco + vao)}`;
  const comum = { d, fill: "none", stroke: cor, strokeWidth: largura / k, strokeLinejoin: "round" as const };
  return (
    <g opacity={opacidade}>
      <path {...comum} strokeDasharray={padrao(2 ** n)} opacity={1 - f} />
      {f > 0.01 ? <path {...comum} strokeDasharray={padrao(2 ** (n + 1))} opacity={f} /> : null}
    </g>
  );
};
