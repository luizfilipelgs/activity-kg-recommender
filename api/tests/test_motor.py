"""Critérios de aceitação do motor de inferência (etapa 4)."""
from pathlib import Path

import pytest

from app import db, motor, seed
from tests.conftest import contar, ids

OWL_INFERIDO = Path(__file__).resolve().parents[2] / "q5" / "atividades.owl"
if not OWL_INFERIDO.exists():
    OWL_INFERIDO = Path("/q5/atividades.owl")


class TestPerfilQ5:
    def test_25_candidatas(self, base_q5):
        assert contar("MATCH (:Usuario)-[r:CANDIDATA]->(:Atividade) RETURN count(r) AS n") == 25

    def test_impacto(self, base_q5):
        baixo = ids("MATCH (a)-[:INSTANCIA_DE]->(:Classe {id:'cls_baixo_impacto'}) RETURN a.id AS id")
        alto = ids("MATCH (a)-[:INSTANCIA_DE]->(:Classe {id:'cls_alto_impacto'}) RETURN a.id AS id")
        assert len(baixo) == 8
        assert alto == {"atv_q5_corrida", "atv_q5_crossfit"}

    def test_aquaticas(self, base_q5):
        assert ids("MATCH (a)-[:INSTANCIA_DE]->(:Classe {id:'cls_aquatica'}) RETURN a.id AS id") == {
            "atv_q5_natacao", "atv_q5_hidroginastica"}

    def test_ana_classes(self, base_q5):
        cls = ids("MATCH (:Usuario {id:'usr_ana'})-[:INSTANCIA_DE]->(c:Classe) RETURN c.id AS id")
        assert {"cls_usuario_iniciante", "cls_usuario_com_restricao_articular"} <= cls

    def test_contraindicacoes(self, base_q5):
        assert ids("MATCH (a:Atividade)-[:CONTRAINDICADA_PARA]->(:Restricao {id:'res_lesao_joelho'}) RETURN a.id AS id") == {
            "atv_q5_corrida", "atv_q5_crossfit"}

    def test_alongamento_flexibilidade(self, base_q5):
        r = db.consulta("MATCH (:Atividade {id:'atv_q5_alongamento'})-[r:ATENDE_OBJETIVO]->"
                        "(:Objetivo {id:'obj_melhorar_flexibilidade'}) RETURN r", nome="teste")
        assert r and r[0]["r"]["regra"] == "R3" and r[0]["r"]["inferido"] is True

    def test_ponto_fixo(self, base_q5):
        assert base_q5["ponto_fixo"] is True
        ultima = base_q5["iteracoes"]
        assert sum(p["criados"] for p in base_q5["passos"] if p["iteracao"] == ultima) == 0

    def test_todas_inferidas_tem_regra(self, base_q5):
        assert contar("MATCH ()-[r {inferido:true}]->() WHERE r.regra IS NULL OR r.iteracao IS NULL "
                      "RETURN count(r) AS n") == 0

    def test_baixo_impacto_reduz_estresse(self, base_q5):
        nomes = {r["nome"] for r in db.consulta(
            "MATCH (a:Atividade)-[:INSTANCIA_DE]->(:Classe {id:'cls_baixo_impacto'}), "
            "(a)-[:ATENDE_OBJETIVO]->(:Objetivo {id:'obj_reduzir_estresse'}) RETURN a.nome AS nome", nome="teste")}
        assert nomes == {"Caminhada", "Hidroginástica", "Natação", "Yoga"}

    def test_equivale_ao_hermit(self, base_q5):
        """E2: o que o HermiT deduziu (atividades.owl − atividades_declarado.owl) = o que o motor deduziu."""
        from app.comparacao import comparar_com_hermit
        r = comparar_com_hermit(str(OWL_INFERIDO))
        assert r["so_hermit"] == [], r["so_hermit"]
        assert r["so_kg"] == [], r["so_kg"]
        assert r["iguais"] > 0


