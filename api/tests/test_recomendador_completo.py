"""Recomendador no perfil completo e similaridade (etapa 7)."""
from app import db, recomendador


def _imp(atividade_id):
    from app import db
    return db.consulta("MATCH (:Atividade {id:$a})-[:TEM_IMPACTO]->(i) RETURN i.id AS id", {"a": atividade_id},
                       nome="teste")[0]["id"]


def test_ana_sem_alto_impacto(base_completo):
    r = recomendador.recomendar(usuario="usr_ana")
    assert r["recomendadas"]
    assert all(_imp(x["atividade"]) != "imp_alto" for x in r["recomendadas"])
    assert any(d["atividade"] == "atv_12020" and "Lesão no joelho" in d["motivos"][0]["motivo"]
               for d in r["descartadas"])


def test_diversidade(base_completo):
    r = recomendador.recomendar(usuario="usr_bruno", limite=10)
    grupos = [x["grupo"].lower() for x in r["recomendadas"]]
    assert len(grupos) == len(set(grupos))
    cats = {}
    for x in r["recomendadas"]:
        cats[x["categoria"]] = cats.get(x["categoria"], 0) + 1
    assert max(cats.values()) <= 2
    assert r["omitidas_por_diversidade"]


def test_plano_semanal_oms(base_completo):
    r = recomendador.recomendar(usuario="usr_carla", limite=10)
    for x in r["recomendadas"]:
        esperado = {"Moderada": [150, 300], "Vigorosa": [75, 150], "Muito vigorosa": [75, 150], "Leve": None}
        assert x["plano_semanal_min"] == esperado[x["intensidade"]]


def test_filtros_opcionais(base_completo):
    r = recomendador.recomendar(usuario="usr_bruno", filtros={"intensidade_max": "moderada",
                                                             "categorias": ["Conditioning Exercise", "Sports"]})
    assert r["recomendadas"]
    assert all(x["met"] < 6 for x in r["recomendadas"])
    assert all(x["categoria"] in ("Conditioning Exercise", "Sports") for x in r["recomendadas"])
    assert any(m["filtro"] == "opcional" for d in r["descartadas"] for m in d["motivos"])


def test_lista_de_similares(base_completo):
    algum = False
    for u in ("usr_ana", "usr_bruno", "usr_carla"):
        r = recomendador.recomendar(usuario=u)
        for s in r["similares"]:
            algum = True
            assert s["via"] and all(0.2 <= v["jaccard"] <= 1 for v in s["via"])
            assert any(c[1] == "SIMILAR_A" for c in s["caminhos"])
    assert algum


def test_perfil_temporario(base_completo):
    perfil = {"nome": "Teste", "nivel": "niv_avancado", "objetivos": ["obj_melhorar_condicionamento"],
              "restricoes": [], "locais": ["loc_parque"], "equipamentos": [], "praticas": ["atv_12020"]}
    r = recomendador.recomendar(perfil=perfil)
    assert r["usuario"].startswith("usr_tmp_")
    assert r["motor_usuario"]["ponto_fixo"]
    assert r["recomendadas"]
    # outro perfil apaga o anterior
    r2 = recomendador.recomendar(perfil=dict(perfil, restricoes=["res_lesao_joelho"]))
    from app import db
    assert db.consulta("MATCH (u:Usuario {temporario:true}) RETURN count(u) AS n", nome="t")[0]["n"] == 1
    assert all(_imp(x["atividade"]) != "imp_alto" for x in r2["recomendadas"])


def test_arestas_marcadas_por_origem(base_completo):
    r = recomendador.recomendar(usuario="usr_ana")
    origens = {a["origem"] for x in r["recomendadas"] for a in x["arestas"]}
    assert {"declarada", "marcacao", "inferida"} <= origens
    assert r["subgrafo"]["nodes"] and r["subgrafo"]["edges"]


def test_perfil_temporario_nao_entra_na_similaridade_de_outros(base_completo):
    """Um perfil montado na interface não pode mudar a recomendação de outro usuário."""
    antes = recomendador.recomendar(usuario="usr_ana")
    recomendador.recomendar(perfil={"nivel": "niv_iniciante", "objetivos": ["obj_perder_peso"],
                                    "praticas": ["atv_17160", "atv_02175"]})
    depois = recomendador.recomendar(usuario="usr_ana")
    assert [(r["atividade"], r["score"]) for r in depois["recomendadas"]] == \
           [(r["atividade"], r["score"]) for r in antes["recomendadas"]]
    assert db.consulta("MATCH (:Usuario {id:'usr_ana'})-[:SIMILAR_A]->(v:Usuario {temporario:true}) "
                       "RETURN count(v) AS n", nome="t")[0]["n"] == 0
