// Rodapé: a legenda das cores das manchas (é ela que diz o que é aviso e o que já alagou) e a hora.
// Os horizontes vêm da API (o painel dev pode trocar).
import { ESTADO, ALAGADO } from "../config.js";
import { hora } from "../util.js";

const amostra = (cor, borda, tracejada, opac) =>
  `<i class="amostra" style="--c:${cor};--b:${borda};--o:${opac};border-style:${tracejada ? "dashed" : "solid"}"></i>`;

export function desenharRodape(el, situacao) {
  const p = situacao.parametros || {};
  el.innerHTML = `<span class="leg">${amostra(ALAGADO.cor, ALAGADO.borda, false, ALAGADO.opacidade)}alagado agora</span>
    <span class="leg">${amostra(ESTADO.perigo.cor, ESTADO.perigo.cor, true, .3)}água chega em até ${p.horizonte_perigo_h ?? 3} h</span>
    <span class="leg">${amostra(ESTADO.atencao.cor, ESTADO.atencao.cor, true, .3)}pode chegar em até ${p.horizonte_atencao_h ?? 12} h</span>
    <span class="sep">clique num sensor para ver tudo · atualizado às ${hora(situacao.atualizado_em)}</span>`
    + (situacao.ajustado ? ` <b class="dev-aviso">· números simulados (painel dev)</b>` : "");
}
