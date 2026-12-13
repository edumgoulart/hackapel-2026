// Acesso à API. Pedidos iguais ao mesmo tempo viram um só; o que não muda (camadas, manchas) fica em memória.
const emAndamento = new Map();
const guardado = new Map();

export async function pega(url, { guardar = false, sinal } = {}) {
  if (guardar && guardado.has(url)) return guardado.get(url);
  if (emAndamento.has(url)) return emAndamento.get(url);
  const p = fetch(url, { signal: sinal })
    .then(r => {
      if (!r.ok) throw Object.assign(new Error(`${r.status} em ${url}`), { status: r.status });
      return r.json();
    })
    .then(d => { if (guardar) guardado.set(url, d); return d; })
    .finally(() => emAndamento.delete(url));
  emAndamento.set(url, p);
  return p;
}

export async function envia(url, metodo, corpo) {
  const r = await fetch(url, { method: metodo, headers: { "Content-Type": "application/json" },
    body: corpo == null ? undefined : JSON.stringify(corpo) });
  if (!r.ok) throw new Error(await r.text());
  return r.status === 204 ? null : r.json();
}

export const api = {
  situacao: () => pega("/api/situacao"),
  simular: ajustes => envia("/api/situacao/simulada", "POST", ajustes),
  sensor: id => pega(`/api/sensores/${encodeURIComponent(id)}`),
  serie: (id, horas = 48) => pega(`/api/sensores/${encodeURIComponent(id)}/serie?horas=${horas}`),
  curva: id => pega(`/api/manchas/${encodeURIComponent(id)}`, { guardar: true }),
  // menos = nível (cm) já alagado: a API devolve só o que falta a água pegar
  mancha: (id, cm, menos) => pega(`/api/manchas/${encodeURIComponent(id)}/${cm}${menos != null ? `?menos=${menos}` : ""}`, { guardar: true }),
  tempo: id => pega(`/api/sensores/${encodeURIComponent(id)}/tempo`),
  aparelho: id => pega(`/api/sensores/${encodeURIComponent(id)}/aparelho`),
  camada: url => pega(url, { guardar: true }),
  vento: () => pega("/api/vento"),
  onde: (lat, lon) => pega(`/api/onde?lat=${lat}&lon=${lon}`),
  criarSensor: s => envia("/api/sensores", "POST", s),
  apagarSensor: id => envia(`/api/sensores/${encodeURIComponent(id)}`, "DELETE"),
};
