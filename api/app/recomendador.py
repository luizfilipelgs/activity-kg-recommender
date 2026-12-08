"""Recomendador: consulta Cypher sobre o grafo já inferido + diversidade, plano semanal (OMS 2020)
e justificativa (caminhos e arestas usadas, cada uma marcada como declarada, marcada ou inferida).
"""
from __future__ import annotations

import uuid

from . import db, motor

PESOS_PADRAO = {"objetivo": 2.0, "local": 1.0, "equipamento": -0.5, "similares": 1.0, "combina": 0.5}
PESOS_NOVOS = ("similares", "combina")  # zerados no modo Q5

# Intensidade máxima escolhida na interface → limite superior de MET (exclusivo)
INTENSIDADE_MAX = {"leve": 3.0, "moderada": 6.0, "vigorosa": 9.0}

# Diretrizes OMS 2020 para adultos: 150–300 min/semana moderada ou 75–150 min/semana vigorosa
PLANO_OMS = {
    "Moderada": {"min_semana": [150, 300], "nota": "OMS 2020: 150–300 min/semana de atividade moderada"},
    "Vigorosa": {"min_semana": [75, 150], "nota": "OMS 2020: 75–150 min/semana de atividade vigorosa"},
    "Muito vigorosa": {"min_semana": [75, 150], "nota": "OMS 2020: 75–150 min/semana de atividade vigorosa"},
    "Leve": {"min_semana": None, "nota": "Leve: sem faixa na OMS 2020 — complementar"},
}
MAX_POR_CATEGORIA = 2
TOP_DIVERSIDADE = 10


# ---------------------------------------------------------------------------
# Usuário temporário (perfil montado na interface)
# ---------------------------------------------------------------------------
REL_PERFIL = [
    ("nivel", "TEM_NIVEL", "NivelCondicionamento"),
    ("objetivos", "TEM_OBJETIVO", "Objetivo"),
    ("restricoes", "TEM_RESTRICAO", "Restricao"),
    ("locais", "PREFERE_LOCAL", "Local"),
    ("equipamentos", "POSSUI_EQUIPAMENTO", "Equipamento"),
    ("praticas", "PRATICA", "Atividade"),
]


def remover_temporarios() -> int:
    r = db.consulta("MATCH (u:Usuario {temporario:true}) DETACH DELETE u RETURN count(*) AS n",
                    nome="remover perfis temporários")
    return r[0]["n"] if r else 0


def criar_temporario(perfil: dict) -> str:
    remover_temporarios()
    uid = "usr_tmp_" + uuid.uuid4().hex[:8]
    db.consulta("CREATE (u:Usuario {id:$id, nome:$nome, idade:$idade, temporario:true, fonte:'interface'})",
                {"id": uid, "nome": perfil.get("nome") or "Perfil de teste", "idade": perfil.get("idade")},
                nome="criar perfil temporário")
    for chave, tipo, rotulo in REL_PERFIL:
        valores = perfil.get(chave)
        if chave == "locais" and not valores and perfil.get("local"):
            valores = [perfil["local"]]
        if isinstance(valores, str):
            valores = [valores]
        if valores:
            db.consulta(f"MATCH (u:Usuario {{id:$id}}) UNWIND $ids AS x MATCH (n:{rotulo} {{id:x}}) "
                        f"CREATE (u)-[:{tipo}]->(n)", {"id": uid, "ids": list(valores)},
                        nome=f"perfil temporário {tipo}")
    return uid


# ---------------------------------------------------------------------------
# Justificativa
# ---------------------------------------------------------------------------
def origem(aresta: dict) -> str:
    if aresta.get("inferido"):
        return "inferida"
    if aresta.get("origem") == "marcacao":
        return "marcacao"
    return "declarada"


def _aresta_info(a: dict, nomes: dict) -> dict:
    out = {"tipo": a["_tipo"], "de": a["de"], "para": a["para"],
           "de_nome": nomes.get(a["de"]), "para_nome": nomes.get(a["para"]), "origem": origem(a)}
    for k in ("regra", "via", "fonte", "iteracao", "gatilho", "jaccard"):
        if a.get(k) is not None:
            out[k] = a[k]
    return out


