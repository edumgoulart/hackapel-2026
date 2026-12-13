// Botões do canto (zoom, tela cheia) e o fluxo de marcar sensor novo: clica no mapa, confere o lugar, salva.
import { api } from "../api.js";
import { esc } from "../util.js";

export function criarControles(mapa, { aoCriar }) {
  const $ = id => document.getElementById(id);
  $("btn-mais").onclick = () => mapa.zoomIn();
  $("btn-menos").onclick = () => mapa.zoomOut();
  $("btn-tela").onclick = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.();

  const form = $("novo"), marcar = $("btn-marcar");
  let ponto = null, alfinete = null;
  const sair = () => {
    document.body.classList.remove("mira"); marcar.classList.remove("ativo");
    form.classList.remove("aberto"); form.reset();
    if (alfinete) { mapa.removeLayer(alfinete); alfinete = null; }
    mapa.off("click", escolher);
  };
  async function escolher(ev) {
    ponto = ev.latlng;
    document.body.classList.remove("mira");
    alfinete = L.circleMarker(ponto, { radius: 9, color: "#1d2329", weight: 2, dashArray: "3 3", fillColor: "#fff", fillOpacity: .8 }).addTo(mapa);
    form.classList.add("aberto");
    const onde = form.querySelector(".onde");
    onde.textContent = "procurando o curso d'água…";
    form.nome.focus();
    try {
      const o = await api.onde(ponto.lat.toFixed(5), ponto.lng.toFixed(5));
      onde.innerHTML = `${o.curso_dagua ? `Perto de <b>${esc(o.curso_dagua)}</b>` : "Longe de canal ou arroio conhecido"}${o.subbacia ? ` · sub-bacia ${esc(o.subbacia)}` : ""}`;
      if (o.curso_dagua && !form.nome.value) form.nome.value = o.curso_dagua;
      if (o.tipo) form.tipo.value = o.tipo;
    } catch { onde.textContent = `${ponto.lat.toFixed(5)}, ${ponto.lng.toFixed(5)}`; }
  }
  marcar.onclick = () => {
    if (marcar.classList.contains("ativo")) return sair();
    marcar.classList.add("ativo"); document.body.classList.add("mira");
    mapa.once("click", escolher);
  };
  form.querySelector('[data-acao="cancelar"]').onclick = sair;
  document.addEventListener("keydown", ev => { if (ev.key === "Escape" && marcar.classList.contains("ativo")) sair(); });
  form.onsubmit = async ev => {
    ev.preventDefault();
    const botao = form.querySelector('[type="submit"]');
    botao.disabled = true;
    try {
      const s = await api.criarSensor({ nome: form.nome.value.trim(), tipo: form.tipo.value,
        lat: +ponto.lat.toFixed(6), lon: +ponto.lng.toFixed(6), provisorio: true });
      sair();
      aoCriar(s);
    } catch (e) { alert(`Não deu para salvar: ${e.message}`); }
    finally { botao.disabled = false; }
  };
}
