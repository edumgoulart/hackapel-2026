// Painel da estação (clique num sensor): título grande e cartões Água, Vento, Tempo, Sensor e "Quem a água pega".
// Cada cartão diz de quando é o dado ("Atualizado às 10h01") e pode ser ampliado (↗).
// Os números de estado vêm de /api/situacao; tempo e aparelho são pedidos ao abrir (e de novo quando ficam velhos).
import { ESTADO, ALAGADO } from "../config.js";
import { api } from "../api.js";
import { setaTexto } from "../simbolos.js";
import { esc, num, metros, inteiro, dataHora } from "../util.js";
import { grafico, faisca } from "./grafico.js";

const TIPO = { canal: "Canal", arroio: "Arroio", lagoa: "São Gonçalo / lagoa", casa_bombas: "Casa de bombas", estacao: "Estação" };
const RUMO = { N: "Norte", NE: "Nordeste", L: "Leste", SE: "Sudeste", S: "Sul", SO: "Sudoeste", O: "Oeste", NO: "Noroeste" };
const REPRESA = new Set(["L", "SE", "S"]);  // vento que empilha água na margem de Pelotas
const SUBINDO_CM_H = 2;
const FONTE = { sensor: "sensor", simulado: "simulado (teste)", ana: "ANA", ia_camera: "câmera com IA" };
const TEMPO_VELHO_MS = 10 * 60e3;

const z = n => String(n).padStart(2, "0");
const hhmm = ts => ts ? `${+ts.slice(11, 13)}h${ts.slice(14, 16)}` : "—";
const minutosDesde = ts => ts ? (Date.now() - Date.parse(ts)) / 60e3 : Infinity;
const ICONE_EXP = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M8 16 16 8M9 8h7v7"/></svg>`;
const ICONE_REC = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M16 8 8 16M15 16H8V9"/></svg>`;

function cab(titulo, ts, { fresco = 30, ampliar = true, nota = null, grande = false } = {}) {
  const ok = minutosDesde(ts) <= fresco;
  const pilula = nota ? `<span class="atual"><i style="--ok:#c9cdd1"></i>${esc(nota)}</span>`
    : `<span class="atual" title="${ts ? dataHora(ts) : "sem dado"}"><i style="--ok:${ok ? "var(--normal)" : "var(--sem_dado)"}"></i>${ts ? `Atualizado às ${hhmm(ts)}` : "Sem dado"}</span>`;
  return `<header class="c-cab"><h2>${titulo}</h2>${pilula}
    ${ampliar ? `<button class="exp" data-exp aria-label="${grande ? "Reduzir" : "Ampliar"}" title="${grande ? "Reduzir" : "Ampliar"}">${grande ? ICONE_REC : ICONE_EXP}</button>` : ""}</header>`;
}

// em que fase o sensor está (a mesma régua da legenda do cartão Água)
function fase(s) {
  if (s.alagado || s.previsao?.eta_h === 0) return "alagado";
  if (s.estado === "perigo" || s.estado === "atencao") return s.estado;
  if ((s.variacao_cm_h ?? 0) >= SUBINDO_CM_H) return "subindo";
  return s.estado === "sem_dado" ? "sem_dado" : "normal";
}

function fases(s, p) {
  const atual = fase(s);
  const lista = [
    ["normal", "Normal", ESTADO.normal.cor, ""],
    ["subindo", `Subindo (> ${SUBINDO_CM_H} cm/h)`, ESTADO.atencao.cor, "oco"],
    ["atencao", `Atenção: casas em até ${p.horizonte_atencao_h ?? 12} h`, ESTADO.atencao.cor, ""],
    ["perigo", `Perigo: casas em até ${p.horizonte_perigo_h ?? 3} h`, ESTADO.perigo.cor, ""],
    ["alagado", "Alagado: água nas casas", ALAGADO.borda, ""],
  ];
  return `<div class="fases">${lista.map(([k, t, cor, cls]) =>
    `<span class="fase ${k === atual ? "atual" : ""} ${cls}" style="--c:${cor}"><i></i>${t}</span>`).join("")}</div>`;
}