def caminhos(usuario: str, atividades: list[str]) -> dict[str, dict]:
    if not atividades:
        return {}
    linhas = db.consulta(db.consulta_arquivo("caminho"), {"usuario": usuario, "atividades": atividades},
                         nome="caminho")
    out = {}
    for l in linhas:
        seqs, arestas, nos = [], {}, {}
        for p in l["caminhos"]:
            for n in p["nos"]:
                nos[n["id"]] = {"id": n["id"], "nome": n.get("nome"), "rotulo": n["labels"][0] if n["labels"] else None}
            nomes = {k: v["nome"] for k, v in nos.items()}
            seq = [p["nos"][0]["id"]]
            for r, n in zip(p["arestas"], p["nos"][1:]):
                seq += [r["_tipo"], n["id"]]
                chave = (r["de"], r["_tipo"], r["para"])
                arestas[chave] = _aresta_info(r, nomes)
            seqs.append(seq)
        # caminhos "de decisão" primeiro (os que começam no usuário)
        seqs.sort(key=lambda s: (not s[0].startswith("usr_"), len(s)))
        uniq = []
        for s in seqs:
            if s not in uniq:
                uniq.append(s)
        out[l["atividade"]] = {"caminhos": uniq, "arestas": list(arestas.values()), "nos": list(nos.values())}
    return out


# ---------------------------------------------------------------------------
# Recomendação
# ---------------------------------------------------------------------------
def intensidade(faixas: list[str]) -> str | None:
    if "AtividadeMuitoVigorosa" in faixas:
        return "Muito vigorosa"
    for c, nome in (("AtividadeVigorosa", "Vigorosa"), ("AtividadeModerada", "Moderada"), ("AtividadeLeve", "Leve")):
        if c in faixas:
            return nome
    return None


def aplicar_diversidade(linhas: list[dict], limite: int) -> tuple[list[dict], list[dict]]:
    """No máximo uma atividade por grupo e no máximo duas por categoria no top 10."""
    escolhidas, omitidas = [], []
    grupos, por_cat = set(), {}
    for l in linhas:
        if len(escolhidas) >= limite:
            break
        g, cat = l.get("grupo"), l.get("categoria")
        if g and g in grupos:
            omitidas.append({"atividade": l["atividade"], "nome": l["nome"], "score": l["score"],
                             "motivo": f"diversidade: grupo '{l.get('grupoNome') or g}' já representado"})
            continue
        if cat and len(escolhidas) < TOP_DIVERSIDADE and por_cat.get(cat, 0) >= MAX_POR_CATEGORIA:
            omitidas.append({"atividade": l["atividade"], "nome": l["nome"], "score": l["score"],
                             "motivo": f"diversidade: já há {MAX_POR_CATEGORIA} de '{cat}' no top {TOP_DIVERSIDADE}"})
            continue
        escolhidas.append(l)
        if g:
            grupos.add(g)
        if cat:
            por_cat[cat] = por_cat.get(cat, 0) + 1
    return escolhidas, omitidas


def _num(x: float) -> float | int:
    x = round(float(x), 3)
    return int(x) if x == int(x) else x


def montar_subgrafo(usuario: str, just: dict, papeis: dict[str, str]) -> dict:
    nos, arestas = {}, {}
    for aid, j in just.items():
        for n in j["nos"]:
            d = nos.setdefault(n["id"], {"id": n["id"], "label": n["nome"] or n["id"], "rotulo": n["rotulo"]})
            if n["id"] in papeis:
                d["papel"] = papeis[n["id"]]
        for a in j["arestas"]:
            eid = f"{a['de']}|{a['tipo']}|{a['para']}"
            arestas[eid] = {"id": eid, "source": a["de"], "target": a["para"], **{k: v for k, v in a.items()
                                                                                    if k not in ("de", "para")}}
    if usuario in nos:
        nos[usuario]["papel"] = "usuario"
    return {"nodes": [{"data": d} for d in nos.values()], "edges": [{"data": d} for d in arestas.values()]}


def info_usuario(usuario: str) -> dict | None:
    q = """
    MATCH (u:Usuario {id:$id})
    RETURN u.id AS id, u.nome AS nome, u.idade AS idade, u.fonte AS fonte, coalesce(u.temporario,false) AS temporario,
      COLLECT { MATCH (u)-[:TEM_NIVEL]->(n) RETURN n.id }[0] AS nivel,
      COLLECT { MATCH (u)-[:TEM_OBJETIVO]->(n) RETURN n.id } AS objetivos,
      COLLECT { MATCH (u)-[:TEM_RESTRICAO]->(n) RETURN n.id } AS restricoes,
      COLLECT { MATCH (u)-[:PREFERE_LOCAL]->(n) RETURN n.id } AS locais,
      COLLECT { MATCH (u)-[:POSSUI_EQUIPAMENTO]->(n) RETURN n.id } AS equipamentos,
      COLLECT { MATCH (u)-[:PRATICA]->(n) RETURN {id: n.id, nome: n.nome} } AS praticas,
      COLLECT { MATCH (u)-[r:INSTANCIA_DE]->(c) RETURN {classe: c.nome, regra: r.regra, via: r.via} } AS classes
    """
    r = db.consulta(q, {"id": usuario}, nome="usuário")
    return r[0] if r else None


