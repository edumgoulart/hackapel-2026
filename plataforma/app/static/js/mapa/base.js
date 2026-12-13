// Mapa base: sem fundo em quadradinhos. Tudo é vetor carregado uma vez e desenhado em canvas;
// o zoom só muda a escala (e troca classes de rótulo), nada é baixado de novo.
import { LIMITES, INICIO, P } from "../config.js";
import { pega } from "../api.js";
import { NIVEIS_ZOOM, cls, esc } from "../util.js";

// ordem das camadas, de baixo para cima. As BRs passam por cima da água (pontes);
// as manchas de risco ficam abaixo dos rios para o rio continuar visível; sensores no markerPane (600).
const PANES = { cidade: 290, agua: 300, tematicas: 320, ruas: 330, zonas: 340, bairros: 345, atencao: 355, perigo: 358, alagado: 362, simulacao: 363, compara: 364,
  regiao: 380, rios: 420, vias: 430, contorno: 440, rotulos: 450, vento: 560 };

export function criarMapa(elemento) {
  L.Canvas.prototype.options.padding = 0.5;  // o canvas cobre 2x a tela: arrastar não mostra borda em branco
  const limites = L.latLngBounds(LIMITES);
  const mapa = L.map(elemento, { preferCanvas: true, zoomControl: false, zoomSnap: 0.5, zoomDelta: 0.5,
    wheelPxPerZoomLevel: 100, maxZoom: 17, maxBounds: limites, maxBoundsViscosity: 1 });
  const zoomMinimo = () => mapa.setMinZoom(Math.ceil(mapa.getBoundsZoom(limites, true) * 2) / 2);
  zoomMinimo();
  mapa.setView(INICIO.centro, window.innerWidth < 720 ? INICIO.zoom - 1 : INICIO.zoom);
  mapa.on("resize", zoomMinimo);
  for (const [n, z] of Object.entries(PANES)) mapa.createPane(n).style.zIndex = z;
  mapa.attributionControl.setPrefix(false).addAttribution(
    "© OpenStreetMap · canais: GeoPelotas · relevo: MDT LIDAR 2015 · vento: DC-RS, METAR, Open-Meteo");

  document.head.insertAdjacentHTML("beforeend",
    `<style>${NIVEIS_ZOOM.map(n => `.ate-${cls(n)} .zmin-${cls(n)}{display:none}`).join("")}</style>`);
  const marcarZoom = () => {
    const z = mapa.getZoom(), c = mapa.getContainer();
    for (const n of NIVEIS_ZOOM) c.classList.toggle(`ate-${cls(n)}`, z < n);
  };
  mapa.on("zoomend", marcarZoom);
  marcarZoom();
  return mapa;
}

const rotulo = (latlng, html, classe = "") => L.marker(latlng, { pane: "rotulos", interactive: false,
  icon: L.divIcon({ className: classe, iconSize: [0, 0], html }) });