function bussola(v) {
  const marcas = Array.from({ length: 60 }, (_, i) => {
    const a = i * 6, longo = a % 90 === 0, medio = a % 30 === 0;
    return `<line x1="0" y1="-70" x2="0" y2="${longo ? -60 : medio ? -63 : -66}" stroke="${longo ? "#555" : "#b8bdc2"}" stroke-width="${longo ? 1.6 : 1}" transform="rotate(${a})"/>`;
  }).join("");
  const letra = (t, a) => `<text x="${Math.sin(a * Math.PI / 180) * 82}" y="${-Math.cos(a * Math.PI / 180) * 82 + 6}" text-anchor="middle" class="b-letra">${t}</text>`;
  const seta = v.dir_graus != null ? `<g transform="rotate(${v.dir_graus})"><polygon points="0,-57 -7,-71 7,-71" fill="#1d2329"/></g>` : "";
  return `<svg viewBox="-96 -96 192 192" class="bussola" role="img" aria-label="Vento de ${esc(RUMO[v.de_onde] || "")}">
    ${marcas}${letra("N", 0)}${letra("L", 90)}${letra("S", 180)}${letra("O", 270)}${seta}
    <text y="8" text-anchor="middle" class="b-num">${v.vel_kmh != null ? Math.round(v.vel_kmh) : "—"}</text>
    <text y="34" text-anchor="middle" class="b-un">km/h</text></svg>`;
}

function aparelhoSvg(a) {
  const forca = !a?.online ? 0 : a.sinal_dbm == null ? 3 : a.sinal_dbm >= -85 ? 3 : a.sinal_dbm >= -100 ? 2 : 1;
  const arco = (r, i) => `<path d="M${88 + r * .5},${44 - r * .87} A${r},${r} 0 0 1 ${88 + r},${44}" fill="none" stroke="${i < forca ? "#5f6b76" : "#dfe2e5"}" stroke-width="5" stroke-linecap="round" transform="rotate(-20 88 44)"/>`;
  return `<svg viewBox="0 0 130 210" class="aparelho" aria-hidden="true">
    <rect x="44" y="6" width="12" height="70" rx="3" fill="#6b747c"/>
    ${[12, 22, 32].map(arco).join("")}
    <rect x="12" y="66" width="86" height="136" rx="26" fill="#6b747c"/>
    <rect x="28" y="84" width="54" height="98" rx="10" fill="#fff"/>
    <circle cx="55" cy="${a?.online ? 172 : 172}" r="4" fill="${a?.online ? "#6DB52E" : "#9AA0A6"}"/></svg>`;
}

