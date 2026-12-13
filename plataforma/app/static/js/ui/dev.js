// Painel dev: troca os números de um sensor e os parâmetros do algoritmo e vê o mapa reagir na hora.
// Nada é gravado: a página passa a pedir POST /api/situacao/simulada com os ajustes, e a regra que roda
// é a mesma do servidor (app/risco.py + app/previsao.py).
import { ESTADO } from "../config.js";
import { esc, num } from "../util.js";

const CAMPOS_SENSOR = [
  { k: "nivel_m", nome: "Nível na régua", un: "m", passo: 0.01, casas: 2,
    faixa: s => s.modelo === "lagoa" ? [0, 4.5] : [Math.max(0, +((s.normal_m ?? s.nivel_m ?? 0.5) - 0.5).toFixed(1)),
                                               +((s.normal_m ?? s.nivel_m ?? 0.5) + 2.5).toFixed(1)],
    inicial: s => s.nivel_m ?? s.normal_m ?? 0.5 },
  { k: "variacao_cm_h", nome: "Ritmo agora", un: "cm/h", passo: 0.5, casas: 1, faixa: () => [-20, 40], inicial: s => s.variacao_cm_h ?? 0 },
  { k: "chuva_prev_mm", nome: "Chuva prevista nas próximas 6 h", un: "mm", passo: 1, casas: 0, faixa: () => [0, 150],
    inicial: s => s.previsao?.chuva_prev_6h_mm ?? 0 },
  { k: "chuva_24h_mm", nome: "Chuva nas últimas 24 h", un: "mm", passo: 1, casas: 0, faixa: () => [0, 200], inicial: s => s.chuva_24h_mm ?? 0 },
  { k: "rajada_kmh", nome: "Rajada de vento", un: "km/h", passo: 1, casas: 0, faixa: () => [0, 120], inicial: s => s.vento?.rajada_kmh ?? 0 },
];

// a = valor na API, v = valor no controle
const CAMPOS_ALGORITMO = [
  { k: "horizonte_perigo_h", nome: "Perigo se a água chega nas casas em até", un: "h", min: 0.5, max: 6, passo: 0.5, casas: 1 },
  { k: "horizonte_atencao_h", nome: "Atenção se chega em até", un: "h", min: 1, max: 24, passo: 1, casas: 0 },
  { k: "meia_vida_canal_h", nome: "Canal: a subida perde metade da força em", un: "h", min: 1, max: 24, passo: 1, casas: 0 },
  { k: "meia_vida_lagoa_h", nome: "Lagoa: a subida perde metade da força em", un: "h", min: 4, max: 96, passo: 4, casas: 0 },
  { k: "coef_chuva_canal_m_mm", nome: "Canal: cada 10 mm de chuva sobem", un: "cm", min: 0, max: 30, passo: 1, casas: 0,
    v: a => a * 1000, a: v => v / 1000 },
  { k: "coef_chuva_lagoa_m_mm", nome: "Lagoa: cada 10 mm de chuva sobem", un: "cm", min: 0, max: 10, passo: 0.5, casas: 1,
    v: a => a * 1000, a: v => v / 1000 },
  { k: "atraso_chuva_canal_h", nome: "Canal: a chuva chega em", un: "h", min: 0.5, max: 12, passo: 0.5, casas: 1 },
  { k: "atraso_chuva_lagoa_h", nome: "Lagoa: a chuva chega em", un: "h", min: 1, max: 48, passo: 1, casas: 0 },
];

const controle = (id, nome, un, min, max, passo, valor, casas) => `<label class="dev-campo">
  <span>${esc(nome)}</span><output data-saida="${id}">${num(valor, casas)} ${un}</output>
  <input type="range" data-id="${id}" min="${min}" max="${max}" step="${passo}" value="${valor}"></label>`;

