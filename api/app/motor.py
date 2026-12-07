"""Motor de inferência: regras Cypher (api/regras/*.cypher) executadas em ordem fixa até o
ponto fixo (uma iteração que não cria fato novo), com limite de 10 iterações.

Cada execução devolve (e guarda) um trace: iteração, regra, comando, fatos criados e tempo em ms.
Toda aresta inferida leva inferido:true, regra, iteracao, via e, quando houver, fonte.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from . import db

MAX_ITERACOES = 10
LIMIAR_PADRAO = 0.2

REGRAS = [
    ("R1", "Classes definidas", "R1_classes_definidas.cypher"),
    ("R2", "Herança", "R2_heranca.cypher"),
    ("R3", "Conhecimento de classe", "R3_conhecimento_de_classe.cypher"),
    ("R4", "Simetria", "R4_simetria.cypher"),
    ("R5", "Cadeia (CANDIDATA)", "R5_cadeia.cypher"),
    ("R6", "Similaridade (Jaccard)", "R6_similaridade.cypher"),
]

_ultimo_trace: dict | None = None


def regras() -> list[dict]:
    out = []
    for rid, nome, arq in REGRAS:
        texto = db.ler_cypher(db.REGRAS_DIR / arq)
        out.append({"id": rid, "nome": nome, "arquivo": f"regras/{arq}", "cypher": texto,
                    "comandos": db.comandos(texto)})
    return out


def limpar_inferencias(usuario: str | None = None) -> int:
    if usuario:
        q = "MATCH (u:Usuario {id:$u})-[r {inferido:true}]-() DELETE r RETURN count(r) AS n"
        return db.consulta(q, {"u": usuario}, nome="limpar inferências do usuário")[0]["n"]
    q = ("MATCH ()-[r {inferido:true}]->() CALL (r) { DELETE r } IN TRANSACTIONS OF 10000 ROWS "
         "RETURN count(r) AS n")
    return db.consulta(q, nome="limpar inferências")[0]["n"]


def executar(limpar: bool = True, usuario: str | None = None, limiar: float = LIMIAR_PADRAO,
             guardar: bool = True) -> dict:
    """Roda R1..R6 até o ponto fixo. Com `usuario`, R5 e R6 ficam restritas a ele."""
    global _ultimo_trace
    t0 = time.perf_counter()
    removidas = limpar_inferencias(usuario) if limpar else 0
    lista = regras()
    passos = []
    ponto_fixo = False
    it = 0
    for it in range(1, MAX_ITERACOES + 1):
        total_iter = 0
        for r in lista:
            for i, cmd in enumerate(r["comandos"]):
                params = {"iteracao": it, "usuario": usuario, "limiar": limiar}
                linhas, ms = db.consulta_medida(cmd, params, nome=f"{r['id']} it{it}")
                criados = sum(l.get("criados", 0) for l in linhas)
                total_iter += criados
                sufixo = "abcdefgh"[i] if len(r["comandos"]) > 1 else ""
                passos.append({"iteracao": it, "regra": r["id"], "comando": r["id"] + sufixo,
                               "nome": r["nome"], "criados": criados, "ms": ms})
        if total_iter == 0:
            ponto_fixo = True
            break
    trace = {
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "usuario": usuario,
        "limiar": limiar,
        "removidas_antes": removidas,
        "iteracoes": it,
        "ponto_fixo": ponto_fixo,
        "total_criados": sum(p["criados"] for p in passos),
        "ms_total": round((time.perf_counter() - t0) * 1000, 2),
        "por_regra": _resumo(passos),
        "passos": passos,
    }
    if guardar:
        _ultimo_trace = trace
    return trace


def _resumo(passos: list[dict]) -> dict:
    out: dict[str, dict] = {}
    for p in passos:
        d = out.setdefault(p["regra"], {"criados": 0, "ms": 0.0})
        d["criados"] += p["criados"]
        d["ms"] = round(d["ms"] + p["ms"], 2)
    return out


def ultimo_trace() -> dict | None:
    return _ultimo_trace


def fatos_inferidos(regra: str | None = None, usuario: str | None = None, limite: int = 200) -> list[dict]:
    q = """
    MATCH (x)-[r {inferido:true}]->(y)
    WHERE ($regra IS NULL OR r.regra = $regra)
      AND ($usuario IS NULL OR x.id = $usuario OR y.id = $usuario)
    RETURN x.id AS de, x.nome AS de_nome, type(r) AS tipo, y.id AS para, y.nome AS para_nome,
           r.regra AS regra, r.iteracao AS iteracao, r.via AS via, r.fonte AS fonte, r.jaccard AS jaccard
    ORDER BY r.iteracao, r.regra, de, para
    LIMIT $limite
    """
    return db.consulta(q, {"regra": regra, "usuario": usuario, "limite": limite}, nome="fatos inferidos")
