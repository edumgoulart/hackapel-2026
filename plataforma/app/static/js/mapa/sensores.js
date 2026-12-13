// Sensores no mapa: bola com onda e seta; ao lado, nível, chuva e vento (de perto); cartão com o nome no hover.
import { ESTADO, ORDEM_ESTADO, TENDENCIA, ZOOM_ROTULO_SENSOR, temVento } from "../config.js";
import { svgSensor, setaVento } from "../simbolos.js";
import { cls, esc, metros, num } from "../util.js";

function conteudo(s) {
  const v = (temVento(s) && s.vento) || {};  // vento só nas estações da beira da lagoa
  const partes = [];
  if (s.chuva_24h_mm != null) partes.push(`${Math.round(s.chuva_24h_mm)} mm`);
  if (v.vel_kmh != null) partes.push(`${Math.round(v.vel_kmh)} km/h`);
  const linhaVento = v.dir_graus != null ? `<span class="v">${setaVento(v.dir_graus)} ${esc(v.de_onde)}</span>` : "";
  const nivel = s.estado === "sem_dado" ? "sem leitura" : metros(s.nivel_m);
  const tend = s.tendencia ? `${TENDENCIA[s.tendencia]}${s.variacao_cm_h != null && s.tendencia !== "estavel" ? ` ${num(Math.abs(s.variacao_cm_h), 1)} cm/h` : ""}` : "";
  return `<div class="halo"></div>
    <div class="sim" style="left:-15px;top:-15px">${svgSensor(s)}</div>
    <div class="rot zmin-${cls(ZOOM_ROTULO_SENSOR)}"><b>${nivel}</b>${partes.length ? `<span>${partes.join(" · ")}</span>` : ""}${linhaVento}</div>
    <div class="card"><b>${esc(s.nome)}</b>
      <span><b style="display:inline;color:${ESTADO[s.estado].cor}">${ESTADO[s.estado].nome}</b>${tend ? ` · ${tend}` : ""}</span>
      ${s.motivo ? `<span>${esc(s.motivo)}</span>` : ""}
      ${s.mancha?.casas ? `<span>~${s.mancha.casas.toLocaleString("pt-BR")} casas na mancha</span>` : ""}
      <span style="color:#8a929a">clique para ver tudo</span></div>`;
}

export function criarSensores(mapa, { aoClicar }) {
  const grupo = L.layerGroup().addTo(mapa);
  const marcadores = new Map();

  function atualizar(sensores) {
    const vistos = new Set();
    for (const s of sensores) {
      vistos.add(s.id);
      const html = conteudo(s);
      let m = marcadores.get(s.id);
      const icone = () => L.divIcon({ className: `sensor e-${s.estado}`, iconSize: [0, 0], html });
      if (!m) {
        m = L.marker([s.lat, s.lon], { icon: icone(), riseOnHover: true, keyboard: true, title: s.nome }).addTo(grupo);
        m.on("click", () => aoClicar(m._sensorId));
        marcadores.set(s.id, m);
      } else if (m._html !== html) {
        m.setLatLng([s.lat, s.lon]).setIcon(icone());  // só refaz se algo visível mudou
      }
      m._sensorId = s.id;
      m._html = html;
      m.setZIndexOffset(ORDEM_ESTADO[s.estado] * 1000);  // perigo por cima de atenção, por cima de normal
    }
    for (const [id, m] of marcadores) if (!vistos.has(id)) { grupo.removeLayer(m); marcadores.delete(id); }
  }

  // desloc: quanto (px) o centro do mapa fica à direita/abaixo do sensor, para ele não ficar embaixo de um cartão
  function focar(id, desloc = [0, 0], zoom = 14.5) {
    const m = marcadores.get(id);
    if (!m) return;
    const ll = m.getLatLng();
    const z = Math.max(mapa.getZoom(), zoom);
    const p = mapa.project(ll, z).add(desloc);
    mapa.flyTo(mapa.unproject(p, z), z, { duration: .6 });
  }

  return { atualizar, focar };
}
