"""Previsão do nível nas próximas horas: é ela que decide perigo e atenção.

O nível de daqui a k horas é o de agora mais duas parcelas:
1. Tendência: o ritmo atual (média ponderada da subida na última hora e nas últimas 3 h), que vai perdendo
   força com meia-vida T: a onda de cheia de um canal passa em poucas horas, a da lagoa dura dias.
   Somando o ritmo hora a hora: v · (1 − e^(−λk)) / λ, com λ = ln 2 / T. Descendo, vale o mesmo, para baixo.
2. Chuva prevista (Open-Meteo no ponto, próximas 6 h): cada mm vira COEF_CHUVA metros, chegando aos poucos
   até o atraso da bacia (ATRASO_CHUVA_H). Coeficientes a calibrar com o histórico de cada sensor.

A hora em que a água chega nas casas (eta_h) é o primeiro instante, em passos de 15 min, em que a previsão
passa da cota de perigo. Todos os números podem ser trocados por `parametros` (o painel dev usa isso).
"""
import math

PADRAO = {
    "horizonte_perigo_h": 3,       # chega nas casas em até 3 h: PERIGO
    "horizonte_atencao_h": 12,     # chega em até 12 h: ATENÇÃO
    "meia_vida_canal_h": 6,
    "meia_vida_lagoa_h": 24,
    "coef_chuva_canal_m_mm": 0.008,  # 10 mm previstos ≈ +8 cm no canal
    "coef_chuva_lagoa_m_mm": 0.002,
    "atraso_chuva_canal_h": 3,
    "atraso_chuva_lagoa_h": 12,
}
PASSO_H = 0.25


def ritmo(r: dict) -> float | None:
    """Ritmo de agora em m/h: a última hora pesa mais, as 3 h dão estabilidade contra ruído."""
    v1, v3 = r.get("subida_1h_m_h"), r.get("subida_3h_m_h")
    if v1 is not None and v3 is not None:
        return 0.6 * v1 + 0.4 * v3
    return v1 if v1 is not None else v3


def prever(h0: float, v: float | None, chuva_prev_mm: float, lagoa: bool, cota: float | None, p: dict) -> dict:
    """h0 na unidade do modelo (acima do normal no canal, régua na lagoa). Devolve a curva e quando passa da cota."""
    tipo = "lagoa" if lagoa else "canal"
    lam = math.log(2) / p[f"meia_vida_{tipo}_h"]
    atraso = p[f"atraso_chuva_{tipo}_h"]
    chuva_m = (chuva_prev_mm or 0) * p[f"coef_chuva_{tipo}_m_mm"]
    v = v or 0.0

    def nivel(k: float) -> float:
        return h0 + v * (1 - math.exp(-lam * k)) / lam + chuva_m * min(1.0, k / atraso)

    horas = int(p["horizonte_atencao_h"])
    curva = [{"h": k, "m": round(nivel(k), 3)} for k in range(0, horas + 1)]
    eta = None
    if cota is not None:
        if h0 >= cota:
            eta = 0.0
        else:
            k = PASSO_H
            while k <= horas + 1e-9:
                if nivel(k) >= cota:
                    eta = k
                    break
                k += PASSO_H
    def pico(ate_h: float) -> float:
        return max(nivel(k * PASSO_H) for k in range(int(ate_h / PASSO_H) + 1))
    return {"curva": curva, "eta_h": eta, "chuva_m": round(chuva_m, 3),
            "pico_perigo_m": round(pico(p["horizonte_perigo_h"]), 3), "pico_atencao_m": round(pico(horas), 3)}


def texto_eta(eta_h: float) -> str:
    if eta_h <= 0:
        return "agora"
    minutos = round(eta_h * 60 / 15) * 15
    if minutos < 60:
        return f"~{minutos} min"
    h, m = divmod(minutos, 60)
    return f"~{h} h" + (f" {m:02d}" if m else "")
