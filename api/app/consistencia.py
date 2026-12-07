"""Verificações de consistência V1–V5.

O HermiT recusa uma ontologia inconsistente; o Neo4j aceita o dado, e a inconsistência só
aparece porque estas verificações procuram por ela (exceto V2, que é constraint do banco).
"""
from __future__ import annotations

from . import db

# Domínio e imagem esperados de cada tipo de aresta (V4). Classe → Objetivo etc. é conhecimento de classe.
DOMINIO_IMAGEM = {
    "TEM_OBJETIVO": [("Usuario", "Objetivo")],
    "TEM_NIVEL": [("Usuario", "NivelCondicionamento")],
    "TEM_RESTRICAO": [("Usuario", "Restricao")],
    "PREFERE_LOCAL": [("Usuario", "Local")],
    "POSSUI_EQUIPAMENTO": [("Usuario", "Equipamento")],
    "PRATICA": [("Usuario", "Atividade")],
    "INSTANCIA_DE": [("Atividade", "Classe"), ("Usuario", "Classe"), ("Local", "Classe"), ("Restricao", "Classe")],
    "TEM_IMPACTO": [("Atividade", "NivelImpacto")],
    "NIVEL_MINIMO": [("Atividade", "NivelCondicionamento"), ("Classe", "NivelCondicionamento")],
    "REALIZADA_EM": [("Atividade", "Local")],
    "EXIGE_EQUIPAMENTO": [("Atividade", "Equipamento")],
    "ATENDE_OBJETIVO": [("Atividade", "Objetivo"), ("Classe", "Objetivo")],
    "CONTRAINDICADA_PARA": [("Atividade", "Restricao"), ("Classe", "Restricao")],
    "COMBINA_COM": [("Atividade", "Atividade")],
    "SUBCLASSE_DE": [("Classe", "Classe")],
    "DISJUNTA_DE": [("Classe", "Classe")],
    "CANDIDATA": [("Usuario", "Atividade")],
    "SIMILAR_A": [("Usuario", "Usuario")],
}

V1 = """
// V1 — propriedade funcional (FunctionalProperty na Q5)
CALL () {
  MATCH (a:Atividade) WITH a, COUNT { (a)-[:TEM_IMPACTO]->() } AS n WHERE n > 1
  RETURN a.id AS no, a.nome AS nome, 'TEM_IMPACTO' AS propriedade, n
  UNION ALL
  MATCH (a:Atividade) WITH a, COUNT { (a)-[:NIVEL_MINIMO]->() } AS n WHERE n > 1
  RETURN a.id AS no, a.nome AS nome, 'NIVEL_MINIMO' AS propriedade, n
  UNION ALL
  MATCH (u:Usuario) WITH u, COUNT { (u)-[:TEM_NIVEL]->() } AS n WHERE n > 1
  RETURN u.id AS no, u.nome AS nome, 'TEM_NIVEL' AS propriedade, n
}
RETURN no, nome, propriedade, n ORDER BY no
"""

V2_DUPLICADOS = """
// V2 — unicidade de id por rótulo (AllDifferent na Q5); a constraint bloqueia a escrita
MATCH (n) WHERE n.id IS NOT NULL
WITH labels(n)[0] AS rotulo, n.id AS id, count(*) AS c WHERE c > 1
RETURN rotulo, id AS no, c
"""

V3 = """
// V3 — disjunção (AllDisjoint na Q5): instância de duas classes disjuntas
MATCH (x)-[:INSTANCIA_DE]->(c1:Classe)-[:DISJUNTA_DE]-(c2:Classe)<-[:INSTANCIA_DE]-(x)
WHERE c1.id < c2.id
RETURN x.id AS no, x.nome AS nome, c1.nome AS classe1, c2.nome AS classe2
ORDER BY no
"""

V4 = """
// V4 — domínio e imagem: aresta ligando rótulos errados
UNWIND $regras AS regra
MATCH (x)-[r]->(y) WHERE type(r) = regra.tipo
  AND NOT any(p IN regra.pares WHERE p[0] IN labels(x) AND p[1] IN labels(y))
RETURN x.id AS no, type(r) AS tipo, labels(x)[0] AS de_rotulo, y.id AS para, labels(y)[0] AS para_rotulo
ORDER BY no LIMIT 200
"""