export function carregarBase(mapa) {
  // ---------- cidade: área urbana, bairros e regiões ----------
  const cidade = L.geoJSON(null, { pane: "cidade", interactive: false,
    style: { color: P.cidade, weight: 1, fillColor: P.cidade, fillOpacity: 1 } }).addTo(mapa);
  const bairros = L.geoJSON(null, { pane: "bairros", style: { color: "#b9b4ab", weight: .8, opacity: .9, fill: false, dashArray: "3 3" },
    onEachFeature: (f, l) => l.bindTooltip(`<b>${esc(f.properties.nome)}</b><br>região ${esc(f.properties.regiao)}`, { sticky: true }) }).addTo(mapa);
  const regioes = L.geoJSON(null, { pane: "bairros", interactive: false, style: { color: "#6b6458", weight: 1.6, opacity: .7, fill: false } }).addTo(mapa);
  const nomes = L.layerGroup().addTo(mapa);
  pega("/api/camadas/bairros").then(g => {
    cidade.addData(g); bairros.addData(g);
    for (const f of g.features)
      rotulo([f.properties.rot_lat, f.properties.rot_lon], `<div class="lugar bairro">${esc(f.properties.nome)}</div>`, "zmin-14").addTo(nomes);
  });
  pega("/api/camadas/regioes").then(g => {
    regioes.addData(g);
    for (const f of g.features)
      rotulo([f.properties.rot_lat, f.properties.rot_lon], `<div class="lugar regiao">${esc(f.properties.nome)}</div>`, "zmin-11_5").addTo(nomes);
  });

  // ---------- ruas: só de perto (entram e saem uma vez ao cruzar o zoom 12,5), mais grossas de perto ----------
  const largura = (f, z) => (f.properties.classe === "terciaria" ? 1.2 : 0) + (z >= 16 ? 4 : z >= 15 ? 3 : z >= 14 ? 2 : z >= 13 ? 1.2 : .7);
  const ruasBorda = L.geoJSON(null, { pane: "ruas", interactive: false,
    style: f => ({ color: "#dedbd5", weight: largura(f, mapa.getZoom()) + 1.4, lineCap: "round", lineJoin: "round" }) });
  const ruasMeio = L.geoJSON(null, { pane: "ruas",
    style: f => ({ color: "#fff", weight: largura(f, mapa.getZoom()), lineCap: "round", lineJoin: "round" }),
    onEachFeature: (f, l) => f.properties.nome && l.bindTooltip(esc(f.properties.nome), { sticky: true, opacity: .9 }) });
  const ruas = L.layerGroup([ruasBorda, ruasMeio]);
  let ruasNoMapa = false;
  const ajustarRuas = () => {
    const z = mapa.getZoom(), quer = z >= 12.5;
    if (quer !== ruasNoMapa) { quer ? ruas.addTo(mapa) : mapa.removeLayer(ruas); ruasNoMapa = quer; }
    if (quer) { ruasBorda.setStyle(f => ({ weight: largura(f, z) + 1.4 })); ruasMeio.setStyle(f => ({ weight: largura(f, z) })); }
  };
  mapa.on("zoomend", ajustarRuas);
  pega("/api/camadas/ruas").then(g => { ruasBorda.addData(g); ruasMeio.addData(g); ajustarRuas(); });

  // ---------- água: tudo da mesma cor, muda a grossura ----------
  const agua = L.geoJSON(null, { pane: "agua", style: { color: P.agua, weight: 1, fillColor: P.agua, fillOpacity: 1 },
    onEachFeature: (f, l) => f.properties.nome && l.bindTooltip(esc(f.properties.nome), { sticky: true }) }).addTo(mapa);
  const regiao = L.geoJSON(null, { pane: "regiao", interactive: false,
    style: f => ({ color: P.agua, weight: f.properties.tipo === "river" ? 3 : 1.6, opacity: 1, lineCap: "round" }) }).addTo(mapa);
  pega("/api/camadas/agua").then(g => agua.addData(g));
  pega("/api/camadas/rios_regiao").then(g => regiao.addData(g));

  const estiloRio = f => {
    const p = f.properties, rib = p.classe === "ribeirinho";
    return { pane: "rios", color: P.agua, opacity: 1, lineCap: "round", lineJoin: "round",
      weight: rib ? (p.tipo === "river" || /Pelotas|Gonçalo|Fragata/.test(p.nome) ? 4.5 : p.km >= 5 ? 3 : 2)
                  : (p.fonte === "GeoPelotas" ? 2.6 : 1.8) };
  };
  const dicaRio = p => `<b>${esc(p.nome || "(sem nome)")}</b><br>${esc(p.tipo_pt)}${p.km ? ` · ${String(p.km).replace(".", ",")} km` : ""}<br>
    <small>${p.fonte === "GeoPelotas" ? "Prefeitura (GeoPelotas)" : "OpenStreetMap"}</small>`;
  const rios = L.geoJSON(null, { style: estiloRio, onEachFeature: (f, l) => {
    l.bindTooltip(dicaRio(f.properties), { sticky: true });
    l.on("mouseover", () => l.setStyle({ weight: estiloRio(f).weight + 3 }));
    l.on("mouseout", () => l.setStyle(estiloRio(f)));
  } }).addTo(mapa);
  const nomesRios = L.layerGroup().addTo(mapa);
  pega("/api/camadas/cursos_dagua").then(g => { rios.addData(g); nomearRios(g, nomesRios); });
  for (const [n, lat, lon] of [["Lagoa dos Patos", -31.84, -52.08], ["Lagoa Pequena", -31.60, -52.03]])
    L.tooltip({ permanent: true, direction: "center", className: "nome-agua", interactive: false }).setLatLng([lat, lon]).setContent(n).addTo(nomesRios);

  // ---------- BRs em cinza escuro (por cima da água) e avenidas ----------
  const estiloVia = f => {
    const c = f.properties.classe, z = mapa.getZoom();
    if (c === "br") return { pane: "vias", color: P.br, weight: z >= 13 ? 4 : 3, opacity: 1, lineCap: "round" };
    return { pane: "vias", color: P.via, weight: c === "principal" ? (z >= 13 ? 3.5 : 2.4) : (z >= 13 ? 2.4 : 1.6),
      opacity: c === "principal" || z >= 12.5 ? 1 : 0 };
  };
  const bordaVia = f => {
    const c = f.properties.classe, z = mapa.getZoom();
    return { pane: "vias", color: c === "br" ? P.brBorda : P.viaBorda, weight: estiloVia(f).weight + (c === "br" ? 2 : 1.2),
      opacity: c === "secundaria" && z < 12.5 ? 0 : 1, lineCap: "round", interactive: false };
  };
  const viasBorda = L.geoJSON(null, { style: bordaVia, interactive: false }).addTo(mapa);
  const viasMeio = L.geoJSON(null, { style: estiloVia,
    onEachFeature: (f, l) => l.bindTooltip(`<b>${esc(f.properties.ref || f.properties.nome || "via")}</b>${f.properties.ref && f.properties.nome ? "<br>" + esc(f.properties.nome) : ""}`, { sticky: true }) }).addTo(mapa);
  mapa.on("zoomend", () => { viasBorda.setStyle(bordaVia); viasMeio.setStyle(estiloVia); });
  const escudos = L.layerGroup().addTo(mapa);
  pega("/api/camadas/vias").then(g => {
    viasBorda.addData(g); viasMeio.addData(g);
    const maior = {};  // um escudo por BR, no meio do maior trecho
    for (const f of g.features.filter(f => f.properties.classe === "br" && f.properties.ref && !f.properties.ref.includes(";"))) {
      const cs = f.geometry.type === "MultiLineString" ? f.geometry.coordinates.flat() : f.geometry.coordinates;
      if (!maior[f.properties.ref] || cs.length > maior[f.properties.ref].length) maior[f.properties.ref] = cs;
    }
    for (const [ref, cs] of Object.entries(maior)) {
      const [lon, lat] = cs[Math.floor(cs.length / 2)];
      rotulo([lat, lon], `<div class="escudo">${esc(ref)}</div>`).addTo(escudos);
    }
  });

  // ---------- nomes de lugares e contorno do município ----------
  const ZOOM_LUGAR = { city: 10, town: 10, village: 11.5, island: 12, hamlet: 13.5, locality: 14.5 };
  const CSS_LUGAR = { city: "cidade", town: "cidade", village: "vila", hamlet: "vila" };
  const lugares = L.layerGroup().addTo(mapa);
  pega("/api/camadas/lugares").then(g => {
    for (const f of g.features) {
      const t = f.properties.tipo;
      if (["suburb", "neighbourhood"].includes(t) || f.properties.nome === "Pelotas") continue;
      const [lon, lat] = f.geometry.coordinates;
      rotulo([lat, lon], `<div class="lugar ${CSS_LUGAR[t] || ""}">${esc(f.properties.nome)}</div>`, `zmin-${cls(ZOOM_LUGAR[t] ?? 15)}`).addTo(lugares);
    }
  });
  pega("/api/camadas/municipio").then(g => {
    const aneis = g.features.flatMap(f => f.geometry.type === "Polygon" ? [f.geometry.coordinates[0]] : f.geometry.coordinates.map(p => p[0]))
      .map(a => a.map(([lon, lat]) => [lat, lon]));
    L.polygon(aneis, { pane: "contorno", interactive: false, fill: false, color: "#55504a", weight: 1.4, dashArray: "6 4", opacity: .8 }).addTo(mapa);
  });

  // ---------- casas de bombas ----------
  pega("/api/camadas/casas_bombas").then(l => l.forEach(b =>
    L.marker([b.lat, b.lon], { icon: L.divIcon({ className: "", iconSize: [12, 12],
      html: `<div style="width:10px;height:10px;transform:rotate(45deg);background:#fff;border:2px solid ${P.aguaTexto}"></div>` }) })
      .bindTooltip(`<b>${esc(b.nome)}</b><br>casa de bombas<br><small>${esc(b.fonte)}</small>`).addTo(mapa)));
}

