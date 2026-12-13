// Arte da plataforma (plataforma/app/static/js/config.js e css/app.css), em tamanho de vídeo.
import { loadFont } from "@remotion/google-fonts/Raleway";

const normal = loadFont("normal", { weights: ["300", "400", "500", "600", "700", "800"], subsets: ["latin"] });
loadFont("italic", { weights: ["600"], subsets: ["latin"] });
export const fonte = normal.fontFamily;

export const P = {
  agua: "#90D9ED",
  aguaFunda: "#4FA8D8", // a parte do rio que está cheia
  aguaTexto: "#2f7d94",
  mato: "#CFF1DC",
  cidade: "#F6F5F4",
  bairro: "#b9b4ab",
  rua: "#ffffff",
  ruaBorda: "#dedbd5",
  via: "#D6DFE5",
  viaBorda: "#b8c5ce",
  br: "#8b939a",
  brBorda: "#5f676e",
  txt: "#1d2329",
  txt2: "#5f6b76",
  txt3: "#8a929a",
  lugar: "#5b5346",
  cartao: "#ffffff",
  sombra: "0 4px 20px rgba(20, 30, 40, .14), 0 2px 4px rgba(20, 30, 40, .08)",
  alagadoBorda: "#5fb4d0",
};

export type Estado = "perigo" | "atencao" | "normal";
export const ESTADO: Record<Estado, { cor: string; nome: string }> = {
  perigo: { cor: "#F20000", nome: "Perigo" },
  atencao: { cor: "#F0A01E", nome: "Atenção" },
  normal: { cor: "#6DB52E", nome: "Normal" },
};