class TestPerfilCompleto:
    def test_uma_faixa_de_intensidade(self, base_completo):
        q = ("MATCH (a:Atividade)-[:INSTANCIA_DE]->(c:Classe) WHERE c.id IN ['cls_leve','cls_moderada','cls_vigorosa'] "
             "WITH a, collect(c.id) AS cs RETURN size(cs) AS k, cs[0] AS c")
        linhas = db.consulta(q, nome="teste")
        assert len(linhas) == 612
        assert all(r["k"] == 1 for r in linhas)
        cont = {}
        for r in linhas:
            cont[r["c"]] = cont.get(r["c"], 0) + 1
        assert cont == {"cls_leve": 48, "cls_moderada": 198, "cls_vigorosa": 366}

    def test_muito_vigorosas(self, base_completo):
        assert contar("MATCH (a:Atividade)-[:INSTANCIA_DE]->(:Classe {id:'cls_muito_vigorosa'}) RETURN count(a) AS n") == 181

    def test_jogging_12020(self, base_completo):
        cls = ids("MATCH (:Atividade {id:'atv_12020'})-[:INSTANCIA_DE]->(c) RETURN c.id AS id")
        assert {"cls_vigorosa", "cls_cardio", "cls_alto_impacto"} <= cls
        assert ids("MATCH (:Atividade {id:'atv_12020'})-[:CONTRAINDICADA_PARA]->(r) RETURN r.id AS id") == {"res_lesao_joelho"}
        assert ids("MATCH (:Atividade {id:'atv_12020'})-[:NIVEL_MINIMO]->(n) RETURN n.id AS id") == {"niv_intermediario"}

    def test_nivel_minimo_funcional(self, base_completo):
        assert contar("MATCH (a:Atividade) WHERE COUNT { (a)-[:NIVEL_MINIMO]->() } <> 1 RETURN count(a) AS n") == 0
        # MET ≥ 9 → Avançado (maior ordem entre Intermediário e Avançado herdados)
        assert contar("MATCH (a:Atividade)-[:NIVEL_MINIMO]->(n {id:'niv_avancado'}) RETURN count(a) AS n") == 181

    def test_ponto_fixo_precisa_de_mais_de_uma_iteracao(self, base_completo):
        # R3 dá NIVEL_MINIMO na iteração 1; R1 só classifica AtividadeParaIniciante na iteração 2
        r = db.consulta("MATCH (:Atividade)-[r:INSTANCIA_DE]->(:Classe {id:'cls_para_iniciante'}) "
                        "RETURN min(r.iteracao) AS i", nome="teste")
        assert r[0]["i"] >= 2
        assert base_completo["ponto_fixo"] is True

    def test_simetria_combina(self, base_completo):
        assert contar("MATCH (:Atividade {id:'atv_02101'})-[r:COMBINA_COM {regra:'R4'}]->(:Atividade {id:'atv_12020'}) "
                      "RETURN count(r) AS n") == 1

    def test_similaridade(self, base_completo):
        linhas = db.consulta("MATCH (:Usuario)-[s:SIMILAR_A]->(:Usuario) RETURN s.jaccard AS j", nome="teste")
        assert linhas, "nenhum SIMILAR_A criado"
        assert all(0.2 <= r["j"] <= 1 for r in linhas)

    def test_idempotente(self, base_completo):
        trace = motor.executar(limpar=False)
        assert sum(p["criados"] for p in trace["passos"]) == 0


def test_via_de_R5_lista_objetivos_em_ordem_alfabetica():
    seed.reset("q5")
    motor.executar()
    via = db.consulta("MATCH (:Usuario {id:'usr_bruno'})-[r:CANDIDATA]->(:Atividade {id:'atv_q5_crossfit'}) "
                      "RETURN r.via AS via", nome="t")[0]["via"]
    assert via == "TEM_OBJETIVO Ganhar força, Melhorar condicionamento ← ATENDE_OBJETIVO"
