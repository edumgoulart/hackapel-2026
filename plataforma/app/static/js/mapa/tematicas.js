// Camadas dos botões do topo (2024, cotas, mapa de risco, saúde, onde faltam sensores).
// Cada uma só é baixada na primeira vez que liga; depois liga e desliga sem pedir nada.
import { TEMATICAS } from "../config.js";
import { api } from "../api.js";
import { esc } from "../util.js";

const CHAVE = "pelotas.camadas";

function pontos(tipo, dados, def) {
  const lista = Array.isArray(dados) ? dados.map(p => ({ p, ll: [p.lat, p.lon] }))
    : dados.features.map(f => ({ p: f.properties, ll: [f.geometry.coordinates[1], f.geometry.coordinates[0]] }));
  return L.layerGroup(lista.map(({ p, ll }) => {
    const html = tipo === "saude" ? `<div class="saude-ic">+</div>`
      : tipo === "escola" ? `<div class="escola-ic${p.tipo === "Faculdade" || p.tipo === "Ensino técnico" ? " fac" : ""}"></div>`
      : `<div class="sugestao p${p.prioridade}">${p.prioridade}</div>`;
    const tam = tipo === "saude" ? 18 : tipo === "escola" ? 16 : 26;
    return L.marker(ll, { pane: "rotulos", icon: L.divIcon({ className: "", iconSize: [tam, tam], html }), interactive: true })
      .bindTooltip(def.dica(p), { direction: "top", offset: [0, -10], maxWidth: 300, className: "dica-larga" });
  }));
}

export function criarTematicas(mapa) {
  const salvo = JSON.parse(localStorage.getItem(CHAVE) || "null");
  const daSim = new Set(TEMATICAS.filter(t => t.soSimulacao).map(t => t.id));  // ligadas só pela aba Simular
  const ligadas = new Set((salvo ?? TEMATICAS.filter(t => t.padrao).map(t => t.id)).filter(id => !daSim.has(id)));
  const camadas = new Map();

  async function camada(def) {
    if (camadas.has(def.id)) return camadas.get(def.id);
    const dados = await api.camada(def.url);
    const c = def.pontos ? pontos(def.pontos, dados, def)
      : L.geoJSON(dados, { pane: "tematicas", style: f => typeof def.estilo === "function" ? def.estilo(f.properties) : def.estilo,
          onEachFeature: (f, l) => l.bindTooltip(def.dica(f.properties), { sticky: true }) });
    camadas.set(def.id, c);
    return c;
  }

  async function ligar(id, quer) {
    const def = TEMATICAS.find(t => t.id === id);
    quer ? ligadas.add(id) : ligadas.delete(id);
    localStorage.setItem(CHAVE, JSON.stringify([...ligadas].filter(id => !daSim.has(id))));
    const c = await camada(def);
    if (ligadas.has(id)) c.addTo(mapa); else mapa.removeLayer(c);
  }

  // as que já começam ligadas
  for (const id of ligadas) if (TEMATICAS.some(t => t.id === id)) ligar(id, true).catch(() => {});

  return { ligar, ligada: id => ligadas.has(id), defs: TEMATICAS };
}

export { esc };
