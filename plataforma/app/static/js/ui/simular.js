// Aba "Simular" (no lugar do antigo painel dev): o que acontece se chove muito, se um canal sobe ou se a lagoa enche.
// Feita para quem não é técnico: escolhe o caso, arrasta, vê a água no mapa (relevo LIDAR) e quantas casas ela pega.
// Nada é gravado. Os sensores do mapa reagem pela mesma regra do servidor (POST /api/situacao/simulada).
// As manchas vêm prontas da API: por sensor (/api/manchas) ou sem divisão entre sensores (/api/cenarios).
import { ESTADO } from "../config.js";
import { api, pega } from "../api.js";
import { esc, num, inteiro } from "../util.js";

const AGUA = { color: "#2b7fb0", weight: 1.2, opacity: .9, fillColor: "#4fa8d8", fillOpacity: .55, lineJoin: "round" };
const COMPARA = { color: "#1d2329", weight: 1.6, dashArray: "5 4", fill: false };
// rajada em km/h que vem junto (estimativa para a demonstração)
const PRESETS = [{ mm: 30, vento: 40, nome: "Chuva forte" }, { mm: 60, vento: 60, nome: "Temporal" },
                 { mm: 100, vento: 55, nome: "Como 16/08/2026" }, { mm: 150, vento: 90, nome: "Extremo" }];