function nomearRios(g, camada) {
  const maior = {};
  for (const f of g.features) {
    const p = f.properties;
    if (!p.nome || p.classe !== "ribeirinho" || p.km < 3) continue;
    if (!maior[p.nome] || p.km > maior[p.nome].properties.km) maior[p.nome] = f;
  }
  for (const f of Object.values(maior)) {
    const cs = f.geometry.type === "MultiLineString" ? f.geometry.coordinates.reduce((a, b) => b.length > a.length ? b : a) : f.geometry.coordinates;
    const [lon, lat] = cs[Math.floor(cs.length / 2)];
    const grande = f.properties.km >= 15 || /Gonçalo/.test(f.properties.nome);
    L.tooltip({ permanent: true, direction: "center", className: "nome-rio" + (grande ? "" : " zmin-12_5"), interactive: false })
      .setLatLng([lat, lon]).setContent(esc(f.properties.nome)).addTo(camada);
  }
}

// Estações que medem vento longe de qualquer sensor (Colônia Z3, aeroporto) ganham uma seta própria.
export function criarEstacoesVento(mapa) {
  const camada = L.layerGroup().addTo(mapa);
  return function desenhar(estacoes) {
    camada.clearLayers();
    for (const e of estacoes) {
      const para = (e.dir_graus + 180) % 360, rad = para * Math.PI / 180;
      const comp = Math.min(14 + e.vel_kmh * 0.7, 40), raio = 6, fim = raio + comp;
      const lx = 60 + Math.sin(rad) * (fim + 16), ly = 60 - Math.cos(rad) * (fim + 16);
      L.marker([e.lat, e.lon], { pane: "vento", interactive: false, icon: L.divIcon({ className: "estacao-vento", iconSize: [120, 120], iconAnchor: [60, 60],
        html: `<svg width="120" height="120" viewBox="-60 -60 120 120"><g transform="rotate(${para})">
          <line x1="0" y1="${-raio}" x2="0" y2="${-fim + 6}" stroke="#fff" stroke-width="5" stroke-linecap="round"/>
          <line x1="0" y1="${-raio}" x2="0" y2="${-fim + 6}" stroke="${P.vento}" stroke-width="2.4" stroke-linecap="round"/>
          <polygon points="0,${-fim - 2} -5.5,${-fim + 7} 5.5,${-fim + 7}" fill="${P.vento}"/></g>
          <circle r="4" fill="#fff" stroke="${P.vento}" stroke-width="2"/></svg>
          <span class="r zmin-12_5" style="left:${lx}px;top:${ly}px">${esc(e.de_onde)} ${Math.round(e.vel_kmh)} km/h</span>` }) }).addTo(camada);
    }
  };
}
