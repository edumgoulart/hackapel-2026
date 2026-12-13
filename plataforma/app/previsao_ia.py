"""Previsão do nível por gradient boosting (LightGBM). AINDA NÃO ESTÁ LIGADA À PLATAFORMA.

Fica pronta para quando houver histórico. Nenhum módulo importa este arquivo, e o `lightgbm` só é importado dentro
das funções que treinam ou carregam o modelo (instalar com `uv pip install --python .venv/bin/python lightgbm`).

O que ficou definido
- Um modelo só para todas as estações, com o tipo (canal, arroio, lagoa) e a bacia como colunas. Cada estação
  sozinha tem pouco histórico; juntas, elas somam eventos de cheia.
- O alvo é quanto o nível sobe em 1, 3, 6 e 12 h, não o nível em si. E o modelo aprende só a CORREÇÃO da fórmula
  de app/previsao.py: previsão = fórmula + correção. A fórmula continua como piso e plano B. Estação sem histórico,
  ou tipo e horizonte em que o modelo não errou menos que ela nas subidas do período de teste, usa só a fórmula.
- Três respostas por horizonte, por regressão de quantis: p10, p50 e p90. Isso casa com os alertas de hoje:
  PERIGO quando a p50 passa da cota em até 3 h ("deve chegar"); ATENÇÃO quando a p90 passa em até 12 h ("pode chegar").
- Entradas escolhidas pela hidrologia, não "todas as estações": a própria estação, a chuva dela e da bacia, a chuva
  prevista, a estação a montante, o nível do São Gonçalo (remanso) e o vento. Estação offline vira NaN, e o
  LightGBM segue funcionando sem ela.
- Treino e teste separados por data, nunca ao acaso. A chuva prevista do treino tem que ser a previsão que existia
  na hora (tabela chuva_prevista_hist, abaixo). Usar a chuva que caiu depois seria trapaça.
- Cada alerta vem com o porquê: a contribuição de cada variável (pred_contrib do LightGBM, o mesmo valor do SHAP).

Como ligar depois
1. criar_tabelas(c) e passar a gravar cada coleta do Open-Meteo em chuva_prevista_hist, sem sobrescrever.
2. Treinar (da raiz do repositório): .venv/bin/python -m plataforma.app.previsao_ia --corte 2026-11-15
   Grava os 12 modelos e o meta.json em plataforma/dados/modelo_ia/.
3. Em risco.classificar: ModeloIA.carregar() uma vez; prever_agora(c, agora) e decidir() no lugar de
   previsao.prever. gravar(c, ...) guarda cada previsão para comparar com o que aconteceu e retreinar.
"""
import json
import math
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from . import analise, config, previsao