// Arroio rural (sem LIDAR): em 16/08/2026 a estação da ANA 88851000 (Arroio Pelotas, zona rural) teve ~64 mm
// em 7 h e o arroio subiu ~3 m, com o pico ~4 h depois do pico da chuva. É o único evento medido que temos.
const RURAL = { coef: 3.0 / 64, atraso: 4 };
// Chuva só no Quilombo: fora do LIDAR (o relevo de 50 cm cobre só a área urbana). A água desce pelo
// Arroio Pelotas e chega na parte urbana ~6 h depois (estimativa, a calibrar).
const QUILOMBO = { id: "rural/quilombo", sensor: "quilombo", nome: "No Quilombo (zona rural)", descida_h: 6 };
const VENTO_DIR = 225;  // temporal de sudoeste: é o vento que represa a lagoa
const MAIO_2024 = 3.13;  // régua do Porto, maio de 2024
const CASOS = {
  chuva: { nome: "Chove muito", dica: "num bairro ou na cidade toda",
    ic: `<path d="M7 16a4 4 0 0 1-.6-8 5.5 5.5 0 0 1 10.7-1.2A4 4 0 0 1 17 16"/><path d="M8 19l-1 2M12 19l-1 2M16 19l-1 2"/>` },
  canal: { nome: "Um canal sobe", dica: "escolha um sensor",
    ic: `<path d="M3 17c2 0 2-1.5 4.5-1.5S10 17 12 17s2.5-1.5 4.5-1.5S19 17 21 17"/><path d="M12 13V4M8.5 7.5 12 4l3.5 3.5"/>` },
  lagoa: { nome: "A lagoa enche", dica: "Lagoa dos Patos e São Gonçalo",
    ic: `<path d="M3 12c2 0 2-1.5 4.5-1.5S10 12 12 12s2.5-1.5 4.5-1.5S19 12 21 12"/><path d="M3 17c2 0 2-1.5 4.5-1.5S10 17 12 17s2.5-1.5 4.5-1.5S19 17 21 17"/>` },
};
const cm10 = m => Math.floor(m * 10 + 1e-6) * 10;  // as manchas vêm de 10 em 10 cm; arredonda para baixo
const rampa = (t, a) => Math.max(0, Math.min(1, t / a));
// Margem do canal na chuva: o terreno a até 20 cm do fundo (várzea do Arroio Pelotas, beiras de canal) o LIDAR não
// separa da água, e ele já fica molhado com vento e lagoa. Não conta como alagamento: a mancha e as casas da chuva
// são só o que a água pega ALÉM disso. Sem isso, 25 mm "alagavam" 1,7 km² de banhado de uma vez.
const MARGEM = 0.2;
const svg = d => `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
  stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;

export function criarSimulacao(mapa, { aoMudar, aoAbrir, tematicas }) {
  const el = document.getElementById("sim"), botao = document.getElementById("btn-sim"), faixa = document.getElementById("faixa-sim");
  const st = {
    aberto: false, mini: false, modo: null, comparar: false, parametros: {},
    chuva: { area: "cidade/canais", mm: 60, horas: 3, vento: 60 },
    canal: { id: null, nivel: 1 },
    lagoa: { nivel: 2, semDique: false, decreto: false },
  };
  let situacao = null, real = null, cenarios = null, curvaCanal = null, camada = null, chaveAtual = null, pedido = 0;
  let compara = null, play = null, adiado = null;

  // ---------- dados ----------
  const canais = () => (situacao?.sensores || []).filter(s => s.modelo === "canal" && s.mede_nivel);
  const cenario = id => cenarios?.find(c => c.id === id);
  const naCurva = (curva, cm) => curva?.find(p => Math.round(p.nivel_m * 100) === cm);
  const par = k => st.parametros[k] ?? situacao?.parametros?.[k];

  // ---------- chuva: uma linha do tempo só ----------
  // A chuva cai durante o "atraso" do canal; cada sensor sobe com o seu tipo: canal (coeficiente da previsão),
  // lagoa (mais devagar), arroio rural sem modelo (16/08). Mesma conta da previsão (app/previsao.py), então
  // nível de agora + o que a previsão ainda soma = subida total: os alertas e o mapa contam a mesma história.
  const quilombo = () => st.chuva.area === QUILOMBO.id;
  const sensorReal = id => (real || situacao)?.sensores.find(s => s.id === id);
  const areaMancha = () => quilombo() ? cenarios?.find(c => c.tipo === "bacia" && c.nome === sensorReal(QUILOMBO.sensor)?.subbacia)?.id
    : st.chuva.area;
  function tipoChuva(s) {
    if (s.modelo === "lagoa") return { coef: par("coef_chuva_lagoa_m_mm"), atraso: par("atraso_chuva_lagoa_h") };
    if (s.modelo === "canal") return { coef: par("coef_chuva_canal_m_mm"), atraso: par("atraso_chuva_canal_h") };
    return RURAL;
  }
  function subidaChuva() {  // a da mancha: os canais da área (no Quilombo, a água que chega na cidade)
    const { mm, horas } = st.chuva, t = quilombo() ? horas - QUILOMBO.descida_h : horas;
    return par("coef_chuva_canal_m_mm") * mm * rampa(t, par("atraso_chuva_canal_h"));
  }
  function efeitoChuva() {  // { id: ajuste } para a regra do servidor
    const { mm, horas: t, vento } = st.chuva, dur = par("atraso_chuva_canal_h"), out = {};
    const todos = (real || situacao)?.sensores || [];
    const chove = new Set(quilombo() ? [QUILOMBO.sensor] : cenario(st.chuva.area)?.sensores || []);
    const desce = new Set(quilombo() ? todos.filter(s => s.modelo === "canal" && s.subbacia === sensorReal(QUILOMBO.sensor)?.subbacia).map(s => s.id) : []);
    for (const s of todos) {
      const aj = { vento_kmh: Math.round(vento * 0.55), rajada_kmh: vento, dir_graus: VENTO_DIR };
      let t2 = null;
      if (chove.has(s.id)) { t2 = t; aj.chuva_24h_mm = Math.round(mm * rampa(t, dur)); }
      else if (desce.has(s.id)) t2 = t - QUILOMBO.descida_h;  // não choveu ali: a água vem de cima
      if (t2 != null && s.mede_nivel && s.nivel_m != null) {
        const k = tipoChuva(s), sobe = k.coef * mm * rampa(t2, k.atraso);
        aj.nivel_m = s.nivel_m + sobe;
        aj.variacao_cm_h = t2 > 0 && t2 < k.atraso ? k.coef * mm / k.atraso * 100 : 0;
        aj.chuva_prev_mm = t2 > -par("horizonte_perigo_h") ? mm * (1 - rampa(t2, k.atraso)) : 0;  // o que ainda vai chegar
      }
      out[s.id] = aj;
    }
    return out;
  }

  // o que desenhar agora: { url, curva, cm, chave }
  function alvo() {
    if (st.modo === "lagoa") {
      const id = st.lagoa.semDique ? "lagoa/sem_dique" : "lagoa/com_dique", cm = cm10(st.lagoa.nivel);
      return { url: `/api/cenarios/mancha?id=${encodeURIComponent(id)}&cm=${cm}`, ponto: naCurva(cenario(id)?.curva, cm), chave: `${id}@${cm}` };
    }
    if (st.modo === "canal" && st.canal.id) {
      const cm = cm10(st.canal.nivel);
      return { url: `/api/manchas/${encodeURIComponent(st.canal.id)}/${cm}`, ponto: naCurva(curvaCanal?.curva, cm), chave: `${st.canal.id}@${cm}` };
    }
    if (st.modo === "chuva") {
      const cm = cm10(subidaChuva()), id = areaMancha(), base = Math.round(MARGEM * 100);
      if (cm <= base || !id) return { ponto: null, chave: "nada" };
      const p = naCurva(cenario(id)?.curva, cm), b = naCurva(cenario(id)?.curva, base) || {};
      const ponto = p && Object.fromEntries(["casas", "escolas", "saude", "area_km2"].map(k => [k, Math.max(0, (p[k] || 0) - (b[k] || 0))]));
      return { url: `/api/cenarios/mancha?id=${encodeURIComponent(id)}&cm=${cm}&menos=${base}`, ponto, chave: `${id}@${cm}-${base}` };
    }
    return { ponto: null, chave: "nada" };
  }

  // ---------- mapa ----------
  async function desenharMancha() {
    const a = alvo();
    if (a.chave === chaveAtual) return;
    chaveAtual = a.chave;
    const meu = ++pedido;
    if (!a.url || !a.ponto?.casas && !a.ponto?.area_km2) { tirarMancha(); return; }
    let g;
    try { g = await pega(a.url, { guardar: true }); } catch { if (meu === pedido) tirarMancha(); return; }
    if (meu !== pedido || !st.aberto) return;
    const nova = g.geometry ? L.geoJSON(g, { pane: "simulacao", style: () => AGUA, interactive: false }).addTo(mapa) : null;
    if (camada) mapa.removeLayer(camada);  // troca sem piscar: a nova entra antes
    camada = nova;
  }
  function tirarMancha() { if (camada) { mapa.removeLayer(camada); camada = null; } }

  async function ligarComparacao(quer) {
    if (quer && !compara) {
      try { compara = L.geoJSON(await api.camada("/api/camadas/alagadas_2024"), { pane: "compara", style: () => COMPARA, interactive: false }); }
      catch { return; }
    }
    if (compara) quer ? compara.addTo(mapa) : mapa.removeLayer(compara);
  }

  // ---------- tela ----------
  const campo = (k, nome, min, max, passo, valor, marcas = "") => `<label class="sim-campo"><span>${nome}</span>
    <output data-out="${k}"></output><div class="sim-regua"><input type="range" data-campo="${k}" min="${min}" max="${max}"
    step="${passo}" value="${valor}">${marcas}</div></label>`;
  const marca = (v, min, max, txt, cls = "") => v == null || v < min || v > max ? "" :
    `<i class="marca ${cls}" style="--x:${(v - min) / (max - min)}"><span>${txt}</span></i>`;

  function controles() {
    if (st.modo === "chuva") {
      const bacias = (cenarios || []).filter(c => c.tipo === "bacia");
      return `<p class="sim-passo"><b>1</b> Onde chove</p>
        <select class="sim-sel" data-campo="area"><option value="cidade/canais">Na cidade toda</option>
          ${bacias.map(b => `<option value="${b.id}" ${b.id === st.chuva.area ? "selected" : ""}>${esc(b.nome)}</option>`).join("")}
          ${sensorReal(QUILOMBO.sensor) ? `<option value="${QUILOMBO.id}" ${quilombo() ? "selected" : ""}>${QUILOMBO.nome}</option>` : ""}</select>
        <p class="sim-passo"><b>2</b> Quanto chove</p>
        <div class="sim-pilulas">${PRESETS.map(p => `<button class="pilula" data-mm="${p.mm}" data-vento="${p.vento}">${p.nome}<small>${p.mm} mm</small></button>`).join("")}</div>
        ${campo("mm", "Chuva", 0, 200, 5, st.chuva.mm)}
        ${campo("vento", "Rajadas de vento", 0, 120, 5, st.chuva.vento)}
        <p class="sim-passo"><b>3</b> Quanto tempo depois</p>
        <div class="sim-tempo"><button class="sim-play" data-acao="play" aria-label="Passar o tempo">${svg('<path d="M8 5v14l11-7z"/>')}</button>
          ${campo("horas", "Depois de", 0, 12, 1, st.chuva.horas)}</div>`;
    }
    if (st.modo === "canal") {
      const lista = canais(), s = lista.find(x => x.id === st.canal.id), lim = curvaCanal?.nivel_limite_m;
      const cota = s?.cota_perigo_m;
      return `<p class="sim-passo"><b>1</b> Qual canal <small>ou clique num sensor no mapa</small></p>
        <select class="sim-sel" data-campo="canal">${lista.map(x => `<option value="${x.id}" ${x.id === st.canal.id ? "selected" : ""}>${esc(x.nome)}</option>`).join("")}</select>
        <p class="sim-passo"><b>2</b> Quanto a água sobe</p>
        ${campo("nivel", "Acima do normal", 0.1, 3, 0.1, st.canal.nivel,
          marca(cota, 0.1, 3, "cota de inundação") + (lim != null && lim < 3 ? marca(lim, 0.1, 3, "bacia", "lim") : ""))}`;
    }
    if (st.modo === "lagoa") {
      return `<p class="sim-passo"><b>1</b> Nível da lagoa <small>na régua do Porto</small></p>
        ${campo("lagoa", "Nível", 0.5, 4, 0.1, st.lagoa.nivel, marca(MAIO_2024, 0.5, 4, "maio/2024"))}
        <p class="sim-passo"><b>2</b> E se…</p>
        <label class="sim-check"><input type="checkbox" data-campo="semDique" ${st.lagoa.semDique ? "checked" : ""}>
          <span><b>o dique falhar?</b><small>a água entra também nas áreas protegidas pelo dique</small></span></label>
        <label class="sim-check"><input type="checkbox" data-campo="decreto" ${st.lagoa.decreto ? "checked" : ""}>
          <span><b>Mostrar as áreas do decreto</b><small>terreno abaixo de 2 m e 4 m (Decreto 7.072/2025)</small></span></label>`;
    }
    return `<p class="sim-vazio">Escolha um caso acima.</p>`;
  }

  function desenhar() {
    el.classList.toggle("aberto", st.aberto);
    el.classList.toggle("recolhida", st.mini);
    botao.hidden = st.aberto;
    faixa.hidden = !st.aberto;
    document.body.classList.toggle("simulando", st.aberto);
    if (!st.aberto) return;
    el.innerHTML = `<div class="sim-cab">
        <div class="sim-tit"><h2>Simular</h2><p>O que acontece se…</p></div>
        <button class="sim-ic" data-acao="mini" title="${st.mini ? "Abrir" : "Minimizar"}" aria-label="${st.mini ? "Abrir" : "Minimizar"}">
          ${svg(st.mini ? '<path d="M6 15l6-6 6 6"/>' : '<path d="M6 9l6 6 6-6"/>')}</button>
        <button class="sim-ic" data-acao="fechar" title="Sair da simulação" aria-label="Sair da simulação">${svg('<path d="M6 6l12 12M18 6 6 18"/>')}</button>
      </div>
      <p class="sim-resumo" data-out="resumo"></p>
      <div class="sim-corpo">
        <div class="sim-casos">${Object.entries(CASOS).map(([k, c]) => `<button class="sim-caso ${st.modo === k ? "ativo" : ""}" data-modo="${k}">
          ${svg(c.ic)}<b>${c.nome}</b><small>${c.dica}</small></button>`).join("")}</div>
        <div class="sim-ctl">${controles()}</div>
        <p class="sim-nota" data-out="nota"></p>
        <div class="sim-res" ${st.modo ? "" : "hidden"}>
          <div class="sim-grande"><b data-out="casas">—</b><span>casas com água</span></div>
          <div class="sim-miudos"><span><b data-out="escolas">—</b> escolas</span><span><b data-out="saude">—</b> postos de saúde</span>
            <span><b data-out="area">—</b> km²</span></div>
          <div class="sim-alertas" data-out="alertas"></div>
        </div>
        <div class="sim-leg"><span><i class="agua"></i>água na simulação (relevo LIDAR)</span>
          <label class="sim-check leve"><input type="checkbox" data-campo="comparar" ${st.comparar ? "checked" : ""}>
            <span><i class="contorno"></i>comparar com o que alagou em 2024</span></label></div>
        <details class="sim-avancado"><summary>Avançado</summary>
          <p class="sim-nota">Números da previsão (para o time, não para a banca). Valem para a chuva e para os alertas.</p>
          ${campo("coef", "Canal: cada 10 mm de chuva sobem (cm)", 0, 30, 1, par("coef_chuva_canal_m_mm") * 1000)}
          ${campo("atraso", "Canal: a chuva chega em (h)", 0.5, 12, 0.5, par("atraso_chuva_canal_h"))}
        </details>
      </div>`;
    atualizar();
  }

  // só os números e o mapa (redesenhar tiraria o controle da mão de quem está arrastando)
  function atualizar() {
    if (!st.aberto) return;
    const out = k => el.querySelector(`[data-out="${k}"]`), pôr = (k, v) => { const o = out(k); if (o) o.innerHTML = v; };
    pôr("mm", `${st.chuva.mm} mm`);
    pôr("vento", `${st.chuva.vento} km/h`);
    pôr("horas", st.chuva.horas ? `${st.chuva.horas} h` : "agora");
    pôr("nivel", `+${num(st.canal.nivel, 1)} m`);
    pôr("lagoa", `${num(st.lagoa.nivel, 1)} m`);
    pôr("coef", `${num(par("coef_chuva_canal_m_mm") * 1000, 0)} cm`);
    pôr("atraso", `${num(par("atraso_chuva_canal_h"), 1)} h`);

    const a = alvo(), p = a.ponto;
    pôr("casas", p ? inteiro(p.casas) : "0");
    pôr("escolas", p ? inteiro(p.escolas) : "0");
    pôr("saude", p ? inteiro(p.saude) : "0");
    pôr("area", p ? num(p.area_km2, 1) : "0");
    pôr("nota", nota(p));
    pôr("resumo", resumo(p));
    pôr("alertas", alertas());
    desenharMancha();
  }

  function nota(p) {
    if (st.modo === "chuva") {
      const sobe = subidaChuva(), conta = `Estimativa: cada 10 mm de chuva fazem o canal subir ~${num(par("coef_chuva_canal_m_mm") * 1000, 0)} cm, em ~${num(par("atraso_chuva_canal_h"), 0)} h (a calibrar com as estações novas).`;
      if (quilombo()) {
        const t = st.chuva.horas, q = sensorReal(QUILOMBO.sensor), k = q ? tipoChuva(q) : RURAL;
        const lá = `No Quilombo o arroio sobe ~${num(k.coef * st.chuva.mm * rampa(t, k.atraso), 1)} m (como em 16/08/2026: 64 mm, +3 m). O Quilombo fica fora do LIDAR: ali só a estação mostra.`;
        return t < QUILOMBO.descida_h ? `${lá} A água leva ~${QUILOMBO.descida_h} h para descer o Arroio Pelotas até a cidade (estimativa).`
          : `${lá} Na cidade, o Arroio Pelotas sobe ~${num(sobe, 1)} m sem ter chovido aqui.`;
      }
      const area = st.chuva.area === "cidade/canais" ? "em todos os canais da cidade" : `nos canais da ${cenario(st.chuva.area)?.nome || "bacia"}`;
      return cm10(sobe) <= MARGEM * 100 ? `A água sobe ~${num(sobe, 1)} m ${area} e fica no canal e na margem baixa. ${conta}`
        : `A água sobe ~${num(sobe, 1)} m ${area} e passa da margem baixa (os primeiros ${num(MARGEM * 100, 0)} cm, que o LIDAR não separa da água, não contam). ${conta}`;
    }
    if (st.modo === "canal") {
      const lim = curvaCanal?.nivel_limite_m;
      if (p?.da_bacia) return `Passou do trecho deste sensor: a partir de ${num(lim, 1)} m a água transborda e o mapa mostra a bacia inteira nesse nível.`;
      if (lim != null && lim < 3) return `Até ${num(lim, 1)} m a água fica no trecho deste sensor; acima disso, ela se espalha pela bacia.`;
      return "A água sobe por igual no trecho deste sensor (até 1,5 km de canal para cada lado).";
    }
    if (st.modo === "lagoa") {
      const ref = st.lagoa.nivel >= MAIO_2024 - 0.05 ? ` Em maio de 2024 a lagoa chegou a ${num(MAIO_2024)} m.` : "";
      return (st.lagoa.semDique ? "Sem o dique: a água também entra nas áreas que ele protege." :
        "Com o dique de pé e as casas de bombas funcionando.") + ref;
    }
    return "";
  }

  function resumo(p) {
    const casas = p ? `${inteiro(p.casas)} casas` : "0 casas";
    if (st.modo === "chuva") return `${st.chuva.mm} mm${quilombo() ? " no Quilombo" : ""}, ${st.chuva.horas} h depois · ${casas}`;
    if (st.modo === "canal") return `Canal +${num(st.canal.nivel, 1)} m · ${casas}`;
    if (st.modo === "lagoa") return `Lagoa a ${num(st.lagoa.nivel, 1)} m${st.lagoa.semDique ? " sem dique" : ""} · ${casas}`;
    return "Escolha um caso";
  }

  function alertas() {
    const l = (situacao?.sensores || []).filter(s => s.estado === "perigo" || s.estado === "atencao")
      .sort((a, b) => (a.estado === "perigo" ? 0 : 1) - (b.estado === "perigo" ? 0 : 1));
    if (!st.modo || !situacao?.ajustado) return "";
    if (!l.length) return `<p class="sim-ok">A plataforma não daria nenhum alerta.</p>`;
    return `<p class="sim-tit-al">A plataforma avisaria</p>${l.slice(0, 5).map(s => `<p class="sim-al" style="--cor:${ESTADO[s.estado].cor}">
      <i></i><span><b>${esc(s.curto)}</b> ${esc(s.motivo || ESTADO[s.estado].texto)}</span></p>`).join("")}
      ${l.length > 5 ? `<p class="sim-ok">e mais ${l.length - 5}</p>` : ""}`;
  }

  // ---------- o que muda ----------
  function mudou({ tudo = false, regra = true } = {}) {
    tudo ? desenhar() : atualizar();
    if (regra) { clearTimeout(adiado); adiado = setTimeout(aoMudar, 150); }
  }

  async function escolherCanal(id) {
    st.canal.id = id;
    curvaCanal = null;
    // o canal escolhido fora da tela (ou atrás do painel): o mapa vai até ele
    const s = canais().find(x => x.id === id);
    if (s) {
      const p = mapa.latLngToContainerPoint([s.lat, s.lon]), t = mapa.getSize(), esq = el.offsetWidth + 40;
      if (p.x < esq || p.x > t.x - 40 || p.y < 60 || p.y > t.y - 60)
        mapa.panTo(mapa.containerPointToLatLng(mapa.latLngToContainerPoint([s.lat, s.lon]).subtract([esq / 2, 0])));
    }
    try { curvaCanal = await api.curva(id); } catch { /* sensor sem mancha */ }
    mudou({ tudo: true });
  }

  async function modo(m) {
    pararPlay();
    st.modo = m;
    if (m === "canal" && !st.canal.id) {
      const l = canais();
      return escolherCanal((l.find(s => s.estado !== "sem_dado" && s.cota_perigo_m != null) || l[0])?.id);
    }
    if (m === "canal" && st.canal.id && !curvaCanal) return escolherCanal(st.canal.id);
    mudou({ tudo: true });
  }

  function pararPlay() { clearInterval(play); play = null; el.querySelector(".sim-play")?.classList.remove("ativo"); }
  function tocar() {
    if (play) return pararPlay();
    st.chuva.horas = 0;
    el.querySelector(".sim-play")?.classList.add("ativo");
    const i = el.querySelector('[data-campo="horas"]');
    play = setInterval(() => {
      st.chuva.horas += 1;
      if (i) i.value = st.chuva.horas;
      mudou();
      if (st.chuva.horas >= 12) pararPlay();
    }, 900);
    mudou();
  }

  el.addEventListener("input", ev => {
    const k = ev.target.dataset.campo;
    if (!k || ev.target.type !== "range") return;
    const v = +ev.target.value;
    if (k === "mm") st.chuva.mm = v;
    if (k === "horas") { pararPlay(); st.chuva.horas = v; }
    if (k === "vento") st.chuva.vento = v;
    if (k === "nivel") st.canal.nivel = v;
    if (k === "lagoa") st.lagoa.nivel = v;
    if (k === "coef") st.parametros.coef_chuva_canal_m_mm = v / 1000;
    if (k === "atraso") st.parametros.atraso_chuva_canal_h = v;
    mudou();
  });
  el.addEventListener("change", ev => {
    const k = ev.target.dataset.campo;
    if (k === "area") {
      st.chuva.area = ev.target.value;
      if (quilombo() && st.chuva.horas < QUILOMBO.descida_h) {  // pula para quando a água chega na cidade
        st.chuva.horas = QUILOMBO.descida_h + 3; const i = el.querySelector('[data-campo="horas"]'); if (i) i.value = st.chuva.horas;
      }
      mudou();
    }
    if (k === "canal") escolherCanal(ev.target.value);
    if (k === "semDique") { st.lagoa.semDique = ev.target.checked; mudou(); }
    if (k === "decreto") {
      st.lagoa.decreto = ev.target.checked;
      for (const id of ["cota2", "cota4"]) tematicas.ligar(id, st.lagoa.decreto).catch(() => {});
    }
    if (k === "comparar") { st.comparar = ev.target.checked; ligarComparacao(st.comparar); }
  });
  el.addEventListener("click", ev => {
    const b = ev.target.closest("[data-acao], [data-modo], [data-mm]");
    if (!b) { if (st.mini && ev.target.closest(".sim-cab, .sim-resumo")) { st.mini = false; desenhar(); } return; }
    if (b.dataset.modo) return modo(b.dataset.modo);
    if (b.dataset.mm) {
      st.chuva.mm = +b.dataset.mm; st.chuva.vento = +b.dataset.vento;
      for (const k of ["mm", "vento"]) { const i = el.querySelector(`[data-campo="${k}"]`); if (i) i.value = st.chuva[k]; }
      return mudou();
    }
    const acao = b.dataset.acao;
    if (acao === "fechar") return abrir(false);
    if (acao === "mini") { st.mini = !st.mini; return desenhar(); }
    if (acao === "play") return tocar();
  });

  async function abrir(quer) {
    st.aberto = quer;
    pararPlay();
    if (quer) {
      aoAbrir?.();
      try { cenarios = await pega("/api/cenarios"); } catch { cenarios = cenarios || []; }
      if (st.comparar) ligarComparacao(true);
      if (st.lagoa.decreto) for (const id of ["cota2", "cota4"]) tematicas.ligar(id, true).catch(() => {});
    } else {
      tirarMancha(); chaveAtual = null;
      ligarComparacao(false);
      for (const id of ["cota2", "cota4"]) tematicas.ligar(id, false).catch(() => {});
    }
    desenhar();
    aoMudar();
  }
  botao.addEventListener("click", () => abrir(true));
  faixa.querySelector("button").addEventListener("click", () => abrir(false));
  document.addEventListener("keydown", ev => {
    if (ev.key === "D" && ev.shiftKey && !ev.target.closest("input, select, textarea")) abrir(!st.aberto);
  });

  return {
    get aberto() { return st.aberto; },
    // vento simulado para as setas soltas (estação da Z3), só no caso da chuva
    get vento() {
      if (!st.aberto || st.modo !== "chuva") return null;
      const d = VENTO_DIR;
      return { vel_kmh: Math.round(st.chuva.vento * 0.55), dir_graus: d, de_onde: ["N", "NE", "L", "SE", "S", "SO", "O", "NO"][Math.round(d / 45) % 8] };
    },
    // pedido para a regra do servidor: os sensores do mapa ficam como ficariam no caso simulado
    get ajustes() {
      if (!st.aberto || !st.modo || !situacao) return null;
      const sensores = {};
      if (st.modo === "lagoa")
        for (const s of (real || situacao).sensores.filter(s => s.modelo === "lagoa")) sensores[s.id] = { nivel_m: st.lagoa.nivel, variacao_cm_h: 0 };
      if (st.modo === "canal") {
        const s = sensorReal(st.canal.id);
        if (s?.normal_m != null) sensores[s.id] = { nivel_m: s.normal_m + st.canal.nivel, variacao_cm_h: 0 };
      }
      if (st.modo === "chuva") Object.assign(sensores, efeitoChuva());
      return { sensores, parametros: st.parametros };
    },
    receber(sit) {
      situacao = sit;
      if (!sit.ajustado) real = sit;  // a base da simulação é o nível de verdade, não o já simulado
      if (!st.aberto) return;
      const o = el.querySelector('[data-out="alertas"]');
      if (o) o.innerHTML = alertas();
    },
    // clique num sensor com o caso "canal" aberto escolhe o sensor (em vez de abrir o painel da estação)
    clicarSensor(id) {
      if (!st.aberto) return false;
      if (canais().some(s => s.id === id)) { st.modo = "canal"; st.mini = false; escolherCanal(id); }
      return true;
    },
  };
}
