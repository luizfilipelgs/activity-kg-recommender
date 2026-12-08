"""Fixtures dos testes. Os testes rodam contra o Neo4j real (o mesmo do compose):
`docker compose exec api pytest` ou, fora do container, com NEO4J_URI=bolt://localhost:7687.
Ao final, a base volta ao perfil SEED_PERFIL."""
import os

import pytest

from app import db, motor, seed


@pytest.fixture(scope="session", autouse=True)
def _restaura_base():
    db.aguardar()
    yield
    seed.reset(os.getenv("SEED_PERFIL", "completo"))
    motor.executar()
    db.fechar()


@pytest.fixture(scope="module")
def base_q5():
    seed.reset("q5")
    trace = motor.executar()
    return trace


@pytest.fixture(scope="module")
def base_completo():
    seed.reset("completo")
    trace = motor.executar()
    return trace


def contar(cypher: str, **params) -> int:
    return db.consulta(cypher, params, nome="teste")[0]["n"]


def ids(cypher: str, **params) -> set:
    return {r["id"] for r in db.consulta(cypher, params, nome="teste")}