PASTA_MODELO = config.PASTA / "dados" / "modelo_ia"
HORIZONTES_H = (1, 3, 6, 12)
QUANTIS = (0.1, 0.5, 0.9)
CHUVA_PASSADA_H = (1, 3, 6, 24, 72)   # a de 72 h diz se o solo já está encharcado
CHUVA_PREVISTA_H = (1, 3, 6, 12)
VENTO_MEDIA_H = (12, 24)
AQUECIMENTO_D = 8                     # dias antes da janela: 7 para o "normal" do sensor e folga para a chuva de 72 h
FONTES_FORA_DO_TREINO = ("simulado",)
LIMIAR_SUBIDA_M = 0.05                # "hora de subida": pesa mais no treino e é onde o erro é medido
PESO_SUBIDA = 5.0                     # 99% das horas são "nada acontece"
MIN_SUBIDAS_TESTE = 20                # menos que isso no teste: não dá para dizer que o modelo ganhou da fórmula
PARAMETROS = {"learning_rate": 0.03, "num_leaves": 15, "min_data_in_leaf": 40, "feature_fraction": 0.8,
              "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0, "verbose": -1, "seed": 42}

# Ligação física entre estações (de montante para jusante), conferida pela posição no mapa. Vale a primeira que
# tiver dado. O atraso da água até a estação fica com o modelo: ele recebe a subida de 3 e de 6 h da de cima.
MONTANTE = {
    "ap-br116": ["ana-88851000"],
    "ap-adolfo-fetter": ["ap-br116", "ana-88851000"],
    "ap-foz": ["ap-adolfo-fetter", "ap-br116", "ana-88851000"],
    "fragata": ["fragata-passo-carros"],
    "santa-barbara": ["sb-barragem"],
}
LAGOA_REF = ["sg-porto", "ana-88690050"]  # com o São Gonçalo alto o canal não escoa (remanso)

ENTRADAS = (
    ["nivel_entrada_m", "acima_normal_m", "subida_1h_m", "subida_3h_m", "subida_6h_m", "hora", "mes"]
    + [f"chuva_{k}h_mm" for k in CHUVA_PASSADA_H]
    + [f"chuva_prev_{k}h_mm" for k in CHUVA_PREVISTA_H]
    + ["montante_acima_normal_m", "montante_subida_3h_m", "montante_subida_6h_m", "lagoa_nivel_m", "lagoa_subida_6h_m"]
    + [f"vento_de_{d}_{k}h_kmh" for d in ("sul", "leste") for k in VENTO_MEDIA_H]
    + [f"formula_{h}h_m" for h in HORIZONTES_H]
    + ["tipo", "bacia"]
)
CATEGORICAS = ["tipo", "bacia"]

ESQUEMA = """
CREATE TABLE IF NOT EXISTS chuva_prevista_hist (  -- cada coleta do Open-Meteo, sem sobrescrever: o que se sabia na hora
    sensor_id TEXT NOT NULL,
    emitida_em TEXT NOT NULL,                     -- hora local da coleta
    ts TEXT NOT NULL,                             -- hora prevista
    chuva_mm REAL,
    PRIMARY KEY (sensor_id, emitida_em, ts)
);
CREATE TABLE IF NOT EXISTS previsoes_ia (         -- o que o modelo disse, para comparar depois e retreinar
    sensor_id TEXT NOT NULL,
    feita_em TEXT NOT NULL,
    horizonte_h INTEGER NOT NULL,
    dh_p10_m REAL, dh_p50_m REAL, dh_p90_m REAL,  -- subida prevista, já com a fórmula somada
    formula_m REAL,
    versao TEXT,
    PRIMARY KEY (sensor_id, feita_em, horizonte_h)
);
"""


def criar_tabelas(c):
    c.executescript(ESQUEMA)


# ---------- dados por hora ----------

def _tem_tabela(c, nome: str) -> bool:
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (nome,)).fetchone() is not None


def _larga(d: pd.DataFrame, coluna: str, idx: pd.DatetimeIndex, soma: bool) -> pd.DataFrame:
    """Tabela hora × sensor: média do nível ou soma da chuva em cada hora."""
    if d.empty:
        return pd.DataFrame(index=idx)
    g = d.groupby(["sensor_id", d.ts.dt.floor("h")])[coluna]
    return (g.sum(min_count=1) if soma else g.mean()).unstack(0).reindex(idx)


