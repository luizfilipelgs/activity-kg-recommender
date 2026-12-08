"""Carga do seed (JSON gerado por scripts/gerar_seed.py) para o grafo.

O seed traz apenas fatos declarados. A taxonomia (seed/taxonomia.json) é filtrada pelo
perfil: cada classe, hierarquia, definição e conhecimento de classe diz em que perfis vale.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

from . import db

SEED_DIR = Path(os.getenv("SEED_DIR", Path(__file__).resolve().parents[2] / "seed"))
PERFIS = {"q5": "q5_base.json", "completo": "completo.json"}

ROTULOS = ["Usuario", "Atividade", "Classe", "Objetivo", "NivelCondicionamento", "NivelImpacto",
           "Local", "Equipamento", "Restricao"]
PREFIXOS = {
    "usr_": "Usuario", "atv_": "Atividade", "cls_": "Classe", "obj_": "Objetivo",
    "niv_": "NivelCondicionamento", "imp_": "NivelImpacto", "loc_": "Local",
    "eqp_": "Equipamento", "res_": "Restricao",
}
TIPOS_ARESTA = {
    "TEM_OBJETIVO", "TEM_NIVEL", "TEM_RESTRICAO", "PREFERE_LOCAL", "POSSUI_EQUIPAMENTO", "PRATICA",
    "INSTANCIA_DE", "TEM_IMPACTO", "NIVEL_MINIMO", "REALIZADA_EM", "EXIGE_EQUIPAMENTO",
    "ATENDE_OBJETIVO", "COMBINA_COM", "SUBCLASSE_DE", "CONTRAINDICADA_PARA", "DISJUNTA_DE",
}


def rotulo_de(id_: str) -> str:
    for p, r in PREFIXOS.items():
        if id_.startswith(p):
            return r
    raise ValueError(f"id sem prefixo conhecido: {id_}")


def ler_json(nome: str) -> dict:
    return json.loads((SEED_DIR / nome).read_text(encoding="utf-8"))


def taxonomia(perfil: str) -> tuple[list[dict], list[dict]]:
    """Classes e arestas de classe válidas no perfil."""
    t = ler_json("taxonomia.json")
    classes = [{k: v for k, v in c.items() if k != "perfis"} for c in t["classes"] if perfil in c["perfis"]]
    arestas = []
    for s in t["subclasses"]:
        if perfil in s["perfis"]:
            arestas.append({"tipo": "SUBCLASSE_DE", "de": s["de"], "para": s["para"]})
    for d in t["disjuncoes"]:
        if perfil in d["perfis"]:
            arestas.append({"tipo": "DISJUNTA_DE", "de": d["de"], "para": d["para"], "props": {"fonte": d["fonte"]}})
    for k in t["conhecimento"]:
        if perfil in k["perfis"]:
            arestas.append({"tipo": k["tipo"], "de": k["classe"], "para": k["para"],
                            "props": {"fonte": k["fonte"], "conhecimentoDeClasse": True}})
    return classes, arestas


def criar_constraints() -> None:
    for r in ROTULOS:
        db.consulta(f"CREATE CONSTRAINT {r.lower()}_id IF NOT EXISTS FOR (n:{r}) REQUIRE n.id IS UNIQUE",
                    nome="constraint", registrar=False)
    db.consulta("CREATE INDEX meta_chave IF NOT EXISTS FOR (m:Meta) ON (m.chave)", nome="indice", registrar=False)


def limpar() -> None:
    # Arestas primeiro e em lotes: um nó pode ter milhares de SIMILAR_A/CANDIDATA, e DETACH DELETE
    # de milhares de nós por transação estoura a memória de transação.
    # Confere que esvaziou e repete se sobrou algo (visto uma vez com uma base grande, logo após reiniciar o Neo4j).
    for _ in range(3):
        db.consulta("MATCH ()-[r]->() CALL (r) { DELETE r } IN TRANSACTIONS OF 20000 ROWS", nome="limpar arestas")
        db.consulta("MATCH (n) CALL (n) { DETACH DELETE n } IN TRANSACTIONS OF 10000 ROWS", nome="limpar nós")
        if base_vazia():
            return
    raise RuntimeError("limpar: a base não ficou vazia após 3 tentativas")


def carregar_nos(nos: dict[str, list[dict]]) -> None:
    for rotulo, lista in nos.items():
        if rotulo not in ROTULOS:
            raise ValueError(f"rótulo inválido: {rotulo}")
        for i in range(0, len(lista), 2000):
            db.consulta(f"UNWIND $linhas AS l CREATE (n:{rotulo}) SET n = l",
                        {"linhas": lista[i:i + 2000]}, nome=f"carga {rotulo}")


def carregar_arestas(arestas: list[dict]) -> None:
    grupos: dict[tuple, list] = defaultdict(list)
    for a in arestas:
        if a["tipo"] not in TIPOS_ARESTA:
            raise ValueError(f"tipo de aresta inválido: {a['tipo']}")
        grupos[(a["tipo"], rotulo_de(a["de"]), rotulo_de(a["para"]))].append(
            {"de": a["de"], "para": a["para"], "props": a.get("props", {})})
    for (tipo, rd, rp), linhas in grupos.items():
        for i in range(0, len(linhas), 5000):
            db.consulta(
                f"UNWIND $linhas AS l MATCH (a:{rd} {{id:l.de}}) MATCH (b:{rp} {{id:l.para}}) "
                f"CREATE (a)-[r:{tipo}]->(b) SET r += l.props",
                {"linhas": linhas[i:i + 5000]}, nome=f"carga {tipo}")


def perfil_atual() -> str | None:
    r = db.consulta("MATCH (m:Meta {chave:'seed'}) RETURN m.perfil AS p", nome="perfil", registrar=False)
    return r[0]["p"] if r else None


def base_vazia() -> bool:
    return db.consulta("MATCH (n) RETURN count(n) AS n", nome="contagem", registrar=False)[0]["n"] == 0


def carregar_dados(perfil: str, dados: dict) -> dict:
    """Carrega um perfil (nós + arestas declaradas) e a taxonomia do perfil numa base vazia."""
    classes, arestas_tax = taxonomia(perfil)
    criar_constraints()
    carregar_nos({"Classe": classes})
    carregar_nos(dados["nos"])
    carregar_arestas(dados["arestas"])
    carregar_arestas(arestas_tax)
    db.consulta("MERGE (m:Meta {chave:'seed'}) SET m.perfil = $p", {"p": perfil}, nome="meta")
    return {
        "perfil": perfil,
        "nos": {r: len(v) for r, v in dados["nos"].items()} | {"Classe": len(classes)},
        "arestas": len(dados["arestas"]) + len(arestas_tax),
    }


def reset(perfil: str) -> dict:
    """Apaga o grafo e recarrega o perfil do zero (POST /seed/reset)."""
    if perfil not in PERFIS:
        raise ValueError(f"perfil desconhecido: {perfil} (use q5 ou completo)")
    limpar()
    return carregar_dados(perfil, ler_json(PERFIS[perfil]))
