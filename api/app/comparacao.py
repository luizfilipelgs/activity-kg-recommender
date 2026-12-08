"""Comparação com a Q5 (experimentos E1 e E2).

E2: o que o HermiT deduziu é a diferença entre q5/atividades.owl (salvo depois do
sync_reasoner) e q5/atividades_declarado.owl. Essa diferença é convertida para o
vocabulário do grafo e comparada às arestas inferido:true do perfil q5.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from rdflib import RDF, Graph, URIRef

from . import db

NS = "http://ppgi.ufal.br/ia/atividades.owl#"
Q5_DIR = Path(os.getenv("Q5_DIR", Path(__file__).resolve().parents[2] / "q5"))

PROPS = {
    "atendeObjetivo": "ATENDE_OBJETIVO",
    "contraindicadaPara": "CONTRAINDICADA_PARA",
    "atividadeCandidata": "CANDIDATA",
    "nivelMinimo": "NIVEL_MINIMO",
    "combinaCom": "COMBINA_COM",
    "temImpacto": "TEM_IMPACTO",
}
# objetivoAtendidoPor é a inversa de atendeObjetivo: no grafo a aresta é percorrida nos dois sentidos.
IGNORADAS = {"objetivoAtendidoPor": "propriedade inversa — dispensável no grafo (percorrido nos dois sentidos)"}
# Regras cujas conclusões o HermiT também tem, mas o Owlready2 não grava no .owl.
IMPLICITAS = {
    "R2": "tipo herdado pela hierarquia (o HermiT deduz, mas o Owlready2 só grava tipos diretos)",
    "R4": "simetria de combinaCom (o HermiT deduz, mas o Owlready2 não grava a aresta inversa)",
}


def _snake(nome: str) -> str:
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", nome)
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def _id_classe(nome: str) -> str:
    s = _snake(nome)
    return "cls_" + (s[len("atividade_"):] if s.startswith("atividade_") else s)


def _mapa_ids() -> dict[str, str]:
    mapa = {}
    for r in db.consulta("MATCH (n) WHERE n.id IS NOT NULL RETURN n.id AS id", nome="ids", registrar=False):
        i = r["id"]
        chave = re.sub(r"^(usr|atv_q5|atv|obj|niv|imp|loc|eqp|res)_", "", i)
        mapa.setdefault(chave, i)
    return mapa


def _local(u) -> str:
    return str(u).split("#")[-1]


def deducoes_hermit(inferido: str | None = None, declarado: str | None = None) -> tuple[set, list]:
    gi, gd = Graph(), Graph()
    gi.parse(inferido or Q5_DIR / "atividades.owl")
    gd.parse(declarado or Q5_DIR / "atividades_declarado.owl")
    mapa = _mapa_ids()
    fatos, ignorados = set(), []
    for s, p, o in set(gi) - set(gd):
        if not (isinstance(s, URIRef) and str(s).startswith(NS)):
            continue
        sid = mapa.get(_snake(_local(s)))
        if p == RDF.type:
            fatos.add((sid, "INSTANCIA_DE", _id_classe(_local(o))))
        elif _local(p) in PROPS:
            fatos.add((sid, PROPS[_local(p)], mapa.get(_snake(_local(o)))))
        elif _local(p) in IGNORADAS:
            ignorados.append({"de": _local(s), "propriedade": _local(p), "para": _local(o),
                              "motivo": IGNORADAS[_local(p)]})
    return fatos, ignorados


def deducoes_kg() -> dict[tuple, dict]:
    linhas = db.consulta(
        "MATCH (x)-[r {inferido:true}]->(y) WHERE type(r) <> 'SIMILAR_A' AND NOT coalesce(x.temporario, false) "
        "RETURN x.id AS de, type(r) AS tipo, y.id AS para, r.regra AS regra, r.via AS via, r.fonte AS fonte",
        nome="E2 inferências do KG")
    return {(l["de"], l["tipo"], l["para"]): l for l in linhas}


def comparar_com_hermit(inferido: str | None = None, declarado: str | None = None) -> dict:
    hermit, ignorados = deducoes_hermit(inferido, declarado)
    kg = deducoes_kg()
    iguais = sorted(hermit & set(kg))
    so_hermit = sorted(hermit - set(kg))
    extras = sorted(set(kg) - hermit)
    implicitas = [dict(kg[f], motivo=IMPLICITAS[kg[f]["regra"]]) for f in extras if kg[f]["regra"] in IMPLICITAS]
    so_kg = [kg[f] for f in extras if kg[f]["regra"] not in IMPLICITAS]
    return {
        "hermit_total": len(hermit),
        "kg_total": len(kg),
        "iguais": len(iguais),
        "fatos_iguais": [dict(kg[f]) for f in iguais],
        "so_hermit": [list(f) for f in so_hermit],
        "so_kg": so_kg,
        "implicitas_no_hermit": implicitas,
        "ignorados_owl": ignorados,
    }
