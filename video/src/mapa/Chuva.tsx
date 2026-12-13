// Chuva no alto da bacia: nuvem e gotas, na intensidade real da estação (mm na última hora).
import React from "react";
import { AbsoluteFill, interpolate, random } from "remotion";
import { chuvaAte, chuvaUltimaHora, noRio } from "../dados";
import { escala, relogio, tela, type Camera, type Props } from "../historia";
import { fmtNum } from "../historia";
import { fonte, P } from "../tema";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const N_GOTAS = 260;
const CENTRO = (() => {
  const a = noRio(44000); // alto da bacia, acima da estação da zona rural
  return { x: a.x, y: a.y - 1500 };
})();
const RAIO = 12000; // m

export const Chuva: React.FC<{ seg: number; p: Props; cam: Camera }> = ({ seg, p, cam }) => {
  const h = relogio(seg, p);
  const mmHora = chuvaUltimaHora(h);
  const comecou = interpolate(h, [6.85, 7.0], [0, 1], clamp);
  const acabou = interpolate(h, [11.8, 12.6], [1, 0], clamp);
  const forca = comecou * acabou * interpolate(mmHora, [0, 8, 26], [0.25, 0.55, 1], clamp);
  if (forca <= 0.001) return null;

  const k = escala(cam);
  const c = tela(cam, CENTRO.x, CENTRO.y);
  const R = RAIO * k;
  const nuvem = [
    { dx: 0, dy: 0, r: 1 },
    { dx: -0.45, dy: 0.2, r: 0.7 },
    { dx: 0.5, dy: -0.1, r: 0.75 },
    { dx: 0.1, dy: -0.45, r: 0.6 },
    { dx: 0.15, dy: 0.5, r: 0.65 },
  ];
  const queda = 1100; // px/s
  let gotas = "";
  const vis = Math.round(N_GOTAS * (0.35 + 0.65 * forca));
  for (let i = 0; i < vis; i++) {
    const rx = random(`gx${i}`) * 2 - 1;
    const fase = random(`gy${i}`);
    const y = ((fase * 2 * R + seg * queda * (0.85 + 0.3 * random(`gv${i}`))) % (2 * R)) - R;
    const x = rx * R * 1.05 - y * 0.18;
    const dentro = (x / (R * 1.1)) ** 2 + (y / R) ** 2;
    if (dentro > 1) continue;
    const len = 18 + 14 * forca;
    gotas += `M${(c.X + x).toFixed(1)} ${(c.Y + y).toFixed(1)}l${(-len * 0.18).toFixed(1)} ${(-len).toFixed(1)}`;
  }
  const mm = chuvaAte(h);
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <svg width={1920} height={1080} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <radialGradient id="nuvem">
            <stop offset="0%" stopColor="#3b4e60" stopOpacity={0.3} />
            <stop offset="60%" stopColor="#3b4e60" stopOpacity={0.15} />
            <stop offset="100%" stopColor="#3b4e60" stopOpacity={0} />
          </radialGradient>
        </defs>
        <g opacity={forca}>
          {nuvem.map((n, i) => (
            <ellipse key={i} cx={c.X + n.dx * R} cy={c.Y + n.dy * R} rx={R * n.r * 1.15} ry={R * n.r} fill="url(#nuvem)" />
          ))}
        </g>
        <path d={gotas} stroke="#2a5f7d" strokeOpacity={0.55 * Math.min(1, forca * 1.4)} strokeWidth={2.2} strokeLinecap="round" fill="none" />
      </svg>
      <div
        style={{
          position: "absolute",
          left: Math.max(48, Math.min(1920 - 420, c.X - R * 0.95)),
          top: Math.max(150, c.Y - R * 1.02),
          opacity: Math.min(1, comecou * 1.5) * acabou,
          display: "flex",
          alignItems: "center",
          gap: 12,
          padding: "10px 22px 10px 14px",
          borderRadius: 999,
          background: "#ffffff",
          boxShadow: P.sombra,
          fontFamily: fonte,
          color: P.txt,
          whiteSpace: "nowrap",
        }}
      >
        <svg width={34} height={34} viewBox="0 0 24 24" fill="none" stroke="#2a5f7d" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
          <path d="M7 15a5 5 0 1 1 .9-9.9A6 6 0 0 1 19 8a4 4 0 0 1 0 8" />
          <path d="M8 19l-1 2M12 18l-1 3M16 19l-1 2" />
        </svg>
        <span style={{ fontSize: 28, fontWeight: 600 }}>Chuva forte</span>
        <span style={{ fontSize: 28, fontWeight: 800, fontVariantNumeric: "tabular-nums" }}>{fmtNum(mm, 0)} mm</span>
      </div>
    </AbsoluteFill>
  );
};
