"""Configuração da plataforma. Tudo pode ser trocado por variável de ambiente."""
import os
from pathlib import Path

RAIZ_REPO = Path(__file__).resolve().parents[2]
PASTA = Path(__file__).resolve().parents[1]

DB = Path(os.environ.get("PLATAFORMA_DB", PASTA / "dados" / "plataforma.db"))
SENSORES_INICIAIS = PASTA / "sensores_iniciais.json"
ARROIOS_GPKG = RAIZ_REPO / "dados_processados" / "arroios.gpkg"

# Se definida, POST /leituras e as rotas de escrita exigem o cabeçalho X-Chave com este valor.
CHAVE_INGESTAO = os.environ.get("CHAVE_INGESTAO")

# Coleta automática de dados públicos (ANA e Open-Meteo) a cada N minutos. 0 = desligada.
COLETA_MIN = int(os.environ.get("COLETA_MIN", "0"))

# Horário: tudo é guardado em hora local de Pelotas (UTC-3, sem horário de verão desde 2019).
FUSO = "America/Sao_Paulo"

# Limiares padrão das regras de alerta (cada sensor pode sobrescrever os seus).
PADRAO = {
    "subida_atencao_m_h": 0.3,   # nível subindo 30 cm em 1 h
    "subida_alerta_m_h": 0.6,
    "acima_normal_atencao_m": 0.5,  # nível acima da mediana dos últimos 7 dias
    "acima_normal_alerta_m": 1.0,
    "max_sem_nivel_min": 90,     # sem leitura de nível por mais que isso
    "chuva_prev_atencao_mm": 50,  # chuva prevista nas próximas 24 h no ponto
    "chuva_prev_alerta_mm": 100,
}