def _chuva_prevista(c, ini: datetime, fim: datetime, ao_vivo: bool) -> pd.DataFrame:
    """Para cada sensor e hora t: a chuva prevista em (t, t+k], pela última previsão emitida até t."""
    if ao_vivo:  # a previsão de agora, que fica sobrescrita em chuva_modelo
        prev = pd.read_sql_query("SELECT sensor_id, ts, chuva_mm FROM chuva_modelo WHERE ts>=? AND ts<=?", c,
                                 params=[analise.ts(ini), analise.ts(fim)], parse_dates=["ts"])
        prev["emitida_em"] = prev.ts.min()
    elif _tem_tabela(c, "chuva_prevista_hist"):
        prev = pd.read_sql_query("SELECT sensor_id, emitida_em, ts, chuva_mm FROM chuva_prevista_hist "
                                 "WHERE ts>=? AND ts<=?", c, params=[analise.ts(ini), analise.ts(fim)],
                                 parse_dates=["ts", "emitida_em"])
    else:  # sem o histórico das previsões, as colunas ficam vazias e o modelo aprende sem elas
        prev = pd.DataFrame(columns=["sensor_id", "emitida_em", "ts", "chuva_mm"])
    colunas = [f"chuva_prev_{k}h_mm" for k in CHUVA_PREVISTA_H]
    if prev.empty:
        return pd.DataFrame(columns=["sensor_id", "ts", *colunas])
    prev = prev.sort_values(["sensor_id", "emitida_em", "ts"]).reset_index(drop=True)
    g = prev.groupby(["sensor_id", "emitida_em"]).chuva_mm
    soma = 0
    for j in range(1, max(CHUVA_PREVISTA_H) + 1):  # cada emissão vem hora a hora, sem buraco
        soma = soma + g.shift(-j)
        if j in CHUVA_PREVISTA_H:
            prev[f"chuva_prev_{j}h_mm"] = soma
    prev = prev[prev.emitida_em <= prev.ts]
    return prev.groupby(["sensor_id", "ts"])[colunas].last().reset_index()


