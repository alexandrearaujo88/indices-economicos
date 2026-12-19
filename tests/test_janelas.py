"""Janelas de divulgação e persistência mínima de 12 h para alertar."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from indices import alertas as al, janelas
from indices.config import INDICES, TZ
from indices.orquestrador import executar

from conftest import FIX
from indices.migracao import coletores_legado


def legado():
    return coletores_legado(FIX)


def D(dia, h=9, mes=12, ano=2026):
    return datetime(ano, mes, dia, h, 0, tzinfo=TZ)


@pytest.mark.parametrize("cod,ultima,agora,esperado", [
    ("ipca", "2026-10", D(11), True),          # novembro sai em dezembro, dias 8–14
    ("ipca", "2026-10", D(20), False),         # depois da janela, sem a competência
    ("ipca", "2026-11", D(11), False),         # novembro já coletado: próxima janela é a de janeiro
    ("ipca", "2026-12", D(11, mes=1, ano=2027), False),   # já coletou dezembro: janela é a de fevereiro
    ("ipca", "2026-12", D(11, mes=2, ano=2027), True),
    ("icti", "2026-10", D(10), False),         # ICTI de novembro só em janeiro
    ("icti", "2026-10", D(10, mes=1, ano=2027), True),
    ("ist", "2026-10", D(19), True),           # IST de novembro, dias 15–25 de dezembro
    ("ist", "2026-10", D(26), False),
])
def test_na_janela(cod, ultima, agora, esperado):
    assert janelas.na_janela(INDICES[cod], ultima, agora) is esperado


def test_fora_da_janela_consulta_no_maximo_uma_vez_por_dia():
    cfg = INDICES["icti"]
    ok, _ = janelas.deve_consultar(cfg, "2026-10", None, D(19, 9))
    assert ok                                                    # nunca consultado
    ok, motivo = janelas.deve_consultar(cfg, "2026-10", D(19, 2).isoformat(), D(19, 15))
    assert not ok and "já consultado hoje" in motivo
    ok, _ = janelas.deve_consultar(cfg, "2026-10", D(19, 15).isoformat(), D(20, 5))
    assert ok                                                    # outro dia


def test_dentro_da_janela_toda_execucao_consulta():
    ok, _ = janelas.deve_consultar(INDICES["ipca"], "2026-10", D(11, 9).isoformat(), D(11, 10))
    assert ok


def test_sem_historico_sempre_consulta():
    assert janelas.deve_consultar(INDICES["ist"], None, D(1).isoformat(), D(1, 10))[0]


def test_execucao_agendada_so_consulta_indices_na_janela(docs_semeados, relogio):
    base = docs_semeados
    from indices import armazenamento as arm
    ult = {c: arm.carregar(c, base)["ultima_competencia"] for c in INDICES}
    relogio.estado["t"] = datetime(2026, 12, 1, 9, 0, tzinfo=TZ)
    # sem tentativa registrada: tudo é consultado na 1ª vez; depois, o mesmo dia fica dispensado
    executar(None, base=base, coletores=legado(), relogio=relogio, eco=None, gatilho="agendado")
    relogio.estado["t"] = datetime(2026, 12, 1, 15, 0, tzinfo=TZ)
    res = executar(None, base=base, coletores=legado(), relogio=relogio, eco=None, gatilho="agendado")
    assert res["pulada"] and res["entradas"] == []
    # manual ignora a regra
    res = executar(None, base=base, coletores=legado(), relogio=relogio, eco=None, gatilho="manual")
    assert len(res["entradas"]) == 3
    assert ult  # (sanidade: há histórico semeado)


def _info(desde_h_atras, seguidas=3):
    fim = datetime(2026, 12, 19, 12, 0, tzinfo=TZ)
    return {"resultado": "erro", "falhas_seguidas": seguidas, "ultima_tentativa": fim.isoformat(),
            "falha_desde": (fim - timedelta(hours=desde_h_atras)).isoformat()}


def test_alerta_so_apos_12h_de_falha():
    assert al.HORAS_PARA_ALERTAR == 12
    assert al.falha_persistente({"indices": {"ist": _info(6)}}) == []           # 2 falhas em 6 h: ainda não
    assert al.falha_persistente({"indices": {"ist": _info(12)}}) == ["ist"]
    assert al.falha_persistente({"indices": {"ist": _info(30, seguidas=1)}}) == []   # 1 falha isolada


def test_status_antigo_sem_falha_desde_mantem_regra_das_duas_falhas():
    i = _info(0, seguidas=2); i.pop("falha_desde")
    assert al.falha_persistente({"indices": {"ist": i}}) == ["ist"]