def recomendar(usuario: str | None = None, perfil: dict | None = None, pesos: dict | None = None,
               modo_q5: bool = False, diversidade: bool | None = None, limite: int | None = None,
               filtros: dict | None = None, limiar: float = motor.LIMIAR_PADRAO,
               limite_descartadas_grafo: int = 8) -> dict:
    consultas = db.iniciar_registro()
    trace_usuario = None
    if perfil is not None:
        usuario = criar_temporario(perfil)
        trace_usuario = motor.executar(limpar=False, usuario=usuario, limiar=limiar, guardar=False)
    if not usuario or info_usuario(usuario) is None:
        raise LookupError(f"usuário não encontrado: {usuario}")

    p = dict(PESOS_PADRAO)
    p.update({k: float(v) for k, v in (pesos or {}).items() if k in PESOS_PADRAO and v is not None})
    if modo_q5:
        for k in PESOS_NOVOS:
            p[k] = 0.0
    if diversidade is None:
        diversidade = not modo_q5
    if limite is None:
        limite = 3 if modo_q5 else 10   # a Q5 recomenda as 3 primeiras
    filtros = filtros or {}
    params = {
        "usuario": usuario,
        "pesos": p,
        "orcamento": filtros.get("orcamento"),
        "metMax": INTENSIDADE_MAX.get((filtros.get("intensidade_max") or "").lower()),
        "categorias": filtros.get("categorias") or [],
    }
    linhas = db.consulta(db.consulta_arquivo("recomendar"), params, nome="recomendar")
    if diversidade:
        escolhidas, omitidas = aplicar_diversidade(linhas, limite)
    else:
        escolhidas, omitidas = linhas[:limite], []

    descartadas = db.consulta(db.consulta_arquivo("descartadas"), params, nome="descartadas")
    similares = db.consulta(db.consulta_arquivo("similares"), {"usuario": usuario, "limite": limite},
                            nome="similares")

    ids_just = [l["atividade"] for l in escolhidas] + [d["atividade"] for d in descartadas[:limite_descartadas_grafo]]
    ids_just += [s["atividade"] for s in similares if s["atividade"] not in ids_just]
    just = caminhos(usuario, ids_just)

    recomendadas = []
    for pos, l in enumerate(escolhidas, 1):
        intens = intensidade(l["faixas"])
        j = just.get(l["atividade"], {"caminhos": [], "arestas": []})
        recomendadas.append({
            "posicao": pos,
            "atividade": l["atividade"], "nome": l["nome"], "codigo": l["codigo"], "met": l["met"],
            "metEstimado": l["metEstimado"], "categoria": l["categoria"], "grupo": l.get("grupoNome") or l["grupo"],
            "custoMensal": l["custoMensal"], "jaPratica": l["jaPratica"],
            "intensidade": intens,
            "score": _num(l["score"]),
            "componentes": {k: _num(v) for k, v in l["componentes"].items()},
            "detalhes": {"objetivos": l["objetivos"], "locais": l["locais"], "equipamento_faltando": l["faltando"],
                         "similares": l["similares"], "combina_com": l["combina"]},
            "plano_semanal_min": PLANO_OMS[intens]["min_semana"] if intens else None,
            "plano_nota": PLANO_OMS[intens]["nota"] if intens else "sem MET: fora do plano OMS",
            "caminhos": j["caminhos"],
            "arestas": j["arestas"],
            "arestas_inferidas": [a for a in j["arestas"] if a["origem"] == "inferida"],
        })
    for d in descartadas:
        d["caminhos"] = just.get(d["atividade"], {}).get("caminhos", [])
    for s in similares:
        s["caminhos"] = just.get(s["atividade"], {}).get("caminhos", [])

    papeis = {r["atividade"]: "recomendada" for r in recomendadas}
    papeis.update({d["atividade"]: "descartada" for d in descartadas[:limite_descartadas_grafo]})
    for s in similares[:5]:
        papeis.setdefault(s["atividade"], "similar")
    return {
        "usuario": usuario,
        "usuario_info": info_usuario(usuario),
        "perfil_seed": _perfil_seed(),
        "modo_q5": modo_q5,
        "pesos": p,
        "diversidade": diversidade,
        "filtros": {k: params[k] for k in ("orcamento", "metMax", "categorias")},
        "total_candidatas": len(linhas) + len(descartadas),
        "recomendadas": recomendadas,
        "omitidas_por_diversidade": omitidas[:30],
        "descartadas": descartadas,
        "similares": similares,
        "subgrafo": montar_subgrafo(usuario, just, papeis),
        "motor_usuario": trace_usuario,
        "consultas": consultas,
    }


def _perfil_seed() -> str | None:
    r = db.consulta("MATCH (m:Meta {chave:'seed'}) RETURN m.perfil AS p", nome="perfil", registrar=False)
    return r[0]["p"] if r else None