export function criarDetalhe(el, { aoFechar, aoApagar, parametros }) {
  let aberto = null, s = null, assinatura = "", tempo = null, aparelho = null, curva = null;
  const grandes = new Set(JSON.parse(localStorage.getItem("pelotas.cartoesGrandes") || "[]"));
  const chave = x => `${x.nivel_em}|${x.estado}|${x.motivo}|${x.nivel_m}|${x.variacao_cm_h}|${x.previsao?.chuva_prev_6h_mm}|${x.vento?.vel_kmh}|${x.alagado?.nivel_cm}`;
  const $ = q => el.querySelector(q);

  function esqueleto() {
    const [nome, ...resto] = s.nome.split(" — ");
    el.innerHTML = `<header class="est-cab"><div><h1>${esc(nome)}</h1>
        <small>${esc([TIPO[s.tipo] || s.tipo, resto.join(" — "), s.subbacia, s.provisorio ? "ponto provisório" : ""].filter(Boolean).join(" · "))}</small></div>
        <button class="fechar" aria-label="Fechar">×</button></header>
      <div class="est-faixa"></div>
      <div class="est-grade">
        <article class="est-c" data-c="agua"></article>
        <article class="est-c" data-c="vento"></article>
        <article class="est-c" data-c="tempo"></article>
        <article class="est-c" data-c="sensor"></article>
        ${s.modelo ? `<article class="est-c inteiro" data-c="impacto"></article>` : ""}
      </div>`;
    for (const c of grandes) el.querySelector(`[data-c="${c}"]`)?.classList.add("grande");
  }

  // ---------- faixa de estado ----------
  function faixa() {
    const e = ESTADO[s.estado] || ESTADO.sem_dado, m = s.mancha, a = s.alagado;
    const partes = [];
    if (a) partes.push(`<b>~${inteiro(a.casas)} casas já alagadas</b>`);
    if (m && (!a || m.casas > a.casas)) partes.push(`~${inteiro(m.casas - (a?.casas || 0))} casas ${a ? "a mais " : ""}na zona de aviso (até ${metros(s.nivel_previsto_m)})`);
    $(".est-faixa").style.setProperty("--cor", e.cor);
    $(".est-faixa").innerHTML = `<span class="selo" style="--cor:${e.cor}">${e.nome}</span>
      ${a ? `<span class="selo" style="--cor:${ALAGADO.borda}">${ALAGADO.nome}</span>` : ""}
      <span>${esc(s.motivo || (s.estado === "normal" ? `sem previsão de água nas casas nas próximas ${s.previsao?.horizonte_h ?? 12} h` : e.texto))}</span>
      ${partes.length ? `<span class="faixa-casas">${partes.join(" · ")}</span>` : ""}`;
  }

  // ---------- Água ----------
  async function agua() {
    const c = $('[data-c="agua"]'), g = c.classList.contains("grande"), pv = s.previsao, p = parametros();
    const eta = s.estado === "sem_dado" ? "sem dado" : pv?.eta_h === 0 ? "agora" : pv?.eta_hora ? `às ${pv.eta_hora}` : "não prevista";
    c.innerHTML = cab("Água", s.nivel_em, { grande: g }) + `
      <div class="numeros">
        <div><small>Nível agora</small><b class="destaque">${s.nivel_m != null ? `${num(s.nivel_m)}<small> m</small>` : "—"}</b></div>
        <div><small>Ritmo</small><b>${s.variacao_cm_h != null ? `${setaTexto[s.tendencia] || ""} ${num(Math.abs(s.variacao_cm_h), 1)}<small> cm/h</small>` : "—"}</b></div>
        <div><small>Acima do normal</small><b>${s.acima_do_normal_m != null ? `${s.acima_do_normal_m >= 0 ? "+" : "−"}${num(Math.abs(s.acima_do_normal_m))}<small> m</small>` : "—"}</b></div>
        <div><small>Água nas casas</small><b style="color:${pv?.eta_h != null ? (ESTADO[s.estado]?.cor || "inherit") : "inherit"}">${eta}</b></div>
        <div><small>Chuva prevista 6 h</small><b>${pv ? `${inteiro(pv.chuva_prev_6h_mm)}<small> mm</small>` : "—"}</b></div>
      </div>
      <div class="grafico g-serie"><p class="sem">carregando…</p></div>
      ${fases(s, p)}`;
    const horas = g ? 168 : 48;
    let serie;
    try { serie = await api.serie(s.id, horas); } catch { serie = []; }
    const gs = c.querySelector(".g-serie");
    if (!gs || aberto !== s.id) return;
    const pts = serie.map(r => ({ x: Date.parse(r.ts), y: r.nivel_medio, ts: r.ts }));
    const t0 = s.nivel_em ? Date.parse(s.nivel_em) : pts.at(-1)?.x;
    // o último ponto é o de agora (o do painel dev, se houver), para a linha encostar na previsão
    if (t0 && s.nivel_m != null) { while (pts.length && pts.at(-1).x >= t0) pts.pop(); pts.push({ x: t0, y: s.nivel_m, ts: s.nivel_em }); }
    const prev = pv && t0 ? pv.curva.map(k => ({ x: t0 + k.h * 3600e3, y: k.nivel_m, prev: true })) : [];
    const cota = pv?.cota_regua_m;
    const corDe = (q, a) => {
      if (cota != null && q.y >= cota) return ALAGADO.borda;
      const dh = (q.x - a.x) / 3600e3;
      return dh > 0 && (q.y - a.y) / dh * 100 >= SUBINDO_CM_H ? ESTADO.atencao.cor : ESTADO.normal.cor;
    };
    grafico(gs, { pontos: pts, previsao: prev, corDe, pontoFinal: true, cor: "#2f7d94", altura: g ? 240 : 190,
      corPrevisao: s.estado === "perigo" || s.estado === "atencao" ? ESTADO[s.estado].cor : "#8a929a",
      fmtY: v => num(v, 2), fmtX: x => { const d = new Date(x); return x === t0 && minutosDesde(s.nivel_em) < 120 ? "agora" : `${z(d.getDate())}/${z(d.getMonth() + 1)} ${z(d.getHours())}h`; },
      ticksX: (a, b) => g ? [a, a + (t0 - a) / 3, a + (t0 - a) * 2 / 3, t0, b] : [a, (a + t0) / 2, t0, b],
      marcas: t0 ? [{ x: t0, rotulo: "", cor: "#c9cdd1" }] : [],
      linhasH: cota != null ? [{ y: cota, rotulo: `${s.modelo ? "água nas casas" : "1 m acima do normal"} (${metros(cota)})`, cor: ALAGADO.borda }] : [],
      dica: q => q.prev ? `previsão ${(() => { const d = new Date(q.x); return `${z(d.getHours())}:${z(d.getMinutes())}`; })()} · <b>${metros(q.y)}</b>`
                        : `${dataHora(q.ts)} · <b>${metros(q.y)}</b>` });
  }

  // ---------- Vento ----------
  function vento() {
    const c = $('[data-c="vento"]'), g = c.classList.contains("grande"), v = s.vento || {};
    const t = tempo?.dados;
    let pil = "";
    if (t) {
      const f = t.rajada_forte, mx = t.rajada_max_24h;
      pil = f ? `<span class="prev forte"><i>Previsão</i>Rajada forte ${f.em_h < 1 ? "agora" : `em ~${Math.round(f.em_h)} h`} · ${Math.round(f.kmh)} km/h${f.em_h >= 1 ? ` às ${f.hora}` : ""}</span>`
        : `<span class="prev"><i>Previsão</i>Sem rajada forte em 24 h${mx ? ` · máx. ${Math.round(mx.kmh)} km/h` : ""}</span>`;
    } else if (tempo === null) pil = `<span class="prev"><i>Previsão</i>carregando…</span>`;
    const represa = (v.rajada_kmh ?? 0) >= 30 && REPRESA.has(v.de_onde);
    c.innerHTML = cab("Vento", v.ts, { fresco: 180, grande: g }) + `
      <div class="vento">
        <div class="vento-num">
          <small>Rajadas</small><b>${v.rajada_kmh != null ? `${Math.round(v.rajada_kmh)} km/h` : "—"}</b>
          <small>Direção</small><b>${esc(RUMO[v.de_onde] || "—")}</b>
          <small class="fonte">${v.fonte === "medido" ? `medido em ${esc(v.origem)}` : v.fonte === "modelo" ? "modelo Open-Meteo no ponto" : ""}</small>
        </div>${bussola(v)}</div>
      ${represa ? `<p class="nota-vento">Vento de ${esc(RUMO[v.de_onde])} empurra a água da Lagoa para a margem de Pelotas.</p>` : ""}
      <div class="pilulas">${pil}</div>
      ${g && t ? `<div class="grafico g-vento"></div>` : ""}`;
    if (g && t) {
      const ps = t.proximas.map(h => ({ x: Date.parse(h.ts), y: h.rajada, vel: h.vel, ts: h.ts }));
      grafico(c.querySelector(".g-vento"), { pontos: ps, cor: "#1d2329", yZero: true, area: true, altura: 150,
        fmtY: v => inteiro(v), fmtX: x => `${z(new Date(x).getHours())}h`,
        linhasH: [{ y: 50, rotulo: "rajada forte (50 km/h)", cor: ESTADO.atencao.cor }],
        dica: q => `${q.ts.slice(11, 16)} · rajada <b>${inteiro(q.y)} km/h</b> · média ${inteiro(q.vel)} km/h` });
    }
  }

  // ---------- Tempo ----------
  function tempoCartao() {
    const c = $('[data-c="tempo"]'), g = c.classList.contains("grande"), t = tempo?.dados;
    if (!t) {
      c.innerHTML = cab("Tempo", null, { ampliar: false }) + `<p class="sem">${tempo === null ? "carregando…" : "Sem previsão do tempo agora (Open-Meteo fora do ar)."}</p>`;
      return;
    }
    const a = t.agora, dia = t.dia, i0 = dia.findIndex(h => h.ts === a.ts);
    const dp = t.pressao_3h_antes != null ? a.pressao - t.pressao_3h_antes : null;
    const pressaoSub = dp == null ? "" : Math.abs(dp) < 1 ? "estável nas últimas 3 h" : `${dp < 0 ? "caindo" : "subindo"} ${num(Math.abs(dp), 1)} em 3 h`;
    const minis = [
      ["Umidade", `${inteiro(a.umid)}%`, `Ponto de orvalho: ${inteiro(a.orvalho)}°`, dia.map(h => h.umid), v => `${inteiro(v)}%`, { min: 0, max: 100 }],
      ["Temperatura", `${inteiro(a.temp)}°`, `Máx ${inteiro(t.hoje.max)}° · Mín ${inteiro(t.hoje.min)}°`, dia.map(h => h.temp), v => `${inteiro(v)}°`, {}],
      ["Pressão", `${inteiro(a.pressao)} <small>mbar</small>`, pressaoSub, dia.map(h => h.pressao), v => inteiro(v), {}],
      ["Chance de chuva", `${inteiro(a.prob)}%`, `Hoje: até ${inteiro(t.hoje.prob_max)}% · ${num(t.hoje.chuva_mm, 1)} mm`, dia.map(h => h.prob), v => `${inteiro(v)}%`, { min: 0, max: 100 }],
    ];
    c.innerHTML = cab("Tempo", t.coletado_em, { fresco: 60, grande: g }) + `<div class="minis">${minis.map(([n, v, sub], k) =>
      `<div class="mini"><div class="mini-txt"><span>${n}</span><b>${v}</b><small>${esc(sub)}</small></div><div class="faisca" data-k="${k}"></div></div>`).join("")}</div>
      <p class="fonte-tempo">Modelo Open-Meteo no ponto do sensor · hoje, de 0 h a 23 h</p>`;
    minis.forEach(([, , , vals, fmt, lim], k) => faisca(c.querySelector(`.faisca[data-k="${k}"]`), { valores: vals, agoraI: i0, fmt, ...lim }));
  }

  // ---------- Sensor (aparelho) ----------
  function sensor() {
    const c = $('[data-c="sensor"]'), a = aparelho;
    const sinal = a?.sinal_dbm == null ? null : a.sinal_dbm >= -85 ? "bom" : a.sinal_dbm >= -100 ? "médio" : "fraco";
    const sem = a && !a.online ? (a.minutos_sem_dado == null ? "nunca mandou dado"
      : a.minutos_sem_dado < 120 ? `sem dado há ${Math.round(a.minutos_sem_dado)} min` : `sem dado há ${num(a.minutos_sem_dado / 60, 1)} h`) : "";
    c.innerHTML = cab("Sensor", a?.ultima_leitura, { ampliar: false, fresco: a?.limite_min ?? 90 }) + `
      <div class="aparelho-box"><div class="info">
        <div><small>Status</small><b${a && !a.online ? ' style="color:var(--perigo)"' : ""}>${!a ? "…" : a.online ? "Online" : "Offline"}</b>${sem ? `<small>${sem}</small>` : ""}</div>
        ${a?.origem === "ana" ? `<div><small>Rede</small><b>${esc(a.rede)}</b><small>estação ${esc(a.codigo_externo || "")}</small></div>`
          : `<div><small>Sinal ${esc(a?.rede || "NB-IoT")}</small><b>${a?.sinal_dbm != null ? `${Math.round(a.sinal_dbm)} dBm` : "—"}</b>${sinal ? `<small>${sinal}</small>` : ""}</div>`}
        ${a?.bateria_pct != null ? `<div><small>Bateria</small><b>${inteiro(a.bateria_pct)}%</b></div>` : ""}
        <div><small>Leituras em 24 h</small><b>${a ? inteiro(a.leituras_24h) : "—"}</b>${a?.fonte ? `<small>fonte: ${esc(FONTE[a.fonte] || a.fonte)}</small>` : ""}</div>
      </div>${aparelhoSvg(a)}</div>
      ${s.origem === "proprio" ? `<button class="botao perigo apagar" data-acao="apagar">Apagar sensor</button>` : ""}`;
  }

  // ---------- Quem a água pega ----------
  async function impacto() {
    const c = $('[data-c="impacto"]');
    if (!c) return;
    const lagoa = s.modelo === "lagoa", u = v => `${lagoa ? "" : "+"}${num(v, 1)} m`;
    const m = s.mancha, a = s.alagado;
    c.innerHTML = cab("Quem a água pega", null, { ampliar: false, nota: "relevo LIDAR 2015" }) + `
      <div class="numeros">
        <div><small>Já alagado</small><b style="color:${a ? ALAGADO.borda : "inherit"}">${a ? `~${inteiro(a.casas)}<small> casas</small>` : "nada"}</b></div>
        <div><small>Zona de aviso (pico previsto)</small><b>${m ? `~${inteiro(m.casas)}<small> casas</small>` : "—"}</b>${m ? `<small>${m.escolas || 0} escolas · ${m.saude || 0} saúde</small>` : ""}</div>
        <div><small>Alerta a partir de</small><b>${s.cota_perigo_m != null ? u(s.cota_perigo_m) : "—"}</b><small>${lagoa ? "na régua" : "acima do normal do canal"}</small></div>
      </div>
      <div class="grafico g-curva"><p class="sem">carregando…</p></div>
      <p class="fonte-tempo nota-curva">Casas dentro da mancha para cada nível. ${lagoa ? "Nível na régua (mesmo zero do LIDAR)." : "Subida acima do normal do canal."}</p>`;
    try { curva = curva?.id === s.id ? curva : { id: s.id, d: await api.curva(s.id) }; } catch { c.querySelector(".g-curva").innerHTML = "<p class='sem'>Sem mancha calculada.</p>"; return; }
    const gc = c.querySelector(".g-curva"), k = curva.d;
    if (!gc || aberto !== s.id) return;
    // Se já há casas na mancha abaixo da cota, a cota é o piso do modelo (erro vertical do LIDAR, ~30 cm no canal):
    // abaixo dela a conta de casas não é confiável e o modelo não alerta. O gráfico mostra essa faixa como incerta.
    const abaixo = k.curva.filter(p => p.nivel_m < k.cota_perigo_m - 1e-9);
    const incerto = abaixo.length && abaixo.at(-1).casas >= 10;
    const marcas = [{ x: k.cota_perigo_m, rotulo: incerto ? "alerta" : "começa a pegar casas", cor: ALAGADO.borda, tracejada: true }];
    if (incerto) c.querySelector(".nota-curva").insertAdjacentText("beforeend",
      ` Abaixo de ${u(k.cota_perigo_m)} a diferença de altura fica dentro do erro do LIDAR (~30 cm): o modelo não sabe se a casa está acima ou abaixo da água, então não conta para o alerta.`);
    if (s.entrada_modelo_m != null) marcas.push({ x: Math.min(Math.max(s.entrada_modelo_m, k.nivel_min_m), k.nivel_max_m),
      rotulo: "agora", cor: "#1d2329", esq: s.entrada_modelo_m > k.cota_perigo_m });
    if (s.nivel_previsto_m != null && s.entrada_modelo_m != null) {
      const x = Math.min(s.entrada_modelo_m + s.nivel_previsto_m - s.nivel_m, k.nivel_max_m);
      if (Math.abs(x - s.entrada_modelo_m) > 0.03) marcas.push({ x, rotulo: "pico previsto", cor: ESTADO[s.estado].cor });
    }
    grafico(gc, { pontos: k.curva.map(p => ({ x: p.nivel_m, y: p.casas, p })), yZero: true, area: true, altura: 170,
      cor: "#5f6b76", marcas, corDe: q => incerto && q.x <= k.cota_perigo_m + 1e-9 ? "#c3c8cd" : "#5f6b76",
      faixas: incerto ? [{ x0: k.nivel_min_m, x1: k.cota_perigo_m, rotulo: "incerto" }] : [], fmtX: u, fmtY: v => v >= 1000 ? `${num(v / 1000, 1)} mil` : inteiro(v),
      dica: ({ p }) => incerto && p.nivel_m < k.cota_perigo_m - 1e-9 ? `${u(p.nivel_m)}: dentro do erro do LIDAR, não conta para o alerta`
        : `${u(p.nivel_m)}: <b>${inteiro(p.casas)} casas</b>${p.escolas ? ` · ${p.escolas} escolas` : ""}${p.saude ? ` · ${p.saude} saúde` : ""}` });
  }

  async function buscarTempo(forcar = false) {
    if (!forcar && tempo?.id === s.id && Date.now() - tempo.quando < TEMPO_VELHO_MS) return;
    const id = s.id;
    if (tempo?.id !== id) tempo = null;
    try { const d = await api.tempo(id); if (aberto === id) tempo = { id, quando: Date.now(), dados: d }; }
    catch { if (aberto === id) tempo = { id, quando: Date.now(), dados: null }; }
    if (aberto === id) { vento(); tempoCartao(); }
  }
  async function buscarAparelho() {
    const id = s.id;
    try { const d = await api.aparelho(id); if (aberto === id) { aparelho = d; sensor(); } } catch { /* fica o que tinha */ }
  }

  function preencher() {
    faixa(); agua(); vento(); tempoCartao(); sensor(); impacto();
    buscarTempo(); buscarAparelho();
  }

  el.addEventListener("click", ev => {
    if (ev.target.closest(".fechar")) return aoFechar();
    if (ev.target.closest('[data-acao="apagar"]')) return aoApagar(s);
    const b = ev.target.closest("[data-exp]");
    if (!b) return;
    const c = b.closest(".est-c"), nome = c.dataset.c;
    c.classList.toggle("grande");
    c.classList.contains("grande") ? grandes.add(nome) : grandes.delete(nome);
    localStorage.setItem("pelotas.cartoesGrandes", JSON.stringify([...grandes]));
    requestAnimationFrame(() => { agua(); vento(); tempoCartao(); impacto(); });  // a largura mudou: redesenha os gráficos
  });
  let espera = null;
  window.addEventListener("resize", () => {
    clearTimeout(espera);
    espera = setTimeout(() => { if (aberto) { agua(); vento(); tempoCartao(); impacto(); } }, 200);
  });

  return {
    get aberto() { return aberto; },
    abrir(novo) {
      const outro = aberto !== novo.id;
      aberto = novo.id; s = novo; assinatura = chave(novo);
      if (outro) { aparelho = null; curva = null; }
      el.classList.add("aberto");
      esqueleto();
      el.scrollTop = 0;
      requestAnimationFrame(preencher);  // depois de aparecer, para os gráficos saberem a largura
    },
    // a cada atualização: só redesenha se chegou leitura nova ou o estado mudou
    atualizar(novo) {
      if (novo.id !== aberto) return;
      s = novo;
      const a = chave(novo);
      if (a !== assinatura) { assinatura = a; faixa(); agua(); vento(); impacto(); buscarAparelho(); }
      buscarTempo();
    },
    fechar() { aberto = null; el.classList.remove("aberto"); el.innerHTML = ""; },
  };
}