V5 = """
// V5 — completude (não existe na Q5, mundo aberto): atividade sem impacto, sem nível mínimo
// ou, se vier do Compendium, sem MET. A atividade sai da recomendação.
MATCH (a:Atividade)
WITH a,
     NOT EXISTS { (a)-[:TEM_IMPACTO]->() } AS semImpacto,
     NOT EXISTS { (a)-[:NIVEL_MINIMO]->() } AS semNivel,
     (a.fonte = 'compendium' AND a.met IS NULL) AS semMet
WHERE semImpacto OR semNivel OR semMet
RETURN a.id AS no, a.nome AS nome,
       [x IN [CASE WHEN semImpacto THEN 'sem impacto' END, CASE WHEN semNivel THEN 'sem nível mínimo' END,
              CASE WHEN semMet THEN 'sem MET' END] WHERE x IS NOT NULL] AS faltando
ORDER BY no
"""


def _constraints() -> list[str]:
    linhas = db.consulta("SHOW CONSTRAINTS YIELD name, labelsOrTypes, properties, type RETURN *",
                         nome="V2 constraints")
    return [f"{l['labelsOrTypes'][0]}.{l['properties'][0]} ({l['type']})" for l in linhas]


def verificar() -> dict:
    regras_v4 = [{"tipo": t, "pares": [list(p) for p in pares]} for t, pares in DOMINIO_IMAGEM.items()]
    v1 = db.consulta(V1, nome="V1 funcional")
    v2 = db.consulta(V2_DUPLICADOS, nome="V2 unicidade")
    cons = _constraints()
    v3 = db.consulta(V3, nome="V3 disjunção")
    v4 = db.consulta(V4, {"regras": regras_v4}, nome="V4 domínio e imagem")
    v5 = db.consulta(V5, nome="V5 completude")
    vs = [
        {"id": "V1", "nome": "Propriedade funcional", "q5": "FunctionalProperty", "efeito": "relatada",
         "cypher": V1.strip(), "violacoes": v1},
        {"id": "V2", "nome": "Unicidade de id por rótulo", "q5": "AllDifferent",
         "efeito": "bloqueia a escrita (constraint)", "cypher": V2_DUPLICADOS.strip(), "violacoes": v2,
         "constraints": cons},
        {"id": "V3", "nome": "Disjunção", "q5": "AllDisjoint", "efeito": "relatada", "cypher": V3.strip(),
         "violacoes": v3},
        {"id": "V4", "nome": "Domínio e imagem", "q5": "domain/range (Usuario >> Objetivo)", "efeito": "relatada",
         "cypher": V4.strip(), "violacoes": v4},
        {"id": "V5", "nome": "Completude", "q5": "não existe (mundo aberto)",
         "efeito": "relatada; a atividade sai da recomendação", "cypher": V5.strip(), "violacoes": v5},
    ]
    for v in vs:
        v["ok"] = not v["violacoes"]
    return {"ok": all(v["ok"] for v in vs), "verificacoes": vs}


INCONSISTENTE = "atv_teste_inconsistente"


def injetar_inconsistencia() -> dict:
    """Insere a atividade de teste da Q5 com impacto Baixo e Alto ao mesmo tempo."""
    db.consulta("""
    MERGE (a:Atividade {id: $id})
    SET a.nome = 'Atividade inconsistente (teste)', a.fonte = 'teste', a.met = 5.0,
        a.descricao = 'Atividade de teste com impacto Baixo e Alto ao mesmo tempo'
    WITH a
    MATCH (b:NivelImpacto {id:'imp_baixo'}), (c:NivelImpacto {id:'imp_alto'})
    MERGE (a)-[:TEM_IMPACTO]->(b)
    MERGE (a)-[:TEM_IMPACTO]->(c)
    """, {"id": INCONSISTENTE}, nome="injetar inconsistência")
    return {"inserida": INCONSISTENTE}


def remover_inconsistencia() -> dict:
    n = db.consulta("MATCH (a:Atividade {id:$id}) DETACH DELETE a RETURN count(*) AS n",
                    {"id": INCONSISTENTE}, nome="remover inconsistência")
    return {"removida": INCONSISTENTE, "n": n[0]["n"] if n else 0}
