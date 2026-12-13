"""Gera leituras de mentira, de hora em hora, para os sensores próprios (os que ainda não existem).

Serve para o mapa não ficar vazio e para testar a ingestão como o modelo de IA vai fazer.
O nível normal de cada sensor fica abaixo da cota em que a água começa a pegar casas (vem da mancha
pré-calculada, em /api/situacao). Para a demo:
  --evento <ids>   esses sensores sobem nas últimas 6 h até passar da cota (PERIGO, mancha vermelha);
  --atencao <ids>  esses sobem até ficar a poucos cm da cota (ATENÇÃO, mancha amarela).

Uso (com a API rodando):
    .venv/bin/python plataforma/scripts/simular.py --horas 72
    .venv/bin/python plataforma/scripts/simular.py --horas 72 --evento santa-barbara --atencao sg-porto,dunas --continuo 60
"""
import argparse
import json
import math
import random
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

JANELA_H = 6  # a subida dura as últimas 6 h
CENARIO = {"alagado": (-0.12, 0.03), "evento": (0.10, 0.065), "atencao": (0.18, 0.04), "atencao_lagoa": (0.25, 0.04)}  # (falta até a cota em m, ritmo m/h)


def radio(s, horas_atras):
    """Sinal NB-IoT e bateria do aparelho: cada sensor tem o seu sinal típico; a bateria cai devagar."""
    r = random.Random(s["id"])
    sinal, bateria = r.uniform(-104, -72), r.uniform(62, 98)
    return {"sinal_dbm": round(sinal + random.gauss(0, 2.5)), "bateria_pct": round(min(100, bateria + horas_atras * 0.02), 1)}


def chamar(base, metodo, rota, corpo=None, chave=None):
    req = urllib.request.Request(base + rota, method=metodo, data=None if corpo is None else json.dumps(corpo).encode(),
                                 headers={"Content-Type": "application/json", **({"X-Chave": chave} if chave else {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8000")
    ap.add_argument("--horas", type=int, default=72)
    ap.add_argument("--alagado", default="", help="ids (vírgula) que já passaram da cota: água nas casas agora")
    ap.add_argument("--evento", default="", help="ids (vírgula) a ~2 h de passar da cota das casas")
    ap.add_argument("--atencao", default="", help="ids (vírgula) que sobem até ficar perto da cota")
    ap.add_argument("--chave", default=None)
    ap.add_argument("--semente", type=int, default=7)
    ap.add_argument("--continuo", type=float, default=0, help="depois do histórico, manda leitura nova a cada N segundos")
    a = ap.parse_args()
    random.seed(a.semente)

    agora = datetime.now(ZoneInfo("America/Sao_Paulo")).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    evento, atencao = set(filter(None, a.evento.split(","))), set(filter(None, a.atencao.split(",")))
    alagado = set(filter(None, a.alagado.split(",")))
    sensores = [s for s in chamar(a.base, "GET", "/api/situacao")["sensores"]
                if s["origem"] == "proprio" and not s["id"].startswith("replay")]
    for s in sensores:
        # o normal de cada sensor depende só do id: rodar de novo (com qualquer --horas) dá o mesmo normal
        rs = random.Random(f"{a.semente}-{s['id']}")
        base = 1.2 if s["tipo"] == "lagoa" else rs.uniform(0.3, 0.9)
        cota = s.get("cota_perigo_m")
        if cota and s.get("modelo") == "lagoa":
            base = min(base, cota - rs.uniform(0.6, 0.9))  # régua normal: longe das casas
        # Quase tudo é ANTES da água chegar: o alerta sai pela previsão (app/previsao.py).
        # alagado: já 12 cm acima da cota, subindo 3 cm/h (água nas casas agora: mancha azul);
        # evento: a 10 cm da cota subindo ~6 cm/h (chega em ~2 h: perigo);
        # atenção: a 18 cm (canal) ou 25 cm (lagoa) subindo ~4 cm/h (chega em ~8 h).
        lagoa = s.get("modelo") == "lagoa"
        ref = 0 if lagoa else base           # canal: a cota é subida acima do normal; lagoa: a régua
        cota_ref = cota if cota else 1.0      # sem mancha: 1 m acima do normal
        cen = (CENARIO["alagado"] if s["id"] in alagado else CENARIO["evento"] if s["id"] in evento
               else CENARIO["atencao_lagoa" if lagoa else "atencao"] if s["id"] in atencao else None)
        alvo = ritmo = None
        if cen:
            alvo, ritmo = ref + cota_ref - cen[0], cen[1]
        leit = []
        for i in range(a.horas, -1, -1):
            t = agora - timedelta(hours=i)
            nivel = base + 0.05 * math.sin(2 * math.pi * t.hour / 24) + random.gauss(0, 0.005)
            if alvo is not None and i <= JANELA_H:  # ritmo crescendo até ritmo final na última hora
                nivel = max(nivel, alvo - ritmo * (i - i * i / (2 * JANELA_H)))
            leit.append({"ts": t.isoformat(), "nivel_m": round(nivel, 3), "confianca": round(random.uniform(0.85, 0.99), 2),
                         **radio(s, i)})
        r = chamar(a.base, "POST", "/api/leituras", {"sensor_id": s["id"], "fonte": "simulado", "leituras": leit}, a.chave)
        print(f"{s['id']:<18} {r['inseridas']} leituras  [{r['estado']}]",
              *[f"\n    → {e['evento']} {e['nivel']}: {e.get('mensagem', e['regra'])}" for e in r["alertas"]])
        s["_base"], s["_ultimo"], s["_ritmo"] = base, leit[-1]["nivel_m"], ritmo
    subindo = evento | atencao | alagado

    # Modo contínuo: manda uma leitura nova por sensor a cada N segundos, com a hora real.
    while a.continuo:
        time.sleep(a.continuo)
        t = datetime.now(ZoneInfo("America/Sao_Paulo")).replace(tzinfo=None, microsecond=0)
        for s in list(sensores):
            # quem está em evento segue subindo no mesmo ritmo; o resto oscila em volta do normal
            s["_ultimo"] += (s["_ritmo"] or 0) * a.continuo / 3600
            alvo = s["_ultimo"] if s["id"] in subindo else s["_base"] + 0.05 * math.sin(2 * math.pi * t.hour / 24)
            try:
                r = chamar(a.base, "POST", "/api/leituras", {"sensor_id": s["id"], "fonte": "simulado", "leituras": [
                    {"ts": t.isoformat(), "nivel_m": round(alvo + random.gauss(0, 0.01), 3), **radio(s, 0)}]}, a.chave)
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                print(f"{t:%H:%M} {s['id']}: apagado no painel, deixa de simular", flush=True)  # e segue com os outros
                sensores.remove(s)
                continue
            except urllib.error.URLError:  # servidor reiniciando: tenta de novo na próxima rodada
                print(f"{t:%H:%M} servidor fora do ar, tenta no próximo minuto", flush=True)
                break
            for e in r["alertas"]:
                print(f"{t:%H:%M} {s['id']}: {e['evento']} {e['nivel']} {e.get('mensagem', e['regra'])}", flush=True)


if __name__ == "__main__":
    main()
