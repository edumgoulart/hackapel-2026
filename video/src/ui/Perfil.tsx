// Cartão com a altitude do leito: o arroio desce da Serra dos Tapes ao São Gonçalo. A água corre ladeira abaixo
// e, na cheia, a faixa azul engrossa e desce junto.
import React from "react";
import { M, RIO_L } from "../dados";
import { estadoBaixo, estadoCima, fmtNum, relogio, SDOWN, subidaEm, SUP, type Props } from "../historia";
import { SimboloSensor } from "../mapa/Sensor";
import { fonte, P } from "../tema";

const W = 700;
const H = 190;
const X0 = 18;
const X1 = W - 74; // espaço à direita para o "0 m"
const Y0 = 28;
const Y1 = H - 14;
const ZMAX = M.arroio.z[0];
const px = (s: number) => X0 + (s / RIO_L) * (X1 - X0);
const py = (z: number) => Y0 + (1 - Math.sqrt(Math.max(0, z) / ZMAX)) * (Y1 - Y0); // raiz: mostra o trecho baixo
const A = M.arroio;
const PASSO = 8; // a cada 400 m

const LEITO = (() => {
  const pts: [number, number][] = [];
  for (let i = 0; i < A.s.length; i += PASSO) pts.push([px(A.s[i]), py(A.z[i])]);
  pts.push([px(RIO_L), py(0)]);
  return pts;
})();
const LEITO_D = "M" + LEITO.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(" L");
const TERRENO_D = `${LEITO_D} L${X1} ${H} L${X0} ${H}Z`;

export const Perfil: React.FC<{ seg: number; p: Props; particulas: Float32Array }> = ({ seg, p, particulas }) => {
  const h = relogio(seg, p);
  // faixa da cheia por cima do leito
  const topo: string[] = [];
  const base: string[] = [];
  for (let i = 0; i < A.s.length; i += PASSO) {
    const e = subidaEm(A.s[i], h, p);
    const x = px(A.s[i]);
    const y = py(A.z[i]);
    topo.push(`${x.toFixed(1)} ${(y - 3 - e * 5).toFixed(1)}`);
    base.push(`${x.toFixed(1)} ${(y + 3).toFixed(1)}`);
  }
  const cheia = `M${topo.join(" L")} L${base.reverse().join(" L")}Z`;
  let gotas = "";
  for (let i = 0; i < particulas.length; i += 2) {
    const s = particulas[i];
    const j = Math.min(A.z.length - 1, Math.round(s / (A.s[1] - A.s[0])));
    const e = subidaEm(s, h, p);
    gotas += `M${px(s).toFixed(1)} ${(py(A.z[j]) - 1 - e * 2.5).toFixed(1)}h0.1`;
  }
  const sensor = (s: number, z: number, estado: ReturnType<typeof estadoCima>, nome: string) => (
    <div style={{ position: "absolute", left: px(s) - 15, top: py(z) - 15 + 52 }}>
      <SimboloSensor estado={estado} tamanho={30} />
      <div style={{ position: "absolute", top: -34, left: 15, translate: "-50% 0", fontSize: 19, fontWeight: 700, whiteSpace: "nowrap", color: P.txt }}>{nome}</div>
    </div>
  );
  return (
    <div style={{ fontFamily: fonte, color: P.txt }}>
      <div style={{ padding: "26px 32px 0 32px" }}>
        <div style={{ fontSize: 34, fontWeight: 700, letterSpacing: "-.005em" }}>O arroio desce {fmtNum(ZMAX, 0)} m em {fmtNum(RIO_L / 1000, 0)} km</div>
        <div style={{ fontSize: 21, color: P.txt2, marginTop: 4 }}>altitude do leito, da Serra dos Tapes até o São Gonçalo</div>
      </div>
      <div style={{ position: "relative", height: H + 52 + 26, marginTop: -40, marginLeft: 14 }}>
        <svg width={W} height={H} style={{ position: "absolute", top: 52, left: 0, overflow: "visible" }}>
          <path d={TERRENO_D} fill={P.mato} />
          <path d={LEITO_D} fill="none" stroke="#9ccfae" strokeWidth={1.5} />
          <path d={cheia} fill={P.agua} />
          <path d={gotas} stroke="#fff" strokeWidth={3.2} strokeLinecap="round" />
          <text x={X0} y={py(ZMAX) - 10} fontSize={20} fontWeight={700} fill={P.txt} fontFamily={fonte}>
            {fmtNum(ZMAX, 0)} m
          </text>
          <text x={X1 + 12} y={py(0) + 7} fontSize={20} fontWeight={700} fill={P.txt} fontFamily={fonte}>
            0 m
          </text>
        </svg>
        {sensor(SUP.s, SUP.z, estadoCima(h), "zona rural")}
        {sensor(SDOWN.s, SDOWN.z, estadoBaixo(h), "cidade")}
      </div>
    </div>
  );
};
