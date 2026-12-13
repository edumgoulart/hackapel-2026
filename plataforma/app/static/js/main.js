// Monta a tela e mantém tudo em dia. A lógica de risco está na API (/api/situacao); aqui só se desenha.
import { ATUALIZA_MS, ATUALIZA_VENTO_MS, ESTADO } from "./config.js";
import { api } from "./api.js";
import { criarMapa, carregarBase, criarEstacoesVento } from "./mapa/base.js";
import { criarSensores } from "./mapa/sensores.js";
import { criarManchas } from "./mapa/manchas.js";
import { criarTematicas } from "./mapa/tematicas.js";
import { criarChips } from "./ui/chips.js";
import { desenharAvisos } from "./ui/avisos.js";
import { desenharRodape } from "./ui/rodape.js";
import { criarDetalhe } from "./ui/detalhe.js";
import { criarControles } from "./ui/controles.js";
import { criarDev } from "./ui/dev.js";

const $ = s => document.querySelector(s);
const painel = $("#painel"), corpo = $("#painel .corpo"), contador = $("#painel .n");
const celular = () => window.innerWidth < 720;

const mapa = criarMapa($("#mapa"));
carregarBase(mapa);
const tematicas = criarTematicas(mapa);
criarChips($("#chips"), tematicas);
const manchas = criarManchas(mapa);
const desenharVento = criarEstacoesVento(mapa);

let situacao = null;
const sensores = criarSensores(mapa, { aoClicar: id => abrir(id) });
const dev = criarDev({ aoMudar: () => atualizar() });
const estacao = $("#estacao");
const detalhe = criarDetalhe(estacao, {
  parametros: () => situacao?.parametros || {},
  aoFechar: () => voltar(),
  aoApagar: async s => {
    if (!confirm(`Apagar o sensor "${s.nome}" e todas as leituras dele?`)) return;
    try { await api.apagarSensor(s.id); } catch (e) { return alert(`Não deu para apagar: ${e.message}`); }
    voltar(); atualizar();
  },
});

function voltar() {
  detalhe.fechar();
  document.body.classList.remove("com-estacao");
  listar();
}
document.addEventListener("keydown", ev => { if (ev.key === "Escape" && detalhe.aberto) voltar(); });

function listar() {
  if (!situacao) return;
  desenharAvisos(corpo, contador, situacao, a => abrir(a.sensor_id));
}

function abrir(id) {
  const s = situacao?.sensores.find(x => x.id === id);
  if (!s) return;
  // o painel da estação ocupa a direita: o sensor fica no meio do pedaço de mapa que sobra
  document.body.classList.add("com-estacao");
  detalhe.abrir(s);
  sensores.focar(id, celular() ? [0, 0] : [estacao.offsetWidth / 2 + 10, 0]);
  dev.selecionar(id);
}

// ---------- celular: o painel é uma gaveta que abre e fecha ----------
if (celular()) {  // já começa fechada, sem animar
  painel.style.transition = "none";
  painel.classList.add("recolhido");
  painel.offsetHeight;
  painel.style.transition = "";
}
for (const el of [$("#painel .alca"), $("#painel .cab")]) {
  el.addEventListener("click", () => {
    if (celular()) painel.classList.toggle("recolhido");
    else if (painel.classList.contains("minimizado")) minimizar(false);
  });
}

// ---------- computador: os alertas podem virar só uma pílula com o número ----------
const MIN = "pelotas.alertasMinimizados";
function minimizar(quer) {
  painel.classList.toggle("minimizado", quer);
  const b = $("#painel .recolher");
  b.setAttribute("aria-expanded", !quer);
  b.title = b.ariaLabel = quer ? "Abrir alertas" : "Recolher alertas";
  localStorage.setItem(MIN, quer ? "1" : "0");
}
$("#painel .recolher").addEventListener("click", ev => {
  ev.stopPropagation();
  minimizar(!painel.classList.contains("minimizado"));
});
if (!celular() && localStorage.getItem(MIN) === "1") minimizar(true);
mapa.on("click", () => { if (celular() && !document.body.classList.contains("mira")) painel.classList.add("recolhido"); });

criarControles(mapa, { aoCriar: async s => { await atualizar(); abrir(s.id); } });

// ---------- atualização periódica (pára quando a aba está escondida) ----------
let timer = null, ocupado = false, deNovo = false;
async function atualizar() {
  if (ocupado) { deNovo = true; return; }  // pedido no meio de outro (painel dev): roda logo depois
  ocupado = true;
  try {
    const aj = dev.ajustes;
    situacao = aj ? await api.simular(aj) : await api.situacao();
    dev.receber(situacao);
    sensores.atualizar(situacao.sensores);
    manchas.atualizar(situacao.sensores, situacao.parametros);
    desenharRodape($("#rodape"), situacao);
    contador.textContent = situacao.avisos.length;
    contador.style.setProperty("--cor", situacao.avisos.length ? ESTADO[situacao.avisos[0].nivel]?.cor : ESTADO.normal.cor);
    const s = detalhe.aberto && situacao.sensores.find(x => x.id === detalhe.aberto);
    if (s) detalhe.atualizar(s); else if (detalhe.aberto) voltar();
    listar();
  } catch (e) {
    console.warn("situação:", e);
  } finally {
    ocupado = false;
    if (deNovo) { deNovo = false; atualizar(); }
  }
}

async function atualizarVento() {
  try {
    const estacoes = await api.vento();
    // a estação que já aparece no rótulo de um sensor não ganha seta própria
    const usadas = new Set((situacao?.sensores || []).map(s => s.vento?.origem).filter(Boolean));
    desenharVento(estacoes.filter(e => !usadas.has(e.id) && e.dir_graus != null && e.vel_kmh != null));
  } catch { /* vento é só contexto */ }
}

function ligar() {
  clearInterval(timer);
  if (!document.hidden) timer = setInterval(atualizar, ATUALIZA_MS);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) atualizar(); ligar(); });
await atualizar();
ligar();
atualizarVento();
setInterval(atualizarVento, ATUALIZA_VENTO_MS);

