// Chove no alto do Arroio Pelotas, a estação da zona rural sobe e o alerta chega na cidade antes da água.
import React, { useMemo } from "react";
import { AbsoluteFill, Easing, Interactive, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { HORA_ULTIMO_DADO, subidaReal } from "./dados";
import {
  camera,
  escala,
  estadoBaixo,
  estadoCima,
  fmtHora,
  fmtNum,
  HORA_ATENCAO_CIMA,
  HORA_AVISO_CIDADE,
  horaChega,
  nivelCidade,
  relogio,
  SDOWN,
  SUP,
  T,
  tela,
  type Props,
} from "./historia";
import { Arroio, useParticulas } from "./mapa/Arroio";
import { Fundo, Rios, Vias } from "./mapa/Base";
import { Chuva } from "./mapa/Chuva";
import { Mancha } from "./mapa/Mancha";
import { Nomes } from "./mapa/Nomes";
import { Sensor } from "./mapa/Sensor";
import { Creditos, Mensagem, PainelAlertas, Relogio } from "./ui/Cartoes";
import { Perfil } from "./ui/Perfil";
import { fonte, P } from "./tema";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// segundo do vídeo em que o relógio passa por uma hora
function segundoDa(hora: number, p: Props, fps: number, total: number) {
  for (let f = 0; f < total; f++) if (relogio(f / fps, p) >= hora) return f / fps;
  return total / fps;
}

export const ArroioPelotas: React.FC<Props> = ({ horasAteCidade, nivelPrevistoCidade }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const p = useMemo(() => ({ horasAteCidade, nivelPrevistoCidade }), [horasAteCidade, nivelPrevistoCidade]);
  const particulas = useParticulas(p, fps, durationInFrames);
  const marcos = useMemo(
    () => ({
      avisoCidade: segundoDa(HORA_AVISO_CIDADE, p, fps, durationInFrames),
      atencaoCima: segundoDa(HORA_ATENCAO_CIMA, p, fps, durationInFrames),
      chega: segundoDa(horaChega(p), p, fps, durationInFrames),
    }),
    [p, fps, durationInFrames],
  );

  const seg = frame / fps;
  const cam = camera(seg, p);
  const k = escala(cam);
  const h = relogio(seg, p);
  const alt = cam.w * (1080 / 1920);
  const viewBox = `${cam.cx - cam.w / 2} ${cam.cy - alt / 2} ${cam.w} ${alt}`;

  // sensores
  const up = tela(cam, SUP.x, SUP.y);
  const down = tela(cam, SDOWN.x, SDOWN.y);
  const r = subidaReal(h);
  const taxa = (subidaReal(h) - subidaReal(h - 0.5)) * 2 * 100; // cm/h
  const nc = nivelCidade(h, p);
  const taxaCidade = (nc - nivelCidade(h - 0.5, p)) * 2 * 100; // cm/h
  const chegou = h >= horaChega(p);
  const entradaSensor = (s0: number) => interpolate(seg, [s0, s0 + 0.7], [0, 1], { ...clamp, easing: Easing.out(Easing.back(1.8)) });
  const rio = interpolate(seg, [1.2, 2.4], [0, 1], clamp);

  return (
    <AbsoluteFill style={{ background: P.mato, fontFamily: fonte, overflow: "hidden" }}>
      <AbsoluteFill style={{ opacity: interpolate(frame, [0, 0.6 * fps], [0, 1], clamp) }}>
        <svg width={1920} height={1080} viewBox={viewBox} style={{ position: "absolute", inset: 0 }}>
          <Fundo k={k} />
          <Mancha seg={seg} p={p} segAviso={marcos.avisoCidade} k={k} />
          <Rios k={k} />
          <Arroio seg={seg} p={p} k={k} particulas={particulas[Math.min(frame, particulas.length - 1)]} />
          <Vias k={k} />
        </svg>
        <Nomes cam={cam} k={k} entrada={interpolate(seg, [0.4, 1.4], [0, 1], clamp)} rio={rio} mensagem={interpolate(seg, [T.mensagem - 0.3, T.mensagem + 0.3], [0, 1], clamp)} />
        <Chuva seg={seg} p={p} cam={cam} />
        <Sensor
          X={up.X}
          Y={up.Y}
          estado={estadoCima(h)}
          tendencia={r < 0.1 ? null : taxa > 3 ? "sobe" : "estavel"}
          entrada={entradaSensor(T.sensorCima)}
          pulso={seg}
          titulo="Zona rural · estação DC-RS"
          valor={`+${fmtNum(r, 2)} m`}
          detalhe={r < 0.1 ? "nível normal" : h <= HORA_ULTIMO_DADO ? `subindo ${fmtNum(Math.max(taxa, 0), 0)} cm/h` : "cheia descendo o arroio"}
        />
        <Sensor
          X={down.X}
          Y={down.Y}
          estado={estadoBaixo(h)}
          tendencia={!chegou || nc < 0.05 ? null : taxaCidade > 3 ? "sobe" : "estavel"}
          entrada={entradaSensor(T.sensorBaixo)}
          pulso={seg - marcos.avisoCidade}
          titulo="Cidade · ponte da Adolfo Fetter"
          valor={`+${fmtNum(nc, 2)} m`}
          detalhe={
            h < HORA_AVISO_CIDADE
              ? "nível normal"
              : !chegou
                ? `previsão: +${fmtNum(p.nivelPrevistoCidade, 1)} m às ${fmtHora(horaChega(p))}`
                : "a água chegou"
          }
        />
      </AbsoluteFill>

      <Interactive.Div
        name="Perfil do arroio"
        style={{
          position: "absolute",
          left: 56,
          bottom: 52,
          width: 760,
          borderRadius: 30,
          background: "#ffffff",
          boxShadow: P.sombra,
          overflow: "hidden",
          opacity: interpolate(frame, [3.6 * fps, 4.2 * fps, 22.2 * fps, 22.8 * fps], [0, 1, 1, 0], clamp),
          translate: interpolate(frame, [3.6 * fps, 4.4 * fps, 22.2 * fps, 22.9 * fps], ["0px 60px", "0px 0px", "0px 0px", "0px 80px"], {
            ...clamp,
            easing: Easing.bezier(0.16, 1, 0.3, 1),
          }),
        }}
      >
        <Perfil seg={seg} p={p} particulas={particulas[Math.min(frame, particulas.length - 1)]} />
      </Interactive.Div>

      <Interactive.Div
        name="Relógio"
        style={{
          position: "absolute",
          left: 56,
          top: 52,
          padding: "12px 30px 12px 22px",
          borderRadius: 999,
          background: "#ffffff",
          boxShadow: P.sombra,
          opacity: interpolate(frame, [8.2 * fps, 8.8 * fps], [0, 1], clamp),
        }}
      >
        <Relogio seg={seg} p={p} />
      </Interactive.Div>

      <Interactive.Div
        name="Alertas ativos"
        style={{
          position: "absolute",
          right: 56,
          top: 52,
          width: 640,
          borderRadius: 30,
          background: "#ffffff",
          boxShadow: P.sombra,
          opacity: interpolate(frame, [8.2 * fps, 8.8 * fps], [0, 1], clamp),
          translate: interpolate(frame, [8.2 * fps, 9 * fps], ["40px 0px", "0px 0px"], { ...clamp, easing: Easing.bezier(0.16, 1, 0.3, 1) }),
        }}
      >
        <PainelAlertas seg={seg} p={p} fps={fps} segAvisoCidade={marcos.avisoCidade} segAtencaoCima={marcos.atencaoCima} />
      </Interactive.Div>

      <Interactive.Div
        name="Mensagem final"
        style={{
          position: "absolute",
          left: 56,
          right: 56,
          bottom: 92,
          display: "flex",
          justifyContent: "center",
          opacity: interpolate(frame, [31.5 * fps, 32.1 * fps], [0, 1], clamp),
        }}
      >
        <div style={{ background: "#ffffff", borderRadius: 32, boxShadow: P.sombra, padding: "30px 56px 32px" }}>
          <Mensagem seg={seg} p={p} inicio={31.5} />
        </div>
      </Interactive.Div>

      <Interactive.Div
        name="Créditos"
        style={{
          position: "absolute",
          right: 28,
          bottom: 20,
          padding: "6px 14px",
          borderRadius: 12,
          background: "rgba(255, 255, 255, .78)",
          opacity: interpolate(frame, [9 * fps, 10 * fps], [0, 1], clamp),
        }}
      >
        <Creditos p={p} />
      </Interactive.Div>
    </AbsoluteFill>
  );
};

