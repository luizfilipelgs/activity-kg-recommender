"""API do recomendador de atividades físicas baseado em grafo de conhecimento (Neo4j).

Documentação interativa em /docs (Swagger).
"""
from __future__ import annotations

import logging
import os
import threading
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import comparacao, consistencia, db, motor, recomendador, seed

log = logging.getLogger("kg")
_lock = threading.Lock()  # serializa operações que mudam a base (demo de um usuário por vez)

REFERENCIA_Q5 = {
    "usr_ana": [{"nome": "Caminhada", "score": 5}, {"nome": "Natação", "score": 4}, {"nome": "Yoga", "score": 3}],
    "usr_bruno": [{"nome": "Crossfit", "score": 5}, {"nome": "Musculação", "score": 3}, {"nome": "Pilates", "score": 3}],
    "usr_carla": [{"nome": "Hidroginástica", "score": 3}, {"nome": "Natação", "score": 3}, {"nome": "Alongamento", "score": 2}],
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.aguardar()
    seed.criar_constraints()
    if seed.base_vazia():
        perfil = os.getenv("SEED_PERFIL", "completo")
        log.warning("Base vazia: carregando perfil %s e executando o motor", perfil)
        seed.reset(perfil)
        motor.executar()
    else:
        recomendador.remover_temporarios()
        if motor.ultimo_trace() is None:
            motor.executar(limpar=False)
    yield
    db.fechar()


app = FastAPI(
    title="KG Recomendação de Atividades Físicas",
    description="Grafo de conhecimento no Neo4j + motor de inferência por regras Cypher (ponto fixo) + "
                "recomendador com justificativa. Conversão da Q5 (OWL 2 + HermiT) ampliada com o "
                "2024 Adult Compendium of Physical Activities e as diretrizes da OMS 2020.",
    version="1.0.0",
    lifespan=lifespan,
)
# A interface chega pela mesma origem (proxy do nginx em /api); CORS só para o Vite em desenvolvimento.
# Sem autenticação (fora do escopo): as portas são publicadas apenas em 127.0.0.1 no docker-compose.
CORS_ORIGENS = [o for o in os.getenv("CORS_ORIGENS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o]
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGENS, allow_methods=["GET", "POST", "DELETE"],
                   allow_headers=["Content-Type"])


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------
class Perfil(BaseModel):
    nome: str | None = "Perfil de teste"
    idade: int | None = None
    nivel: str = Field(..., examples=["niv_iniciante"])
    objetivos: list[str] = Field(default_factory=list, examples=[["obj_perder_peso", "obj_reduzir_estresse"]])
    restricoes: list[str] = Field(default_factory=list, examples=[["res_lesao_joelho"]])
    locais: list[str] = Field(default_factory=list, examples=[["loc_parque"]])
    equipamentos: list[str] = Field(default_factory=list, examples=[["eqp_tapete"]])
    praticas: list[str] = Field(default_factory=list, examples=[["atv_17160"]])


class Pesos(BaseModel):
    objetivo: float = 2.0
    local: float = 1.0
    equipamento: float = -0.5
    similares: float = 1.0
    combina: float = 0.5


class Filtros(BaseModel):
    orcamento: float | None = None
    intensidade_max: Literal["leve", "moderada", "vigorosa"] | None = None
    categorias: list[str] = Field(default_factory=list)


class PedidoRecomendacao(BaseModel):
    usuario: str | None = Field(None, examples=["usr_ana"])
    perfil: Perfil | None = None
    pesos: Pesos = Field(default_factory=Pesos)
    filtros: Filtros = Field(default_factory=Filtros)
    modo_q5: bool = False
    diversidade: bool | None = None
    limite: int | None = Field(None, ge=1, le=50, description="padrão: 3 no modo Q5, 10 no completo")
    limiar: float = Field(motor.LIMIAR_PADRAO, ge=0, le=1)


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------
@app.get("/saude", tags=["estado"])
def saude():
    """Estado da API e do Neo4j."""
    try:
        db.driver().verify_connectivity()
        n = db.consulta("MATCH (n) RETURN count(n) AS n", nome="saude", registrar=False)[0]["n"]
        return {"api": "ok", "neo4j": "ok", "uri": db.URI, "nos": n, "perfil_seed": seed.perfil_atual()}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, {"api": "ok", "neo4j": "indisponível", "erro": str(e)}) from e


@app.get("/catalogo", tags=["dados"])
def catalogo():
    """Objetivos, níveis, restrições, locais, equipamentos e categorias (para montar os inputs)."""
    def lista(rotulo, extra=""):
        return db.consulta(f"MATCH (n:{rotulo}) RETURN n.id AS id, n.nome AS nome{extra} ORDER BY "
                           + ("n.ordem" if "ordem" in extra else "n.nome"), nome=f"catálogo {rotulo}")
    cats = db.consulta("MATCH (a:Atividade) WHERE a.categoria IS NOT NULL "
                       "RETURN a.categoria AS categoria, count(*) AS n ORDER BY categoria", nome="categorias")
    return {
        "perfil_seed": seed.perfil_atual(),
        "objetivos": lista("Objetivo"),
        "niveis": lista("NivelCondicionamento", ", n.ordem AS ordem"),
        "impactos": lista("NivelImpacto", ", n.ordem AS ordem"),
        "restricoes": lista("Restricao", ", n.tipo AS tipo"),
        "locais": lista("Local", ", n.tipo AS tipo"),
        "equipamentos": lista("Equipamento"),
        "categorias": cats,
        "intensidades": [{"id": k, "met_max": v} for k, v in recomendador.INTENSIDADE_MAX.items()],
        "pesos_padrao": recomendador.PESOS_PADRAO,
        "limiar_similaridade": motor.LIMIAR_PADRAO,
    }


@app.get("/usuarios", tags=["dados"])
def usuarios():
    """Usuários cadastrados (sem os perfis temporários), com o perfil completo de cada um."""
    ids = db.consulta("MATCH (u:Usuario) WHERE NOT coalesce(u.temporario,false) "
                      "RETURN u.id AS id ORDER BY CASE u.fonte WHEN 'q5' THEN 0 ELSE 1 END, u.id", nome="usuários")
    return [recomendador.info_usuario(i["id"]) for i in ids]


@app.get("/atividades", tags=["dados"])
def atividades(busca: str = "", limite: int = Query(30, le=200)):
    """Busca de atividades por nome/código (para montar o histórico de um perfil)."""
    return db.consulta("MATCH (a:Atividade) WHERE toLower(a.nome) CONTAINS toLower($b) OR a.codigo = $b "
                       "RETURN a.id AS id, a.nome AS nome, a.codigo AS codigo, a.met AS met, a.categoria AS categoria "
                       "ORDER BY a.nome LIMIT $l", {"b": busca, "l": limite}, nome="busca atividades")


@app.post("/recomendar", tags=["recomendação"])
def recomendar(pedido: PedidoRecomendacao):
    """Perfil ou id + pesos → recomendações, descartadas, similares, caminhos, subgrafo e consultas."""
    if not pedido.usuario and not pedido.perfil:
        raise HTTPException(422, "informe `usuario` ou `perfil`")
    with _lock:
        try:
            return recomendador.recomendar(
                usuario=pedido.usuario, perfil=pedido.perfil.model_dump() if pedido.perfil else None,
                pesos=pedido.pesos.model_dump(), modo_q5=pedido.modo_q5, diversidade=pedido.diversidade,
                limite=pedido.limite, filtros=pedido.filtros.model_dump(), limiar=pedido.limiar)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e


@app.get("/subgrafo", tags=["recomendação"])
def subgrafo(usuario: str, modo_q5: bool = False, limite: int | None = None):
    """Nós e arestas percorridos na recomendação do usuário, no formato do Cytoscape."""
    with _lock:
        try:
            r = recomendador.recomendar(usuario=usuario, modo_q5=modo_q5, limite=limite)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
    return r["subgrafo"]


@app.post("/motor/executar", tags=["motor"])
def motor_executar(limpar: bool = True, limiar: float = Query(motor.LIMIAR_PADRAO, ge=0, le=1)):
    """Roda as regras R1–R6 até o ponto fixo e devolve o trace. `limpar` apaga as inferências antes."""
    with _lock:
        db.iniciar_registro()
        return motor.executar(limpar=limpar, limiar=limiar)


@app.get("/motor/trace", tags=["motor"])
def motor_trace():
    """Último trace do motor."""
    t = motor.ultimo_trace()
    if t is None:
        raise HTTPException(404, "o motor ainda não foi executado nesta instância da API")
    return t


@app.get("/motor/regras", tags=["motor"])
def motor_regras():
    """As regras (arquivos .cypher) na ordem em que o motor as executa."""
    return [{k: v for k, v in r.items() if k != "comandos"} | {"n_comandos": len(r["comandos"])}
            for r in motor.regras()]


@app.get("/motor/fatos", tags=["motor"])
def motor_fatos(regra: str | None = None, usuario: str | None = None, limite: int = Query(200, le=5000)):
    """Fatos inferidos (arestas inferido:true) com regra, iteração, via e fonte."""
    return motor.fatos_inferidos(regra=regra, usuario=usuario, limite=limite)


@app.get("/consistencia", tags=["consistência"])
def consistencia_rota():
    """Resultado das verificações V1–V5."""
    return consistencia.verificar()


@app.post("/seed/reset", tags=["base"])
def seed_reset(perfil: Literal["q5", "completo"] = "completo", rodar_motor: bool = True):
    """Apaga o grafo e recarrega o perfil (q5 ou completo). Opcionalmente roda o motor em seguida."""
    with _lock:
        db.iniciar_registro()
        r = seed.reset(perfil)
        r["motor"] = motor.executar() if rodar_motor else None
        r["consistencia_ok"] = consistencia.verificar()["ok"]
        return r


@app.post("/teste/inconsistencia", tags=["base"])
def teste_inconsistencia():
    """Insere a atividade de teste da Q5 com impacto Baixo e Alto, roda o motor e as verificações."""
    with _lock:
        consistencia.injetar_inconsistencia()
        trace = motor.executar(limpar=False)
        return {"inserida": consistencia.INCONSISTENTE, "motor": trace, "consistencia": consistencia.verificar()}


@app.delete("/teste/inconsistencia", tags=["base"])
def teste_inconsistencia_remover():
    """Remove a atividade de teste inconsistente."""
    with _lock:
        return consistencia.remover_inconsistencia()


@app.post("/teste/limpar-temporarios", tags=["base"])
def limpar_temporarios():
    """Remove os perfis temporários montados na interface."""
    with _lock:
        return {"removidos": recomendador.remover_temporarios()}


@app.get("/estatisticas", tags=["base"])
def estatisticas():
    """Contagem de nós por rótulo e de arestas por tipo: declaradas × marcadas × inferidas."""
    nos = db.consulta("MATCH (n) WHERE NOT n:Meta RETURN labels(n)[0] AS rotulo, count(*) AS n ORDER BY rotulo",
                      nome="contagem de nós")
    arestas = db.consulta("""
        MATCH ()-[r]->()
        WITH type(r) AS tipo, CASE WHEN r.inferido THEN 'inferida' WHEN r.origem = 'marcacao' THEN 'marcacao'
                                   ELSE 'declarada' END AS origem
        RETURN tipo, origem, count(*) AS n ORDER BY tipo, origem""", nome="contagem de arestas")
    por_regra = db.consulta("MATCH ()-[r {inferido:true}]->() RETURN r.regra AS regra, count(*) AS n ORDER BY regra",
                            nome="inferidas por regra")
    tot = {"declarada": 0, "marcacao": 0, "inferida": 0}
    for a in arestas:
        tot[a["origem"]] += a["n"]
    return {"perfil_seed": seed.perfil_atual(), "nos": nos, "arestas": arestas, "totais": tot,
            "inferidas_por_regra": por_regra}


@app.get("/cobertura", tags=["base"])
def cobertura():
    """Relatório da marcação por palavra-chave (seed/cobertura.md)."""
    caminho = seed.SEED_DIR / "cobertura.md"
    return {"markdown": caminho.read_text(encoding="utf-8") if caminho.exists() else ""}


@app.get("/comparar/q5", tags=["comparação"])
def comparar_q5():
    """Experimento E1 ao vivo: KG (modo Q5, top 3) × resultado de referência da Q5, por usuário.
    No perfil q5 inclui também o E2 (inferências do KG × HermiT)."""
    with _lock:
        perfil = seed.perfil_atual()
        linhas = []
        for uid, ref in REFERENCIA_Q5.items():
            r = recomendador.recomendar(usuario=uid, modo_q5=True, limite=3)
            kg = [{"nome": x["nome"], "score": x["score"], "codigo": x["codigo"]} for x in r["recomendadas"]]
            iguais = [{"nome": k["nome"], "score": k["score"]} for k in kg] == ref
            linhas.append({"usuario": uid, "nome": r["usuario_info"]["nome"], "q5": ref, "kg": kg, "iguais": iguais})
        e2 = comparacao.comparar_com_hermit() if perfil == "q5" else None
        return {"perfil_seed": perfil, "usuarios": linhas, "todos_iguais": all(l["iguais"] for l in linhas), "e2": e2}
