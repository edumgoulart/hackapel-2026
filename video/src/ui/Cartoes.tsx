// Cartões por cima do mapa, no desenho da plataforma (#painel "Alertas ativos", .aviso, chips).
import React from "react";
import { interpolate, spring } from "remotion";
import { HORA_SAI_DO_NORMAL, M, subidaReal } from "../dados";
import {
  antecedencia,
  estadoCima,
  fmtHora,
  fmtNum,
  HORA_ATENCAO_CIMA,
  HORA_AVISO_CIDADE,
  horaChega,
  relogio,
  type Props,
} from "../historia";
import { ESTADO, fonte, P, type Estado } from "../tema";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const nivelPrevisto = (p: Props) => String(Object.keys(M.casas).map(Number).reduce((a, b) => (Math.abs(b - p.nivelPrevistoCidade) < Math.abs(a - p.nivelPrevistoCidade) ? b : a)));
export const casasNaMancha = (p: Props) => M.casas[Object.keys(M.casas).find((c) => Number(c) === Number(nivelPrevisto(p)))!];

const duracao = (horas: number) => {
  const min = Math.max(0, Math.round(horas * 60));
  const h = Math.floor(min / 60);
  const m = min % 60;
  return h ? `${h} h${m ? ` ${String(m).padStart(2, "0")} min` : ""}` : `${m} min`;
};

export const Relogio: React.FC<{ seg: number; p: Props }> = ({ seg, p }) => {
  const h = relogio(seg, p);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 14, fontFamily: fonte, color: P.txt }}>
      <svg width={36} height={36} viewBox="0 0 24 24" fill="none" stroke={P.txt} strokeWidth={2.2} strokeLinecap="round">
        <circle cx={12} cy={12} r={9.5} />
        <path d={`M12 12 L${12 + 5.5 * Math.sin((h / 12) * 2 * Math.PI)} ${12 - 5.5 * Math.cos((h / 12) * 2 * Math.PI)}`} />
        <path d={`M12 12 L${12 + 7.5 * Math.sin(((h % 1) * 2) * Math.PI)} ${12 - 7.5 * Math.cos(((h % 1) * 2) * Math.PI)}`} strokeWidth={1.4} />
      </svg>
      <span style={{ fontSize: 44, fontWeight: 700, fontVariantNumeric: "tabular-nums", letterSpacing: "-.01em" }}>{fmtHora(h)}</span>
    </div>
  );
};

const Aviso: React.FC<{ estado: Estado; titulo: string; linhas: React.ReactNode[]; entrada: number }> = ({ estado, titulo, linhas, entrada }) => (
  <div
    style={{
      display: "grid",
      gridTemplateColumns: "46px 1fr",
      gap: "0 22px",
      alignItems: "start",
      padding: "14px 0",
      opacity: entrada,
      translate: `${(1 - entrada) * 40}px 0px`,
    }}
  >
    <div style={{ width: 46, height: 46, borderRadius: "50%", background: ESTADO[estado].cor, marginTop: 2 }} />
    <div>
      <div style={{ fontSize: 29, fontWeight: 700, lineHeight: 1.2 }}>{titulo}</div>
      {linhas.map((l, i) => (
        <div key={i} style={{ fontSize: 24, lineHeight: 1.3, marginTop: 3, color: P.txt }}>
          {l}
        </div>
      ))}
    </div>
  </div>
);

export const PainelAlertas: React.FC<{ seg: number; p: Props; fps: number; segAvisoCidade: number; segAtencaoCima: number }> = ({
  seg,
  p,
  fps,
  segAvisoCidade,
  segAtencaoCima,
}) => {
  const h = relogio(seg, p);
  const cima = h >= HORA_ATENCAO_CIMA;
  const baixo = h >= HORA_AVISO_CIDADE;
  const n = (cima ? 1 : 0) + (baixo ? 1 : 0);
  const eCima = estadoCima(h);
  const entra = (s0: number) => spring({ frame: Math.round((seg - s0) * fps), fps, config: { damping: 200 } });
  const falta = horaChega(p) - h;
  const subiu = subidaReal(h);
  const casas = casasNaMancha(p);
  return (
    <div style={{ fontFamily: fonte, color: P.txt }}>
      <div style={{ display: "flex", alignItems: "center", gap: 16, padding: "28px 36px 8px 40px" }}>
        <div style={{ flex: 1, fontSize: 36, fontWeight: 300, letterSpacing: ".01em" }}>Alertas ativos</div>
        <div style={{ fontSize: 36, fontWeight: 300 }}>{n || ""}</div>
      </div>
      <div style={{ padding: "4px 40px 26px" }}>
        {n === 0 ? (
          <div style={{ fontSize: 25, color: P.txt2, padding: "12px 0 8px", display: "flex", alignItems: "center", gap: 14 }}>
            <span style={{ width: 18, height: 18, borderRadius: "50%", background: ESTADO.normal.cor, display: "inline-block" }} />
            Nenhum alerta agora
          </div>
        ) : null}
        {baixo ? (
          <Aviso
            estado="perigo"
            titulo="Perigo: Ponte da Av. Adolfo Fetter"
            entrada={entra(segAvisoCidade)}
            linhas={
              falta > 0
                ? [
                    <>
                      a água deve chegar em <b style={{ fontVariantNumeric: "tabular-nums" }}>{duracao(falta)}</b>
                    </>,
                    <>~{casas} casas na mancha</>,
                  ]
                : [<>a água chegou · aviso saiu <b>{duracao(antecedencia(p))}</b> antes</>, <>~{casas} casas na mancha</>]
            }
          />
        ) : null}
        {cima ? (
          <Aviso
            estado={eCima}
            titulo={`${ESTADO[eCima].nome}: Arroio Pelotas · zona rural`}
            entrada={entra(segAtencaoCima)}
            linhas={[
              <>
                subiu <b style={{ fontVariantNumeric: "tabular-nums" }}>{fmtNum(subiu, 1)} m</b> desde as {fmtHora(HORA_SAI_DO_NORMAL)}
              </>,
            ]}
          />
        ) : null}
      </div>
    </div>
  );
};

export const Mensagem: React.FC<{ seg: number; p: Props; inicio: number }> = ({ seg, p, inicio }) => {
  const o = interpolate(seg, [inicio, inicio + 0.6], [0, 1], clamp);
  const horas = Math.round(antecedencia(p));
  return (
    <div style={{ fontFamily: fonte, color: P.txt, opacity: o, translate: `0px ${(1 - o) * 30}px`, textAlign: "center" }}>
      <div style={{ fontSize: 76, fontWeight: 800, letterSpacing: "-.015em", lineHeight: 1.05 }}>
        O alerta chegou <span style={{ color: ESTADO.perigo.cor }}>{horas} horas</span> antes da água
      </div>
      <div style={{ fontSize: 32, fontWeight: 500, color: P.txt2, marginTop: 14 }}>
        Ponte da Av. Adolfo Fetter · aviso às {fmtHora(HORA_AVISO_CIDADE)}, água às {fmtHora(horaChega(p))}
      </div>
    </div>
  );
};

export const Creditos: React.FC<{ p: Props }> = ({ p }) => (
  <div style={{ fontFamily: fonte, fontSize: 17, color: P.txt2, lineHeight: 1.35, textAlign: "right" }}>
    Zona rural: chuva e nível reais da estação DC-RS / ANA 88851000 em {M.evento.data}
    <br />
    Cidade: previsão do sistema (cheia levando ~{p.horasAteCidade} h até a ponte) · mancha: LIDAR 2015 · mapa © OpenStreetMap
  </div>
);
