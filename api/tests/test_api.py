"""Todas as rotas da API respondem (etapa 8)."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as cliente:
        assert cliente.post("/seed/reset", params={"perfil": "q5"}).status_code == 200
        yield cliente


def test_saude(c):
    r = c.get("/saude").json()
    assert r["api"] == "ok" and r["neo4j"] == "ok" and r["perfil_seed"] == "q5"


@pytest.mark.parametrize("rota", ["/catalogo", "/usuarios", "/motor/trace", "/motor/regras", "/motor/fatos",
                                  "/consistencia", "/estatisticas", "/cobertura", "/subgrafo?usuario=usr_ana",
                                  "/atividades?busca=a", "/openapi.json"])
def test_get(c, rota):
    assert c.get(rota).status_code == 200, rota


def test_recomendar_por_id_e_perfil(c):
    r = c.post("/recomendar", json={"usuario": "usr_ana", "modo_q5": True, "limite": 3}).json()
    assert [x["nome"] for x in r["recomendadas"]] == ["Caminhada", "Natação", "Yoga"]
    p = {"perfil": {"nivel": "niv_avancado", "objetivos": ["obj_ganhar_forca"], "locais": ["loc_academia"]},
         "modo_q5": True, "limite": 3}
    r = c.post("/recomendar", json=p).json()
    assert r["usuario"].startswith("usr_tmp_") and r["recomendadas"]
    assert c.post("/recomendar", json={"usuario": "usr_nao_existe"}).status_code == 404
    assert c.post("/recomendar", json={}).status_code == 422


def test_comparar_q5(c):
    r = c.get("/comparar/q5").json()
    assert r["todos_iguais"] and r["e2"]["so_hermit"] == [] and r["e2"]["so_kg"] == []


def test_motor_e_inconsistencia(c):
    t = c.post("/motor/executar").json()
    assert t["ponto_fixo"] and t["total_criados"] > 0
    r = c.post("/teste/inconsistencia").json()
    ids = {v["id"] for v in r["consistencia"]["verificacoes"] if not v["ok"]}
    assert {"V1", "V3"} <= ids
    assert c.delete("/teste/inconsistencia").json()["n"] == 1
    assert c.post("/teste/limpar-temporarios").status_code == 200


def test_modo_q5_sem_limite_devolve_top3_como_a_q5(c):
    r = c.post("/recomendar", json={"usuario": "usr_ana", "modo_q5": True}).json()
    assert [(x["nome"], x["score"]) for x in r["recomendadas"]] == [("Caminhada", 5), ("Natação", 4), ("Yoga", 3)]
    r = c.post("/recomendar", json={"usuario": "usr_ana", "modo_q5": True, "limite": 5}).json()
    assert len(r["recomendadas"]) == 5
