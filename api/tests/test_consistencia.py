"""Verificações de consistência V1–V5 (etapa 5)."""
import pytest
from neo4j.exceptions import ConstraintError

from app import consistencia, db, motor, seed


@pytest.fixture()
def base_q5_limpa():
    seed.reset("q5")
    motor.executar()


def test_base_limpa_passa(base_q5_limpa):
    r = consistencia.verificar()
    assert all(v["ok"] for v in r["verificacoes"]), [v for v in r["verificacoes"] if not v["ok"]]


def test_completo_limpo_passa():
    seed.reset("completo")
    motor.executar()
    r = consistencia.verificar()
    assert all(v["ok"] for v in r["verificacoes"]), [(v["id"], v["violacoes"][:3]) for v in r["verificacoes"] if not v["ok"]]


def test_inconsistencia_dispara_v1_v3(base_q5_limpa):
    consistencia.injetar_inconsistencia()
    motor.executar(limpar=False)
    r = {v["id"]: v for v in consistencia.verificar()["verificacoes"]}
    assert not r["V1"]["ok"] and not r["V3"]["ok"]
    assert any(x["no"] == "atv_teste_inconsistente" for x in r["V1"]["violacoes"])
    assert any(x["no"] == "atv_teste_inconsistente" for x in r["V3"]["violacoes"])


def test_v2_bloqueia_id_duplicado(base_q5_limpa):
    with pytest.raises(ConstraintError):
        db.consulta("CREATE (:Atividade {id:'atv_q5_corrida', nome:'Duplicada'})", nome="teste")


def test_v4_dominio(base_q5_limpa):
    db.consulta("MATCH (u:Usuario {id:'usr_ana'}), (l:Local {id:'loc_parque'}) CREATE (u)-[:TEM_OBJETIVO]->(l)", nome="teste")
    r = {v["id"]: v for v in consistencia.verificar()["verificacoes"]}
    assert not r["V4"]["ok"]


def test_v5_completude(base_q5_limpa):
    db.consulta("CREATE (:Atividade {id:'atv_incompleta', nome:'Incompleta', fonte:'q5'})", nome="teste")
    r = {v["id"]: v for v in consistencia.verificar()["verificacoes"]}
    assert not r["V5"]["ok"]
    assert any(x["no"] == "atv_incompleta" for x in r["V5"]["violacoes"])
