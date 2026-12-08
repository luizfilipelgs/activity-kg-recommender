"""O perfil q5 no modo Q5 reproduz as recomendações da Q5 (etapa 6, experimento E1)."""
import pytest

from app import recomendador

REFERENCIA_Q5 = {
    "usr_ana":   [("Caminhada", 5), ("Natação", 4), ("Yoga", 3)],
    "usr_bruno": [("Crossfit", 5), ("Musculação", 3), ("Pilates", 3)],
    "usr_carla": [("Hidroginástica", 3), ("Natação", 3), ("Alongamento", 2)],
}


@pytest.mark.parametrize("usuario,esperado", REFERENCIA_Q5.items())
def test_reproduz_q5(base_q5, usuario, esperado):
    r = recomendador.recomendar(usuario=usuario, modo_q5=True, limite=3)
    obtido = [(x["nome"], x["score"]) for x in r["recomendadas"]]
    assert obtido == esperado


def test_resposta_completa(base_q5):
    r = recomendador.recomendar(usuario="usr_ana", modo_q5=True, limite=3)
    top = r["recomendadas"][0]
    assert set(top["componentes"]) == {"objetivos", "local", "equipamento", "similares", "combina"}
    assert top["caminhos"] and top["arestas"]
    descartadas = {d["atividade"]: d for d in r["descartadas"]}
    assert "atv_q5_corrida" in descartadas
    ev = descartadas["atv_q5_corrida"]["motivos"][0]
    assert ev["regra"] == "R3" and ev["via"] == "AtividadeAltoImpacto"
    assert r["consultas"] and all("cypher" in c and "ms" in c for c in r["consultas"])
