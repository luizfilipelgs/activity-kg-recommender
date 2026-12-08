"""Conexão com o Neo4j e execução de Cypher com medição de tempo.

Toda consulta executada durante uma requisição fica registrada (nome, Cypher, parâmetros,
linhas devolvidas, tempo em ms) para a aba "Consultas" da interface.
"""
from __future__ import annotations

import contextvars
import os
import time
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase
from neo4j.graph import Node, Path as GPath, Relationship

URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
USUARIO = os.getenv("NEO4J_USER", "neo4j")
SENHA = os.getenv("NEO4J_PASSWORD", "senha-kg-2026")

API_DIR = Path(__file__).resolve().parent.parent
REGRAS_DIR = API_DIR / "regras"
CONSULTAS_DIR = API_DIR / "consultas"

_driver = None
_registro: contextvars.ContextVar[list | None] = contextvars.ContextVar("registro", default=None)


def driver():
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(URI, auth=(USUARIO, SENHA))
    return _driver


def fechar() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


def aguardar(tentativas: int = 60, espera: float = 2.0) -> None:
    ultimo = None
    for _ in range(tentativas):
        try:
            driver().verify_connectivity()
            return
        except Exception as e:  # noqa: BLE001
            ultimo = e
            time.sleep(espera)
    raise RuntimeError(f"Neo4j indisponível em {URI}: {ultimo}")


def iniciar_registro() -> list:
    lista: list = []
    _registro.set(lista)
    return lista


def registro() -> list:
    return _registro.get() or []


def _serializar(v: Any) -> Any:
    if isinstance(v, Node):
        return {"_id": v.element_id, "labels": sorted(v.labels), **dict(v)}
    if isinstance(v, Relationship):
        return {"_tipo": v.type, "de": v.start_node.get("id"), "para": v.end_node.get("id"), **dict(v)}
    if isinstance(v, GPath):
        return {"nos": [_serializar(n) for n in v.nodes], "arestas": [_serializar(r) for r in v.relationships]}
    if isinstance(v, list):
        return [_serializar(x) for x in v]
    if isinstance(v, dict):
        return {k: _serializar(x) for k, x in v.items()}
    if hasattr(v, "iso_format"):
        return v.iso_format()
    return v


def consulta(cypher: str, params: dict | None = None, nome: str = "consulta", registrar: bool = True) -> list[dict]:
    """Executa Cypher numa transação auto-commit e devolve as linhas como dicts serializáveis."""
    params = params or {}
    t0 = time.perf_counter()
    with driver().session() as s:
        res = s.run(cypher, params)
        linhas = [{k: _serializar(r[k]) for k in r.keys()} for r in res]
    ms = round((time.perf_counter() - t0) * 1000, 2)
    lista = _registro.get()
    if registrar and lista is not None:
        lista.append({"nome": nome, "cypher": cypher.strip(), "parametros": params, "linhas": len(linhas), "ms": ms})
    return linhas


def consulta_medida(cypher: str, params: dict | None = None, nome: str = "consulta") -> tuple[list[dict], float]:
    t0 = time.perf_counter()
    linhas = consulta(cypher, params, nome)
    return linhas, round((time.perf_counter() - t0) * 1000, 2)


def ler_cypher(caminho: Path) -> str:
    return caminho.read_text(encoding="utf-8")


def comandos(texto: str) -> list[str]:
    """Separa um arquivo .cypher em comandos (separados por ';' no fim da linha)."""
    partes, atual = [], []
    for linha in texto.splitlines():
        atual.append(linha)
        if linha.rstrip().endswith(";"):
            partes.append("\n".join(atual).rstrip().rstrip(";"))
            atual = []
    if "\n".join(atual).strip():
        partes.append("\n".join(atual))
    return [p for p in partes if any(l.strip() and not l.strip().startswith("//") for l in p.splitlines())]


def consulta_arquivo(nome: str) -> str:
    return ler_cypher(CONSULTAS_DIR / f"{nome}.cypher")
