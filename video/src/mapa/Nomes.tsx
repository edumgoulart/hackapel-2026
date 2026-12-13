// Nomes no mapa: só a Serra dos Tapes, o Quilombo, Pelotas e o arroio (estilo .lugar e .nome-rio da plataforma).
import React from "react";
import { interpolate } from "remotion";
import { M, noRio } from "../dados";
import { tela, type Camera } from "../historia";
import { fonte, P } from "../tema";
import { nivelZoom } from "./Base";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const halo = "0 0 4px #fff, 0 0 4px #fff, 0 0 3px #fff, 0 0 2px #fff";

const ESTILO: Record<string, React.CSSProperties> = {
  cidade: { fontSize: 40, fontWeight: 800, letterSpacing: ".06em", color: "#2f2a22", textTransform: "uppercase" },
  vila: { fontSize: 24, fontWeight: 500, fontStyle: "italic", color: P.lugar },
  serra: { fontSize: 22, fontWeight: 800, letterSpacing: ".18em", color: "#4a443b", textTransform: "uppercase" },
};

export const Nomes: React.FC<{ cam: Camera; k: number; entrada: number; rio: number; mensagem: number }> = ({ cam, k, entrada, rio, mensagem }) => {
  const z = nivelZoom(k);
  const longe = interpolate(z, [0.5, 0.8], [1, 0], clamp); // vilas da zona rural somem de perto
  const rotRio = noRio(67500); // fora do painel de alertas no enquadramento do meio
  const pr = tela(cam, rotRio.x, rotRio.y);
  const ra = noRio(64500); // direção média de 6 km de rio, sem as curvas pequenas
  const rb = noRio(70500);
  let ang = (Math.atan2(rb.y - ra.y, rb.x - ra.x) * 180) / Math.PI;
  if (ang > 90) ang -= 180;
  if (ang < -90) ang += 180;
  return (
    <>
      {M.lugares.map((l) => {
        const { X, Y } = tela(cam, l.x, l.y);
        const o = l.tipo === "cidade" ? 1 - mensagem : longe; // Quilombo e a serra somem de perto
        if (o * entrada <= 0.01) return null;
        return (
          <div
            key={l.nome}
            style={{
              position: "absolute",
              left: X,
              top: Y,
              translate: "-50% -50%",
              whiteSpace: "nowrap",
              fontFamily: fonte,
              textShadow: halo,
              opacity: o * entrada,
              ...ESTILO[l.tipo],
            }}
          >
            {l.nome}
          </div>
        );
      })}
      <div
        style={{
          position: "absolute",
          left: pr.X,
          top: pr.Y,
          translate: "-50% -50%",
          rotate: `${ang}deg`,
          whiteSpace: "nowrap",
          fontFamily: fonte,
          fontStyle: "italic",
          fontWeight: 600,
          fontSize: 30,
          color: P.aguaTexto,
          textShadow: halo,
          opacity: rio * longe,
          marginTop: 36, // abaixo da linha: em cima fica o rótulo do sensor da zona rural
        }}
      >
        Arroio Pelotas
      </div>
    </>
  );
};
