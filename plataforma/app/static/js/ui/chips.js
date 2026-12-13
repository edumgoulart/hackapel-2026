// Botões de camada do topo: pílula branca com o quadradinho da cor; desligado fica cinza.
import { esc } from "../util.js";

export function criarChips(el, tematicas) {
  el.innerHTML = tematicas.defs.filter(t => !t.soSimulacao).map(t => `<button class="chip" data-id="${t.id}" style="--cor:${t.cor}"
    aria-pressed="${tematicas.ligada(t.id)}" title="${esc(t.explica || "")}"><span class="q"></span>${esc(t.nome)}</button>`).join("");
  el.addEventListener("click", async ev => {
    const b = ev.target.closest(".chip");
    if (!b) return;
    const quer = b.getAttribute("aria-pressed") !== "true";
    b.setAttribute("aria-pressed", quer);
    const q = b.querySelector(".q");
    q.className = "carregando";          // gira enquanto baixa (só na primeira vez demora)
    try { await tematicas.ligar(b.dataset.id, quer); }
    catch { b.setAttribute("aria-pressed", !quer); }
    finally { q.className = "q"; }
  });
}
