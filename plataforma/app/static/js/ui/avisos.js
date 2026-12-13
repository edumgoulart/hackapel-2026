// Lista "Alertas ativos": bola na cor do aviso, título em negrito e a linha de detalhe.
import { ESTADO } from "../config.js";
import { esc } from "../util.js";

export function desenharAvisos(corpo, contador, situacao, aoClicar) {
  const avisos = situacao.avisos || [];
  contador.textContent = avisos.length;
  if (!avisos.length) {
    corpo.innerHTML = `<div class="vazio"><span class="bola"></span>Tudo normal: nenhum sensor indica água chegando nas casas.</div>`;
    return;
  }
  corpo.innerHTML = avisos.map((a, i) => `<button class="aviso" data-i="${i}" style="--cor:${(ESTADO[a.nivel] || ESTADO.sem_dado).cor}">
      <span class="bola"></span>
      <div><b>${esc(a.titulo)}</b><span>${(a.detalhe || []).map(d => `<em>${esc(d)}</em>`).join("")}</span></div>
    </button>`).join("");
  corpo.onclick = ev => {
    const b = ev.target.closest(".aviso");
    if (b) aoClicar(avisos[+b.dataset.i]);
  };
}