def _vento(c, ini: datetime, fim: datetime, idx: pd.DatetimeIndex) -> pd.DataFrame:
    """Médias móveis do vento de sul e de leste (km/h), juntando as estações: o vento é regional.
    O modelo aprende sozinho qual direção represa a lagoa; não precisa escolher uma."""
    if not _tem_tabela(c, "vento"):
        return pd.DataFrame(np.nan, index=idx, columns=[x for x in ENTRADAS if x.startswith("vento_")])
    d = pd.read_sql_query("SELECT ts, dir_graus, vel_kmh FROM vento WHERE ts>=? AND ts<=?", c,
                          params=[analise.ts(ini), analise.ts(fim)], parse_dates=["ts"])
    rad = np.radians(d.dir_graus)  # de onde o vento vem: 0 = norte, 90 = leste
    d["sul"], d["leste"] = -d.vel_kmh * np.cos(rad), d.vel_kmh * np.sin(rad)
    h = d.groupby(d.ts.dt.floor("h"))[["sul", "leste"]].mean().reindex(idx)
    return pd.DataFrame({f"vento_de_{x}_{k}h_kmh": h[x].rolling(k, min_periods=k // 3).mean()
                         for x in ("sul", "leste") for k in VENTO_MEDIA_H}, index=idx)


def _normal(n: pd.Series) -> pd.Series:
    """O mesmo "normal" de analise.normal: mediana dos últimos 7 dias, sem as últimas 6 h."""
    return n.shift(6).rolling(7 * 24 - 6, min_periods=12).median()


def _primeira(larga: pd.DataFrame, ids: list[str], idx: pd.DatetimeIndex) -> pd.Series:
    for i in ids:
        if i in larga and larga[i].notna().any():
            return larga[i]
    return pd.Series(np.nan, index=idx)


def formula(v: pd.Series, chuva_6h: pd.Series, lagoa: bool, k: float, p: dict = previsao.PADRAO) -> pd.Series:
    """Subida em k horas pela fórmula de previsao.prever (a mesma conta, em vetor): tendência + chuva prevista."""
    tipo = "lagoa" if lagoa else "canal"
    lam = math.log(2) / p[f"meia_vida_{tipo}_h"]
    chuva_m = chuva_6h.fillna(0) * p[f"coef_chuva_{tipo}_m_mm"]
    return v.fillna(0) * (1 - math.exp(-lam * k)) / lam + chuva_m * min(1.0, k / p[f"atraso_chuva_{tipo}_h"])


def montar_tabela(c, de: datetime, ate: datetime, fontes_fora=FONTES_FORA_DO_TREINO, ao_vivo: bool = False) -> pd.DataFrame:
    """Uma linha por estação e por hora entre `de` e `ate`: as entradas, a fórmula e, se já houver o futuro, a subida
    real (real_{h}h_m) e o alvo do modelo (alvo_{h}h_m = real − fórmula)."""
    ini, fim = de - timedelta(days=AQUECIMENTO_D), ate + timedelta(hours=max(HORIZONTES_H))
    idx = pd.date_range(pd.Timestamp(ini).floor("h"), pd.Timestamp(fim).floor("h"), freq="h")
    q = "SELECT sensor_id, ts, nivel_m, chuva_mm FROM leituras WHERE ts>=? AND ts<=?"
    if fontes_fora:
        q += f" AND fonte NOT IN ({','.join('?' * len(fontes_fora))})"
    d = pd.read_sql_query(q, c, params=[analise.ts(ini), analise.ts(fim), *fontes_fora], parse_dates=["ts"])
    nivel, chuva = _larga(d, "nivel_m", idx, soma=False), _larga(d, "chuva_mm", idx, soma=True)
    m = pd.read_sql_query("SELECT sensor_id, ts, chuva_mm FROM chuva_modelo WHERE ts>=? AND ts<=?", c,
                          params=[analise.ts(ini), analise.ts(fim)], parse_dates=["ts"])
    chuva_modelo = _larga(m, "chuva_mm", idx, soma=True)
    prevista = _chuva_prevista(c, ini, fim, ao_vivo)
    vento = _vento(c, ini, fim, idx)
    lagoa_n = _primeira(nivel, LAGOA_REF, idx)
    sensores = c.execute("SELECT id, tipo, subbacia FROM sensores WHERE ativo=1 AND tipo != 'estacao'").fetchall()
    bacia_de = {s["id"]: s["subbacia"] for s in sensores}

    partes = []
    for s in sensores:
        sid = s["id"]
        if sid not in nivel:
            continue
        n = nivel[sid]
        normal = _normal(n)
        lagoa = s["tipo"] == "lagoa"
        f = pd.DataFrame(index=idx)
        f["sensor_id"], f["tipo"], f["bacia"] = sid, s["tipo"], s["subbacia"] or "sem_bacia"
        f["ts"], f["hora"], f["mes"] = idx, idx.hour, idx.month
        f["acima_normal_m"] = n - normal
        f["nivel_entrada_m"] = n if lagoa else f.acima_normal_m  # a mesma "entrada" de risco.classificar
        for k in (1, 3, 6):
            f[f"subida_{k}h_m"] = n.diff(k)

        vizinhas = [i for i, b in bacia_de.items() if b and b == s["subbacia"] and i in chuva]
        bacia = chuva[vizinhas].mean(axis=1) if vizinhas else pd.Series(np.nan, index=idx)
        propria = chuva[sid] if sid in chuva else pd.Series(np.nan, index=idx)
        do_modelo = chuva_modelo[sid] if sid in chuva_modelo else pd.Series(np.nan, index=idx)
        caiu = propria.combine_first(bacia).combine_first(do_modelo)  # medida aqui > medida na bacia > Open-Meteo
        for k in CHUVA_PASSADA_H:
            f[f"chuva_{k}h_mm"] = caiu.rolling(k, min_periods=1).sum()
        pv = prevista[prevista.sensor_id == sid].set_index("ts").reindex(idx)
        for k in CHUVA_PREVISTA_H:
            f[f"chuva_prev_{k}h_mm"] = pd.to_numeric(pv.get(f"chuva_prev_{k}h_mm", np.nan))

        mont = _primeira(nivel, MONTANTE.get(sid, []), idx)
        f["montante_acima_normal_m"] = mont - _normal(mont)
        f["montante_subida_3h_m"], f["montante_subida_6h_m"] = mont.diff(3), mont.diff(6)
        f["lagoa_nivel_m"], f["lagoa_subida_6h_m"] = lagoa_n, lagoa_n.diff(6)
        f = f.join(vento)

        v1, v3 = n.diff(1), n.diff(3) / 3  # o ritmo de previsao.ritmo, em m/h
        v = (0.6 * v1 + 0.4 * v3).fillna(v1).fillna(v3)
        for h in HORIZONTES_H:
            f[f"formula_{h}h_m"] = formula(v, f.chuva_prev_6h_mm, lagoa, h)
            f[f"real_{h}h_m"] = n.shift(-h) - n
            f[f"alvo_{h}h_m"] = f[f"real_{h}h_m"] - f[f"formula_{h}h_m"]
        partes.append(f)

    if not partes:
        return pd.DataFrame(columns=["sensor_id", "ts", *ENTRADAS])
    t = pd.concat(partes, ignore_index=True)
    return t[(t.ts >= pd.Timestamp(de).floor("h")) & (t.ts <= pd.Timestamp(ate))].reset_index(drop=True)


# ---------- treino ----------

def _matriz(t: pd.DataFrame, categorias: dict) -> pd.DataFrame:
    X = t.reindex(columns=ENTRADAS)  # coluna que faltar (fonte sem dado nenhum) entra vazia
    numericas = [x for x in ENTRADAS if x not in CATEGORICAS]
    X[numericas] = X[numericas].astype(float)  # coluna toda vazia vem como object
    for col in CATEGORICAS:  # as mesmas categorias do treino, senão o código de cada uma muda
        X[col] = pd.Categorical(X[col], categories=categorias[col])
    return X


def _arquivo(h: int, q: float) -> str:
    return f"h{h}_p{round(q * 100)}.txt"


def treinar(tabela: pd.DataFrame, corte: str, pasta: Path = PASTA_MODELO, excluir=(), rodadas: int = 3000) -> dict:
    """Treina os 12 modelos (4 horizontes × 3 quantis). Antes de `corte`: treino. Depois: teste.

    `excluir`: períodos (início, fim) que vão para o teste mesmo estando antes do corte, como o evento de 16/08,
    para mostrar na demo quantas horas antes o modelo teria avisado. Dentro do treino, os últimos 20% (por data)
    servem para parar cedo, antes de o modelo decorar os dados.
    """
    import lightgbm as lgb

    corte = pd.Timestamp(corte)
    fora = np.zeros(len(tabela), dtype=bool)
    for a, b in excluir:
        fora |= tabela.ts.between(pd.Timestamp(a), pd.Timestamp(b)).to_numpy()
    antes = (tabela.ts < corte).to_numpy() & ~fora
    com_dado = antes & tabela[f"real_{HORIZONTES_H[0]}h_m"].notna().to_numpy()  # os 20% são das horas com nível
    if not com_dado.any():
        raise ValueError("nenhuma hora com nível antes do corte: falta histórico para treinar")
    t0, t1 = tabela.ts[com_dado].min(), tabela.ts[com_dado].max()
    parada = t0 + (t1 - t0) * 0.8
    treino, valida = tabela[antes & (tabela.ts < parada).to_numpy()], tabela[antes & (tabela.ts >= parada).to_numpy()]
    teste = tabela[(tabela.ts >= corte).to_numpy() | fora]
    cats = {col: sorted(tabela[col].dropna().unique().tolist()) for col in CATEGORICAS}

    pasta.mkdir(parents=True, exist_ok=True)
    meta = {"versao": datetime.now().strftime("%Y%m%d-%H%M"), "entradas": ENTRADAS, "categorias": cats,
            "horizontes_h": list(HORIZONTES_H), "quantis": list(QUANTIS), "corte": str(corte),
            "treino": [str(t0), str(t1)], "excluidos": [list(map(str, e)) for e in excluir], "iteracoes": {}}
    if tabela[[f"chuva_prev_{k}h_mm" for k in CHUVA_PREVISTA_H]].isna().all().all():
        meta["aviso"] = "treinado sem chuva prevista: falta o histórico em chuva_prevista_hist"

    for h in HORIZONTES_H:
        alvo = f"alvo_{h}h_m"
        tr, va = treino[treino[alvo].notna()], valida[valida[alvo].notna()]
        if tr.empty:
            raise ValueError(f"nenhuma hora com nível em t e em t+{h} h antes do corte: falta histórico para treinar")
        peso =lambda t: np.where(t[f"real_{h}h_m"] >= LIMIAR_SUBIDA_M, PESO_SUBIDA, 1.0)  # noqa: E731
        for q in QUANTIS:
            dtr = lgb.Dataset(_matriz(tr, cats), tr[alvo], weight=peso(tr), categorical_feature=CATEGORICAS)
            parar = {}
            if len(va):  # sem dado para parar cedo (histórico curto), treina as `rodadas` todas
                dva = lgb.Dataset(_matriz(va, cats), va[alvo], weight=peso(va), reference=dtr)
                parar = {"valid_sets": [dva], "callbacks": [lgb.early_stopping(100, verbose=False)]}
            b = lgb.train({**PARAMETROS, "objective": "quantile", "alpha": q}, dtr, num_boost_round=rodadas, **parar)
            b.save_model(str(pasta / _arquivo(h, q)), num_iteration=b.best_iteration or None)
            meta["iteracoes"][_arquivo(h, q)] = b.best_iteration or b.current_iteration()

    (pasta / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    meta["validacao"] = avaliar(ModeloIA.carregar(pasta), teste)
    meta["usar"] = {tipo: [int(h) for h, r in hs.items() if r["usar"]] for tipo, hs in meta["validacao"].items()}
    (pasta / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    return meta


def _mae(a, b) -> float:
    return round(float(np.mean(np.abs(np.asarray(a) - np.asarray(b)))), 4)


def avaliar(modelo: "ModeloIA", tabela: pd.DataFrame) -> dict:
    """Erro no teste, por tipo e horizonte: "nível parado", fórmula e modelo, no geral e nas horas de subida.
    O modelo só é usado onde errar menos que a fórmula nas subidas, com subidas suficientes para medir."""
    p = modelo.prever(tabela, so_validado=False)
    out = {}
    for tipo, g in tabela.groupby("tipo"):
        for h in HORIZONTES_H:
            real = g[f"real_{h}h_m"]
            ok = (real.notna() & g.nivel_entrada_m.notna()).to_numpy()
            if not ok.any():
                continue
            r, f = real[ok], g.loc[ok, f"formula_{h}h_m"]
            m, p10, p90 = (p.loc[g.index[ok], f"dh_{h}h_p{x}"] for x in (50, 10, 90))
            sub = (r >= LIMIAR_SUBIDA_M).to_numpy()
            res = {"horas": int(ok.sum()), "horas_subindo": int(sub.sum()),
                   "mae_parado_m": _mae(r, 0), "mae_formula_m": _mae(r, f), "mae_modelo_m": _mae(r, m),
                   "dentro_p10_p90": round(float(((r >= p10) & (r <= p90)).mean()), 3)}  # o certo é perto de 0,8
            if sub.any():
                res["mae_subidas_formula_m"], res["mae_subidas_modelo_m"] = _mae(r[sub], f[sub]), _mae(r[sub], m[sub])
            res["usar"] = bool(res["horas_subindo"] >= MIN_SUBIDAS_TESTE
                               and res["mae_subidas_modelo_m"] < res["mae_subidas_formula_m"])
            out.setdefault(tipo, {})[str(h)] = res
    return out


# ---------- uso ----------

class ModeloIA:
    def __init__(self, boosters: dict, meta: dict):
        self.boosters, self.meta = boosters, meta

    @classmethod
    def carregar(cls, pasta: Path = PASTA_MODELO) -> "ModeloIA | None":
        """None se ainda não houver modelo treinado: aí vale só a fórmula."""
        if not (pasta / "meta.json").exists():
            return None
        import lightgbm as lgb
        meta = json.loads((pasta / "meta.json").read_text())
        boosters = {(h, q): lgb.Booster(model_file=str(pasta / _arquivo(h, q)))
                    for h in meta["horizontes_h"] for q in meta["quantis"]}
        return cls(boosters, meta)

    def usa(self, tipo: str, h: int) -> bool:
        return h in self.meta.get("usar", {}).get(tipo, [])

    def prever(self, tabela: pd.DataFrame, so_validado: bool = True) -> pd.DataFrame:
        """Subida prevista (m) em cada horizonte e quantil: colunas dh_{h}h_p10, _p50 e _p90, já com a fórmula.
        Com so_validado, tipo e horizonte em que o modelo não ganhou da fórmula recebem só a fórmula."""
        X = _matriz(tabela, self.meta["categorias"])
        out = pd.DataFrame(index=tabela.index)
        for h in self.meta["horizontes_h"]:
            base = tabela[f"formula_{h}h_m"].fillna(0)
            cols = [f"dh_{h}h_p{round(q * 100)}" for q in self.meta["quantis"]]
            for col, q in zip(cols, self.meta["quantis"]):
                out[col] = base + self.boosters[(h, q)].predict(X)
            out[cols] = np.sort(out[cols].to_numpy(), axis=1)  # os quantis podem se cruzar: p10 ≤ p50 ≤ p90
            if so_validado:
                sem = ~tabela.tipo.map(lambda t: self.usa(t, h)).to_numpy(dtype=bool)
                out.loc[sem, cols] = np.repeat(base.to_numpy()[sem, None], len(cols), axis=1)
        return out

    def prever_agora(self, c, agora: datetime) -> pd.DataFrame:
        """A hora de agora de cada estação, com as entradas e as previsões ao lado."""
        t = montar_tabela(c, agora - timedelta(hours=1), agora, fontes_fora=(), ao_vivo=True)
        t = t.sort_values("ts").groupby("sensor_id").tail(1)
        return pd.concat([t, self.prever(t)], axis=1)

    def explicar(self, linha: pd.DataFrame, h: int = 3, q: float = 0.5, n: int = 3) -> list[str]:
        """Por que a previsão de +h horas subiu: o que mais empurrou para cima. A parte da fórmula (ritmo de agora e
        chuva prevista) entra como uma linha; o resto é a contribuição de cada variável na correção do modelo."""
        X = _matriz(linha.iloc[[0]], self.meta["categorias"])
        contrib = self.boosters[(h, q)].predict(X, pred_contrib=True)[0][:-1]  # a última coluna é o valor de base
        r = linha.iloc[0]
        partes = {nome: v for nome, v in zip(ENTRADAS, contrib) if not nome.startswith("formula_")}
        partes["formula"] = r[f"formula_{h}h_m"]
        top = sorted(((k, v) for k, v in partes.items() if v > 0.005), key=lambda kv: -kv[1])[:n]
        return [_texto(k, r, h) for k, _ in top]


TEXTOS = {  # para a explicação do alerta; {v} em m, {cm} em centímetros (sem sinal: o sinal vira o verbo)
    "nivel_entrada_m": "nível de entrada {v} m",
    "acima_normal_m": "nível {v} m acima do normal",
    "montante_acima_normal_m": "estação de cima {v} m acima do normal",
    "montante_subida_3h_m": "estação de cima {verbo} {cm} cm em 3 h",
    "montante_subida_6h_m": "estação de cima {verbo} {cm} cm em 6 h",
    "lagoa_nivel_m": "São Gonçalo em {v} m",
    "lagoa_subida_6h_m": "São Gonçalo {verbo} {cm} cm em 6 h",
}


def _texto(nome: str, r, h: int) -> str:
    fmt = lambda x, casas=2: f"{x:.{casas}f}".replace(".", ",")  # noqa: E731
    if nome == "formula":
        return f"ritmo de agora e chuva prevista: +{fmt(r[f'formula_{h}h_m'] * 100, 0)} cm em {h} h"
    v = r.get(nome)
    if v is None or pd.isna(v):
        return f"{nome} sem dado"
    verbo = "subiu" if v >= 0 else "desceu"
    if nome in TEXTOS:
        return TEXTOS[nome].format(v=fmt(v), cm=fmt(abs(v) * 100, 0), verbo=verbo)
    horas = next((p.removesuffix("h") for p in nome.split("_") if p.endswith("h") and p[:-1].isdigit()), "")
    if nome.startswith("subida_"):
        return f"{verbo} {fmt(abs(v) * 100, 0)} cm em {horas} h"
    if nome.startswith("chuva_prev_"):
        return f"{fmt(v, 0)} mm previstos nas próximas {horas} h"
    if nome.startswith("chuva_"):
        return f"{fmt(v, 0)} mm nas últimas {horas} h"
    if nome.startswith("vento_de_"):
        return f"vento de {nome.split('_')[2]} de {fmt(v, 0)} km/h na média de {horas} h"
    return f"{nome}: {v}"


def _eta(h0: float, dh: dict, cota: float, ate_h: float) -> float | None:
    """Primeiro instante, em passos de 15 min, em que h0 + subida passa da cota. Entre os horizontes, em linha reta."""
    if h0 >= cota:
        return 0.0
    xs, ys = [0, *dh.keys()], [0.0, *dh.values()]
    k = previsao.PASSO_H
    while k <= ate_h + 1e-9:
        if h0 + float(np.interp(k, xs, ys)) >= cota:
            return k
        k += previsao.PASSO_H
    return None


def decidir(h0: float | None, cota: float | None, linha, p: dict = previsao.PADRAO) -> dict:
    """PERIGO se a p50 passa da cota em até 3 h; ATENÇÃO se a p90 passa em até 12 h. h0 e cota na unidade da
    fórmula (acima do normal no canal, régua na lagoa), como em risco.classificar. `linha` vem de prever_agora."""
    if h0 is None or cota is None:
        return {"estado": "sem_dado" if h0 is None else "normal", "eta_h": None}
    hs = [h for h in HORIZONTES_H if f"dh_{h}h_p50" in linha]
    faixa = {h: {x: round(h0 + float(linha[f"dh_{h}h_p{x}"]), 3) for x in (10, 50, 90)} for h in hs}
    eta = _eta(h0, {h: float(linha[f"dh_{h}h_p50"]) for h in hs}, cota, p["horizonte_perigo_h"])
    if eta is not None:
        return {"estado": "perigo", "eta_h": eta, "faixa": faixa}
    eta = _eta(h0, {h: float(linha[f"dh_{h}h_p90"]) for h in hs}, cota, p["horizonte_atencao_h"])
    return {"estado": "atencao" if eta is not None else "normal", "eta_h": eta, "faixa": faixa}


def gravar(c, previsoes: pd.DataFrame, versao: str):
    """Guarda o que o modelo disse em previsoes_ia: vira o dado para reavaliar e retreinar."""
    linhas = [(r.sensor_id, analise.ts(r.ts), h, r[f"dh_{h}h_p10"], r[f"dh_{h}h_p50"], r[f"dh_{h}h_p90"],
               r[f"formula_{h}h_m"], versao) for _, r in previsoes.iterrows() for h in HORIZONTES_H]
    c.executemany("INSERT OR REPLACE INTO previsoes_ia VALUES (?,?,?,?,?,?,?,?)", linhas)


if __name__ == "__main__":
    import argparse

    from . import db

    ap = argparse.ArgumentParser(description="Treina o modelo de previsão por gradient boosting com o banco da plataforma.")
    ap.add_argument("--corte", required=True, help="daqui em diante é teste, ex. 2026-11-15")
    ap.add_argument("--de", help="início do histórico (padrão: a primeira leitura)")
    ap.add_argument("--excluir", action="append", default=[], metavar="INICIO,FIM",
                    help="período que fica fora do treino, ex. 2026-08-15,2026-08-18")
    a = ap.parse_args()
    with db.sessao() as c:
        de = a.de or c.execute("SELECT min(ts) FROM leituras").fetchone()[0]
        ate = c.execute("SELECT max(ts) FROM leituras").fetchone()[0]
        tabela = montar_tabela(c, datetime.fromisoformat(de), datetime.fromisoformat(ate))
    print(f"{len(tabela)} linhas, {tabela.sensor_id.nunique()} estações, de {tabela.ts.min()} a {tabela.ts.max()}")
    meta = treinar(tabela, a.corte, excluir=[tuple(x.split(",")) for x in a.excluir])
    print(json.dumps({"usar": meta["usar"], "validacao": meta["validacao"]}, ensure_ascii=False, indent=1))
