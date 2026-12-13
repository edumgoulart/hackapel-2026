// Paleta e constantes. Mapa, legenda e cartões usam só estas cores.
export const P = {
  agua: "#90D9ED",      // toda a água: lagoas, São Gonçalo, rios, arroios e canais (muda só a grossura)
  aguaTexto: "#2f7d94", // nome dos rios (o azul da água, mais escuro para ler)
  mato: "#CFF1DC",      // fora da cidade
  cidade: "#F6F5F4",    // área urbana (bairros)
  via: "#D6DFE5", viaBorda: "#b8c5ce",
  br: "#8b939a", brBorda: "#5f676e",  // BRs: cinza escuro, mais forte que as avenidas
  baixa: "#9b87c9",     // casas até 1 m acima do curso d'água
  vento: "#111111",
};

// Estado do sensor: a cor da bola, da mancha e do aviso.
export const ESTADO = {
  perigo: { cor: "#F20000", nome: "Perigo", texto: "a água deve chegar nas casas em poucas horas" },
  atencao: { cor: "#F0A01E", nome: "Atenção", texto: "a água pode chegar nas casas nas próximas horas" },
  normal: { cor: "#6DB52E", nome: "Normal", texto: "sem risco agora" },
  sem_dado: { cor: "#9AA0A6", nome: "Sem dado", texto: "sem leitura recente" },
};
// Área que JÁ está embaixo d'água: o azul da água do mapa, mais transparente (a zona de aviso é vermelha/amarela).
export const ALAGADO = { cor: "#90D9ED", borda: "#5fb4d0", opacidade: .7, nome: "Alagado agora" };

export const ORDEM_ESTADO = { perigo: 3, atencao: 2, normal: 1, sem_dado: 0 };

export const TENDENCIA = { sobe: "subindo", desce: "descendo", estavel: "variação irrelevante" };

// Mapa limitado ao município de Pelotas, com folga.
export const LIMITES = [[-31.87, -52.68], [-31.29, -51.96]];
export const INICIO = { centro: [-31.755, -52.33], zoom: 13 };
export const ZOOM_ROTULO_SENSOR = 12.5;   // abaixo disso, só a bola do sensor
export const ATUALIZA_MS = 10_000;        // situação (sensores e avisos)
export const ATUALIZA_VENTO_MS = 10 * 60_000;
// Vento no mapa só na beira da lagoa: é onde ele represa a água (HARDWARE_ESTACAO.md, 5.1).
// Sensores: Trapiche do Laranjal e Pontal da Barra (pelo começo do id); seta solta: estação da DC-RS na Colônia Z3.
export const VENTO_RIBEIRINHO = { sensores: ["trapiche", "pontal"], estacoes: ["dcrs-z3"] };
export const temVento = s => VENTO_RIBEIRINHO.sensores.some(p => s.id.startsWith(p));

// Camadas dos botões do topo. Cada uma só é baixada da API na primeira vez que liga.
// (As rotas de 2024, do mapa de risco e das sugestões continuam na API, só não têm botão.)
const dique = p => p.local_dique === "Dentro do Dique"
  ? "Dentro do dique: protegido enquanto o dique e as casas de bombas funcionarem" : "Fora do dique: sem proteção";

export const TEMATICAS = [
  // Cotas do Decreto 7.072/2025: terreno abaixo de 2 m / 4 m de altitude. Dito pelo que importa: até onde a água
  // chega se a lagoa (régua do Porto, no São Gonçalo) subir até ali. Em maio de 2024 ela chegou a 3,13 m.
  { id: "cota2", nome: "Alaga com a lagoa a 2 m", cor: "#8DBBE8", url: "/api/camadas/cotas?ate_m=2", padrao: false, soSimulacao: true,
    explica: "Terreno abaixo de 2 m de altitude: fica embaixo d'água se a lagoa chegar a 2 m na régua do Porto (em maio de 2024 chegou a 3,13 m)",
    estilo: { color: "#5d93cf", weight: 1, dashArray: "4 3", fillColor: "#8DBBE8", fillOpacity: .38 },
    dica: p => `<b>Alaga com a lagoa a 2 m</b> (terreno abaixo de 2 m)<br>${dique(p)}` },
  { id: "cota4", nome: "Alaga com a lagoa a 4 m", cor: "#B7D2EE", url: "/api/camadas/cotas?ate_m=4", padrao: false, soSimulacao: true,
    explica: "Terreno abaixo de 4 m de altitude: fica embaixo d'água se a lagoa chegar a 4 m na régua do Porto (em maio de 2024 chegou a 3,13 m)",
    estilo: { color: "#8fb4dc", weight: 1, dashArray: "4 3", fillColor: "#B7D2EE", fillOpacity: .32 },
    dica: p => `<b>Alaga com a lagoa a ${p.faixa === "0-2m" ? "2 m" : "4 m"}</b> (terreno ${p.faixa === "0-2m" ? "abaixo de 2 m" : "entre 2 e 4 m"})<br>${dique(p)}` },
  { id: "baixas", nome: "Casas só 1 m acima do canal",
    explica: "Casas com o chão até 1 m acima da água do canal ou arroio mais próximo (relevo LIDAR)", cor: "#9b87c9", url: "/api/camadas/manchas_baixas", padrao: false,
    estilo: { color: "#9b87c9", weight: 1, opacity: .75, fillColor: "#9b87c9", fillOpacity: .3 },
    dica: p => `<b>${(p.domicilios || 0).toLocaleString("pt-BR")} casas</b> até 1 m acima do curso d'água<br>${p.curso || ""}` },
  { id: "escolas", nome: "Escolas e faculdades", explica: "Escolas estaduais, municipais e particulares (kit) e faculdades e ensino técnico (OpenStreetMap)",
    cor: "#c2702b", url: "/api/camadas/escolas", padrao: false, pontos: "escola",
    dica: p => `<b>${p.nome}</b><br>${p.tipo}${p.altitude_m != null ? ` · terreno a ${String(p.altitude_m).replace(".", ",")} m` : ""}${p.alagado_2024 ? "<br>alagou em 2024" : ""}` },
  { id: "saude", nome: "UBS e hospitais", explica: "Unidades básicas de saúde e hospitais", cor: "#1f8a70", url: "/api/camadas/saude", padrao: false, pontos: "saude",
    dica: p => `<b>${p.nome}</b><br>${p.tipo}${p.altitude_m != null ? ` · terreno a ${String(p.altitude_m).replace(".", ",")} m` : ""}` },
];