export function criarDev({ aoMudar }) {
  const ajustes = { sensores: {}, parametros: {} };
  let situacao = null, sensorId = null, adiado = null, forcar = false;
  const botao = document.getElementById("btn-dev"), el = document.getElementById("dev");

  const avisar = () => { clearTimeout(adiado); adiado = setTimeout(() => aoMudar(), 120); };
  const vazio = () => !Object.keys(ajustes.sensores).length && !Object.keys(ajustes.parametros).length;

  function desenhar() {
    if (!situacao || !el.classList.contains("aberto")) return;
    const lista = situacao.sensores.filter(s => s.mede_nivel);
    if (!sensorId || !lista.some(s => s.id === sensorId)) sensorId = (lista.find(s => s.estado === "perigo") || lista.find(s => s.estado === "atencao")
      || lista.find(s => s.estado !== "sem_dado") || lista[0])?.id;
    const s = lista.find(x => x.id === sensorId);
    const p = situacao.parametros || {};
    el.innerHTML = `<div class="dev-cab"><h3>Painel dev</h3><button class="fechar" data-acao="fechar" aria-label="Fechar">×</button></div>
      <p class="dev-nota">Números de mentira, só nesta tela: nada é gravado. A regra que roda é a do servidor.</p>
      <label class="dev-campo dev-sel"><span>Sensor (ou clique num no mapa)</span>
        <select data-acao="sensor">${lista.map(x => `<option value="${x.id}" ${x.id === sensorId ? "selected" : ""}>
          ${ajustes.sensores[x.id] ? "● " : ""}${esc(x.nome)}</option>`).join("")}</select></label>
      ${s ? `<div class="dev-res" style="--cor:${ESTADO[s.estado].cor}"><b>${ESTADO[s.estado].nome}</b>
          <span>${esc(s.motivo || ESTADO[s.estado].texto)}</span>
          <small>${s.cota_ref_m != null ? `nas casas com ${num(s.previsao?.cota_regua_m ?? s.cota_ref_m)} m na régua` : "sem nível normal ainda"}
          ${s.acima_do_normal_m != null && s.modelo !== "lagoa" ? ` · agora ${s.acima_do_normal_m >= 0 ? "+" : "−"}${num(Math.abs(s.acima_do_normal_m))} m do normal` : ""}</small></div>
        <div class="dev-grupo" data-grupo="sensor">${CAMPOS_SENSOR.map(c => {
          const [min, max] = c.faixa(s), val = ajustes.sensores[s.id]?.[c.k] ?? c.inicial(s);
          return controle(c.k, c.nome, c.un, min, max, c.passo, val, c.casas);
        }).join("")}</div>
        <div class="dev-acoes"><button class="botao" data-acao="real">Voltar ao real</button>
          <button class="botao" data-acao="cheia">Cheia chegando aqui</button></div>` : ""}
      <h4>Algoritmo de previsão</h4>
      <p class="dev-nota">Previsão = nível agora + ritmo que perde força com o tempo + chuva prevista.
        O alerta é pela hora em que a previsão passa do nível das casas.</p>
      <div class="dev-grupo" data-grupo="algoritmo">${CAMPOS_ALGORITMO.map(c => {
        const a = ajustes.parametros[c.k] ?? p[c.k] ?? 0, v = c.v ? c.v(a) : a;
        return controle(c.k, c.nome, c.un, c.min, c.max, c.passo, +v.toFixed(4), c.casas);
      }).join("")}</div>
      <div class="dev-acoes"><button class="botao" data-acao="tudo">Cheia em todos os canais</button>
        <button class="botao perigo" data-acao="zerar">Zerar tudo</button></div>`;
  }

  // valores visíveis de um sensor viram o ajuste inteiro dele (o painel mostra sempre o que está valendo)
  function fixarSensor(s) {
    if (!ajustes.sensores[s.id]) ajustes.sensores[s.id] = Object.fromEntries(CAMPOS_SENSOR.map(c => [c.k, c.inicial(s)]));
    return ajustes.sensores[s.id];
  }

  el.addEventListener("input", ev => {
    const i = ev.target.closest("input[type=range]");
    if (!i) return;
    const grupo = i.closest("[data-grupo]").dataset.grupo, k = i.dataset.id, v = +i.value;
    if (grupo === "sensor") {
      const c = CAMPOS_SENSOR.find(x => x.k === k), s = situacao.sensores.find(x => x.id === sensorId);
      fixarSensor(s)[k] = v;
      el.querySelector(`[data-saida="${k}"]`).textContent = `${num(v, c.casas)} ${c.un}`;
    } else {
      const c = CAMPOS_ALGORITMO.find(x => x.k === k);
      ajustes.parametros[k] = c.a ? c.a(v) : v;
      el.querySelector(`[data-saida="${k}"]`).textContent = `${num(v, c.casas)} ${c.un}`;
    }
    avisar();
  });
  el.addEventListener("change", ev => {
    if (ev.target.dataset.acao === "sensor") { sensorId = ev.target.value; ev.target.blur(); desenhar(); }
  });
  el.addEventListener("click", ev => {
    const acao = ev.target.closest("[data-acao]")?.dataset.acao;
    const s = situacao?.sensores.find(x => x.id === sensorId);
    if (acao === "fechar") return abrir(false);
    if (acao === "real" && s) delete ajustes.sensores[s.id];
    if (acao === "cheia" && s) Object.assign(fixarSensor(s), { variacao_cm_h: 10, chuva_prev_mm: 40 });
    if (acao === "tudo") for (const x of situacao.sensores.filter(x => x.mede_nivel && x.estado !== "sem_dado" && x.tipo !== "lagoa"))
      Object.assign(fixarSensor(x), { variacao_cm_h: 6, chuva_prev_mm: 35, chuva_24h_mm: 70 });
    if (acao === "zerar") { ajustes.sensores = {}; ajustes.parametros = {}; }
    if (["real", "cheia", "tudo", "zerar"].includes(acao)) { forcar = true; aoMudar(); }
  });

  function abrir(quer) {
    el.classList.toggle("aberto", quer);
    botao.classList.toggle("ativo", quer);
    localStorage.setItem("pelotas.dev", quer ? "1" : "0");
    desenhar();
  }
  botao.addEventListener("click", () => abrir(!el.classList.contains("aberto")));
  document.addEventListener("keydown", ev => {
    if (ev.key === "D" && ev.shiftKey && !ev.target.closest("input, select, textarea")) abrir(!el.classList.contains("aberto"));
  });
  if (localStorage.getItem("pelotas.dev") === "1") abrir(true);

  return {
    // pedido a fazer: null = situação real
    get ajustes() { return vazio() ? null : ajustes; },
    receber(sit) {
      situacao = sit;
      // a resposta chega com o estado e o motivo novos; se o usuário está mexendo num controle, só o resultado
      // é trocado (redesenhar tiraria o controle da mão dele)
      const mexendo = el.contains(document.activeElement) && document.activeElement.matches("input, select");
      if (forcar || !mexendo) { forcar = false; desenhar(); return; }
      const s = sit.sensores.find(x => x.id === sensorId), r = el.querySelector(".dev-res");
      if (s && r) {
        r.style.setProperty("--cor", ESTADO[s.estado].cor);
        r.querySelector("b").textContent = ESTADO[s.estado].nome;
        r.querySelector("span").textContent = s.motivo || ESTADO[s.estado].texto;
      }
    },
    selecionar(id) { if (el.classList.contains("aberto")) { sensorId = id; desenhar(); } },
  };
}
