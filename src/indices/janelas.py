"""Janelas de divulgação: em execuções automáticas, só consulta a fonte quando o próximo mês deve sair.

Regra (por índice): a competência seguinte à última coletada (M+1) é divulgada no mês M+1+defasagem,
entre os dias `janela_dias`. Dentro da janela, toda execução consulta a fonte. Fora dela (antes, ou depois
sem a competência ter aparecido — atraso), consulta no máximo uma vez por dia, o que preserva a coleta
caso a divulgação antecipe ou atrase. Execuções manuais ignoram esta regra.
"""
from __future__ import annotations

from datetime import datetime

from .config import TZ, IndiceCfg


def _mes_liberacao(ultima_competencia: str, defasagem: int) -> tuple[int, int]:
    a, m = (int(x) for x in ultima_competencia.split("-"))
    idx = a * 12 + (m - 1) + 1 + defasagem                      # competência seguinte + defasagem
    return idx // 12, idx % 12 + 1


def na_janela(cfg: IndiceCfg, ultima_competencia: str, agora: datetime) -> bool:
    ano, mes = _mes_liberacao(ultima_competencia, cfg.defasagem_meses)
    loc = agora.astimezone(TZ)
    return (loc.year, loc.month) == (ano, mes) and cfg.janela_dias[0] <= loc.day <= cfg.janela_dias[1]


def deve_consultar(cfg: IndiceCfg, ultima_competencia: str | None, ultima_tentativa: str | None,
                   agora: datetime) -> tuple[bool, str]:
    if not ultima_competencia:
        return True, "sem histórico"
    if na_janela(cfg, ultima_competencia, agora):
        return True, "dentro da janela de divulgação"
    if ultima_tentativa:
        ult = datetime.fromisoformat(ultima_tentativa).astimezone(TZ).date()
        if ult == agora.astimezone(TZ).date():
            ano, mes = _mes_liberacao(ultima_competencia, cfg.defasagem_meses)
            return False, (f"fora da janela (próxima divulgação esperada em {mes:02d}/{ano}, dias "
                           f"{cfg.janela_dias[0]}–{cfg.janela_dias[1]}); já consultado hoje")
    return True, "fora da janela, verificação diária"
