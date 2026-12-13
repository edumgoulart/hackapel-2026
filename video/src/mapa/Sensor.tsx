// Sensor no desenho da plataforma (simbolos.js): bola na cor do estado, onda branca, seta da tendência.
import React from "react";
import { ESTADO, fonte, P, type Estado } from "../tema";

const SETA = {
  sobe: "M8,-3 L8,-23 M0.5,-15.5 L8,-23 L15.5,-15.5",
  estavel: "M5,-15 L22,-15",
};
const ONDA = "M-9,1.5 C-6.5,-3.5 -3.5,-3.5 -1,1.5 S4.5,6.5 9,1.5";

export const SimboloSensor: React.FC<{ estado: Estado; tendencia?: "sobe" | "estavel" | null; tamanho: number }> = ({
  estado,
  tendencia,
  tamanho,
}) => {
  const seta = tendencia ? SETA[tendencia] : null;
  return (
    <svg width={tamanho} height={tamanho} viewBox="-15 -15 30 30" style={{ overflow: "visible", display: "block", filter: "drop-shadow(0 2px 3px rgba(0,0,0,.28))" }}>
      <circle r={15} fill={ESTADO[estado].cor} />
      <path d={ONDA} fill="none" stroke="#fff" strokeWidth={2.6} strokeLinecap="round" />
      {seta ? (
        <g>
          <path d={seta} fill="none" stroke="#fff" strokeWidth={7.5} strokeLinecap="round" />
          <path d={seta} fill="none" stroke="#111" strokeWidth={3.6} strokeLinejoin="miter" />
        </g>
      ) : null}
    </svg>
  );
};

const halo = "0 0 4px #fff, 0 0 4px #fff, 0 0 3px #fff, 0 0 3px #fff, 0 0 2px #fff";

export const Sensor: React.FC<{
  X: number;
  Y: number;
  estado: Estado;
  tendencia: "sobe" | "estavel" | null;
  entrada: number; // 0 a 1
  pulso: number; // segundos, para o halo do perigo
  titulo: string;
  valor: string;
  detalhe: string;
  lado?: "direita" | "esquerda";
}> = ({ X, Y, estado, tendencia, entrada, pulso, titulo, valor, detalhe, lado = "direita" }) => {
  const T = 54;
  const fase = (pulso % 1.6) / 1.6;
  return (
    <div style={{ position: "absolute", left: X, top: Y, width: 0, height: 0, opacity: Math.min(1, entrada * 1.5) }}>
      {estado === "perigo" ? (
        <div
          style={{
            position: "absolute",
            left: -T,
            top: -T,
            width: T * 2,
            height: T * 2,
            borderRadius: "50%",
            background: "rgba(242, 0, 0, .25)",
            scale: String(0.6 + 0.8 * fase),
            opacity: 1 - fase,
          }}
        />
      ) : null}
      <div style={{ position: "absolute", left: -T / 2, top: -T / 2, scale: String(entrada) }}>
        <SimboloSensor estado={estado} tendencia={tendencia} tamanho={T} />
      </div>
      <div
        style={{
          position: "absolute",
          top: -34,
          ...(lado === "direita" ? { left: T / 2 + 30 } : { right: T / 2 + 30, textAlign: "right" as const }),
          whiteSpace: "nowrap",
          fontFamily: fonte,
          color: "#16191c",
          textShadow: halo,
          lineHeight: 1.12,
          translate: `${(1 - entrada) * (lado === "direita" ? -20 : 20)}px 0px`,
        }}
      >
        <div style={{ fontSize: 22, fontWeight: 800, letterSpacing: ".09em", textTransform: "uppercase", color: P.lugar }}>{titulo}</div>
        <div style={{ fontSize: 46, fontWeight: 700, fontVariantNumeric: "tabular-nums", color: estado === "normal" ? "#16191c" : ESTADO[estado].cor }}>
          {valor}
        </div>
        <div style={{ fontSize: 25, fontWeight: 600 }}>{detalhe}</div>
      </div>
    </div>
  );
};
