"""Banco SQLite: sensores, leituras, chuva de modelo e alertas."""
import sqlite3
from contextlib import contextmanager

from . import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS sensores (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    tipo TEXT NOT NULL DEFAULT 'canal',          -- canal | arroio | lagoa | casa_bombas
    curso_dagua TEXT,
    subbacia TEXT,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    origem TEXT NOT NULL DEFAULT 'proprio',      -- proprio | ana
    codigo_externo TEXT,                         -- código da estação na ANA, se houver
    referencia TEXT,                             -- o que o número significa (zero da régua etc.)
    nivel_atencao_m REAL,                        -- cotas absolutas, quando calibradas
    nivel_alerta_m REAL,
    subida_atencao_m_h REAL, subida_alerta_m_h REAL,
    acima_normal_atencao_m REAL, acima_normal_alerta_m REAL,
    max_sem_nivel_min REAL,
    provisorio INTEGER NOT NULL DEFAULT 1,       -- posição ainda não definida pelo time
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL DEFAULT (datetime('now', '-3 hours'))
);

CREATE TABLE IF NOT EXISTS leituras (
    sensor_id TEXT NOT NULL REFERENCES sensores(id) ON DELETE CASCADE,
    ts TEXT NOT NULL,                            -- hora local, 'AAAA-MM-DDTHH:MM:SS'
    nivel_m REAL,                                -- pode ser nulo (estação só mandou chuva)
    chuva_mm REAL,
    fonte TEXT NOT NULL DEFAULT 'sensor',        -- sensor | ia_camera | ana | simulado
    confianca REAL,                              -- 0 a 1, para leituras do modelo de IA
    sinal_dbm REAL,                              -- intensidade do sinal do rádio (NB-IoT), se o aparelho mandar
    bateria_pct REAL,
    PRIMARY KEY (sensor_id, ts, fonte)
);
CREATE INDEX IF NOT EXISTS ix_leituras_ts ON leituras(sensor_id, ts);

CREATE TABLE IF NOT EXISTS chuva_modelo (       -- Open-Meteo no ponto do sensor
    sensor_id TEXT NOT NULL REFERENCES sensores(id) ON DELETE CASCADE,
    ts TEXT NOT NULL,
    chuva_mm REAL,
    coletado_em TEXT NOT NULL,
    PRIMARY KEY (sensor_id, ts)
);

CREATE TABLE IF NOT EXISTS alertas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sensor_id TEXT NOT NULL REFERENCES sensores(id) ON DELETE CASCADE,
    regra TEXT NOT NULL,                         -- cota | subida | acima_normal | sem_nivel | previsao
    nivel TEXT NOT NULL,                         -- atencao | alerta
    mensagem TEXT NOT NULL,
    valor REAL,
    inicio TEXT NOT NULL,
    fim TEXT,                                    -- nulo = ativo
    atualizado_em TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_alertas_ativos ON alertas(fim, sensor_id);
"""


def conectar() -> sqlite3.Connection:
    config.DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(config.DB, timeout=30, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c


@contextmanager
def sessao():
    c = conectar()
    try:
        yield c
        c.commit()
    finally:
        c.close()


COLUNAS_NOVAS = {"leituras": {"sinal_dbm": "REAL", "bateria_pct": "REAL"}}


def criar():
    with sessao() as c:
        c.executescript(ESQUEMA)
        for tabela, cols in COLUNAS_NOVAS.items():  # banco criado antes dessas colunas existirem
            tem = {r["name"] for r in c.execute(f"PRAGMA table_info({tabela})")}
            for col, tipo in cols.items():
                if col not in tem:
                    c.execute(f"ALTER TABLE {tabela} ADD COLUMN {col} {tipo}")


def limiar(sensor, chave):
    """Limiar do sensor ou o padrão."""
    v = sensor[chave] if chave in sensor.keys() else None
    return config.PADRAO[chave] if v is None else v
