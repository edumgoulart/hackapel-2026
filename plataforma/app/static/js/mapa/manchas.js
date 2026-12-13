// Manchas em volta de cada sensor, em duas partes que não se misturam:
// - AZUL (a cor da água do mapa, mais transparente): o que já está alagado agora (nível de agora passou da cota).
// - VERMELHO / AMARELO, com borda tracejada: a zona de aviso, o que a água vai (ou pode) pegar até o pico previsto,
//   sem a parte que já está azul.
// A API manda só o nível (em cm); o polígono vem pronto e pré-calculado (LIDAR) e fica guardado.
import { ESTADO, ALAGADO } from "../config.js";
import { api } from "../api.js";
import { esc, inteiro } from "../util.js";

const estiloAviso = estado => ({
  pane: estado, color: ESTADO[estado].cor, weight: 1.6, opacity: .95, dashArray: "6 4", lineJoin: "round",
  fillColor: ESTADO[estado].cor, fillOpacity: estado === "perigo" ? .3 : .26,
});
const estiloAlagado = { pane: "alagado", color: ALAGADO.borda, weight: 1.2, opacity: 1, lineJoin: "round",
  fillColor: ALAGADO.cor, fillOpacity: ALAGADO.opacidade };

const quando = s => s.previsao?.eta_hora && s.previsao.eta_h > 0 ? ` às ${s.previsao.eta_hora}` : "";
const horas = (s, p) => s.estado === "perigo" ? `em até ${p.horizonte_perigo_h} h` : `em até ${p.horizonte_atencao_h} h`;

export function criarManchas(mapa) {
  const atuais = new Map();  // "sensor/parte" -> { chave, camada }

  async function trocar(id, chave, buscar, montar, querem) {
    const atual = atuais.get(id);
    if (atual && atual.chave === chave) return;
    let g;
    try { g = await buscar(); } catch { return; }
    if (!querem.has(id)) return;
    const camada = montar(g).addTo(mapa);
    if (atuais.has(id)) mapa.removeLayer(atuais.get(id).camada);  // troca sem piscar: a nova entra antes
    atuais.set(id, { chave, camada });
  }

  async function atualizar(sensores, parametros = {}) {
    const querem = new Map();
    for (const s of sensores) {
      if ((s.estado === "perigo" || s.estado === "atencao") && s.mancha) querem.set(`${s.id}/aviso`, s);
      if (s.alagado) querem.set(`${s.id}/agora`, s);
    }
    for (const [id, a] of atuais) if (!querem.has(id)) { mapa.removeLayer(a.camada); atuais.delete(id); }
    await Promise.all([...querem].map(([id, s]) => {
      if (id.endsWith("/agora")) {
        const cm = s.alagado.nivel_cm;
        return trocar(id, `${cm}`, () => api.mancha(s.id, cm), g => L.geoJSON(g, { style: () => estiloAlagado })
          .bindTooltip(`<b>Alagado agora: ${esc(s.curto)}</b><br>~${inteiro(s.alagado.casas)} casas com água`, { sticky: true }), querem);
      }
      const cm = s.mancha.nivel_cm, menos = s.alagado?.nivel_cm;
      if (menos != null && menos >= cm) { if (atuais.has(id)) { mapa.removeLayer(atuais.get(id).camada); atuais.delete(id); } return; }
      const extra = s.mancha.casas - (s.alagado?.casas || 0);
      return trocar(id, `${cm}-${menos}/${s.estado}`, () => api.mancha(s.id, cm, menos), g => L.geoJSON(g, { style: () => estiloAviso(s.estado) })
        .bindTooltip(`<b>${ESTADO[s.estado].nome}: ${esc(s.curto)}</b><br>${s.estado === "perigo" ? "a água deve chegar aqui" : "a água pode chegar aqui"}
          ${horas(s, parametros)}${quando(s)}<br>~${inteiro(Math.max(extra, 0))} casas${s.alagado ? " além das já alagadas" : ""}`, { sticky: true }), querem);
    }));
  }

  return { atualizar };
}
