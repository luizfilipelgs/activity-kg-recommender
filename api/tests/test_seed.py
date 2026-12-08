"""Carga no Neo4j e constraints (etapa 3)."""
import pytest

from app import db, seed


@pytest.mark.parametrize("perfil", ["q5", "completo"])
def test_contagens_batem_com_o_json(perfil):
    seed.reset(perfil)
    dados = seed.ler_json(seed.PERFIS[perfil])
    classes, arestas_tax = seed.taxonomia(perfil)
    esperado = {r: len(v) for r, v in dados["nos"].items()} | {"Classe": len(classes)}
    obtido = {l["r"]: l["n"] for l in db.consulta(
        "MATCH (n) WHERE NOT n:Meta RETURN labels(n)[0] AS r, count(*) AS n", nome="t")}
    assert obtido == esperado
    n_arestas = db.consulta("MATCH ()-[r]->() RETURN count(r) AS n", nome="t")[0]["n"]
    assert n_arestas == len(dados["arestas"]) + len(arestas_tax)
    assert db.consulta("MATCH ()-[r {inferido:true}]->() RETURN count(r) AS n", nome="t")[0]["n"] == 0


def test_constraints_existem():
    nomes = {l["name"] for l in db.consulta("SHOW CONSTRAINTS YIELD name RETURN name", nome="t")}
    assert {f"{r.lower()}_id" for r in seed.ROTULOS} <= nomes


def test_reset_duas_vezes_seguidas_com_inferencias():
    """limpar() esvazia a base mesmo com inferências; recarregar não esbarra nas constraints."""
    from app import motor
    seed.reset("completo")
    motor.executar()
    seed.reset("completo")
    assert db.consulta("MATCH (c:Classe {id:'cls_aerobica'}) RETURN count(c) AS n", nome="t")[0]["n"] == 1
    seed.limpar()
    assert seed.base_vazia()
