// Formatação e pequenos ajudantes.
const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ESC[c]);

export const num = (v, casas = 2) => v == null ? "—" : Number(v).toFixed(casas).replace(".", ",");
export const metros = (v, casas = 2) => v == null ? "—" : `${num(v, casas)} m`;
export const inteiro = v => v == null ? "—" : Math.round(v).toLocaleString("pt-BR");
export const hora = ts => ts ? ts.slice(11, 16) : "—";
export const dataHora = ts => ts ? `${ts.slice(8, 10)}/${ts.slice(5, 7)} ${ts.slice(11, 16)}` : "—";

export function h(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}

// Marca no contêiner do mapa os níveis de zoom; cada rótulo com classe zmin-N some abaixo do zoom N.
// Assim o zoom não cria nem apaga nada: só troca classes.
export const NIVEIS_ZOOM = [10, 11.5, 12, 12.5, 13, 13.5, 14, 14.5, 15];
export const cls = z => String(z).replace(".", "_");
