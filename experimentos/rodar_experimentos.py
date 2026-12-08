"""Experimentos E1–E7 de comparação entre a Q5 (OWL 2 + Owlready2/HermiT) e o grafo (Neo4j + regras Cypher).

Cada experimento salva experimentos/resultados/E<n>.json e E<n>.md (tabela pronta para o relatório);
resultados/README.md junta tudo.

Uso (recomendado, com Java/HermiT no container):
    docker compose --profile experimentos run --rm experimentos
    docker compose --profile experimentos run --rm experimentos --so E1,E2 --rapido

O script apaga e recarrega a base várias vezes; no fim, volta ao perfil completo com o motor executado.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
import traceback
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "api"))
sys.path.insert(0, str(RAIZ / "scripts"))
os.environ.setdefault("SEED_DIR", str(RAIZ / "seed"))
os.environ.setdefault("Q5_DIR", str(RAIZ / "q5"))

from app import comparacao, consistencia, db, motor, recomendador, seed  # noqa: E402
import gerar_seed  # noqa: E402

RES = RAIZ / "experimentos" / "resultados"
OWL_DECL = RAIZ / "q5" / "atividades_declarado.owl"
OWL_INF = RAIZ / "q5" / "atividades.owl"
NS = "http://ppgi.ufal.br/ia/atividades.owl#"
REFERENCIA_Q5 = {
    "usr_ana": [("Caminhada", 5), ("Natação", 4), ("Yoga", 3)],
    "usr_bruno": [("Crossfit", 5), ("Musculação", 3), ("Pilates", 3)],
    "usr_carla": [("Hidroginástica", 3), ("Natação", 3), ("Alongamento", 2)],
}


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------
def tabela(cab: list[str], linhas: list[list]) -> str:
    fmt = lambda v: ("" if v is None else str(v)).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    out = ["| " + " | ".join(cab) + " |", "| " + " | ".join("---" for _ in cab) + " |"]
    out += ["| " + " | ".join(fmt(v) for v in l) + " |" for l in linhas]
    return "\n".join(out)


def salvar(nome: str, titulo: str, dados: dict, md: str) -> None:
    RES.mkdir(parents=True, exist_ok=True)
    (RES / f"{nome}.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (RES / f"{nome}.md").write_text(f"# {nome} — {titulo}\n\n{md.strip()}\n", encoding="utf-8")
    print(f"  → {nome}.json / {nome}.md")


def owlready():
    try:
        import owlready2  # noqa: F401
        from shutil import which
        if not which("java"):
            return None, "Java não encontrado (rode no container: docker compose --profile experimentos run --rm experimentos)"
        return owlready2, None
    except ImportError:
        return None, "owlready2 não instalado"


def carregar_owl(caminho: Path):
    import owlready2 as o2
    w = o2.World()
    onto = w.get_ontology(f"file://{caminho}").load()
    return w, onto


def raciocinar(w):
    import owlready2 as o2
    t0 = time.perf_counter()
    o2.sync_reasoner_hermit(w, infer_property_values=True, debug=0)
    return round((time.perf_counter() - t0) * 1000, 1)


def owl_com_triplas(triplas: list[tuple[str, str, str]]) -> Path:
    """Copia o OWL declarado acrescentando triplas (sujeito, predicado, objeto) do namespace da Q5."""
    from rdflib import OWL, RDF, Graph, URIRef
    g = Graph()
    g.parse(OWL_DECL)
    for s, p, o in triplas:
        P = RDF.type if p == "a" else URIRef(NS + p)
        O = OWL.NamedIndividual if o == "NamedIndividual" else URIRef(NS + o)
        g.add((URIRef(NS + s), P, O))
    f = Path(tempfile.mkstemp(suffix=".owl")[1])
    g.serialize(f, format="xml")
    return f


# ---------------------------------------------------------------------------
# E1 — mesmas recomendações
# ---------------------------------------------------------------------------
def e1():
    seed.reset("q5")
    motor.executar()
    linhas, dados = [], []
    for uid, ref in REFERENCIA_Q5.items():
        r = recomendador.recomendar(usuario=uid, modo_q5=True, limite=3)
        kg = [(x["nome"], x["score"]) for x in r["recomendadas"]]
        dados.append({"usuario": uid, "q5": ref, "kg": kg, "iguais": kg == ref,
                      "componentes": [x["componentes"] for x in r["recomendadas"]]})
        linhas.append([r["usuario_info"]["nome"], ", ".join(f"{n} ({s})" for n, s in ref),
                       ", ".join(f"{n} ({s})" for n, s in kg), "sim" if kg == ref else "**não**"])
    md = ("Perfil `q5`, modo Q5 (pesos novos em zero, sem diversidade), top 3.\n\n" +
          tabela(["Usuário", "Q5 (Owlready2 + HermiT)", "KG (Neo4j + Cypher)", "Idêntico"], linhas) +
          f"\n\nResultado: **{sum(d['iguais'] for d in dados)}/3 idênticos** (nomes, ordem e pontos).")
    salvar("E1", "Mesmas recomendações", {"usuarios": dados}, md)


# ---------------------------------------------------------------------------
# E2 — mesmas inferências
# ---------------------------------------------------------------------------
def e2():
    seed.reset("q5")
    trace = motor.executar()
    r = comparacao.comparar_com_hermit(str(OWL_INF), str(OWL_DECL))
    linhas = [[f["de"], f["tipo"], f["para"], f["regra"], f["via"], f.get("fonte") or ""]
              for f in sorted(r["fatos_iguais"], key=lambda f: (f["tipo"], f["de"], f["para"]))]
    por_tipo = {}
    for f in r["fatos_iguais"]:
        por_tipo[f["tipo"]] = por_tipo.get(f["tipo"], 0) + 1
    md = f"""
O que o HermiT deduziu = `q5/atividades.owl` − `q5/atividades_declarado.owl`, convertido para o vocabulário do
grafo. Comparado às arestas `inferido: true` do perfil `q5` depois do motor ({trace['iteracoes']} iterações,
{trace['ms_total']} ms).

{tabela(["Medida", "Valor"], [
    ["Fatos deduzidos pelo HermiT (sem a inversa objetivoAtendidoPor)", r["hermit_total"]],
    ["Fatos deduzidos pelo motor (sem SIMILAR_A)", r["kg_total"]],
    ["Iguais", r["iguais"]],
    ["Só no HermiT", len(r["so_hermit"])],
    ["Só no KG (sem explicação)", len(r["so_kg"])],
    ["Só no KG, implícitos no HermiT (Owlready2 não grava)", len(r["implicitas_no_hermit"])],
    ["Triplas objetivoAtendidoPor ignoradas (inversa)", len(r["ignorados_owl"])],
])}

Iguais por tipo: {", ".join(f"{k} {v}" for k, v in sorted(por_tipo.items()))}.

## Inferências implícitas no HermiT

{tabela(["De", "Tipo", "Para", "Regra", "Motivo"],
        [[f["de"], f["tipo"], f["para"], f["regra"], f["motivo"]] for f in r["implicitas_no_hermit"]])}

## Os fatos iguais, com a regra e o `via` que o KG registra (o HermiT não diz por quê)

{tabela(["De", "Tipo", "Para", "Regra", "Via", "Fonte"], linhas)}
"""
    salvar("E2", "Mesmas inferências", {**r, "trace": trace}, md)


# ---------------------------------------------------------------------------
# E3 — atividade nova
# ---------------------------------------------------------------------------
NOVA = {"codigo": "E3001", "categoria": "Running", "met": "8.3", "met_estimado": "false",
        "descricao": "Trail running, moderate pace, outdoor"}


def e3():
    import yaml
    seed.reset("completo")
    motor.executar()
    passos = []
    # (a) só MET, categoria e descrição: o motor classifica, mas faltam impacto → V5 tira da recomendação
    db.consulta("""CREATE (a:Atividade {id:'atv_E3001', nome:$d, descricao:$d, fonte:'compendium', codigo:'E3001',
                   met:8.3, metEstimado:false, categoria:'Running', grupo:'trail running', grupoNome:'Trail running'})
                   WITH a MATCH (c:Classe {id:'cls_cat_running'}) CREATE (a)-[:INSTANCIA_DE {origem:'compendium'}]->(c)""",
                {"d": NOVA["descricao"]}, nome="E3 inserir")
    t = motor.executar(limpar=False)
    v5 = [v for v in consistencia.verificar()["verificacoes"] if v["id"] == "V5"][0]
    fatos_a = [f for f in motor.fatos_inferidos(usuario="atv_E3001", limite=5000) if f["de"] == "atv_E3001"]
    passos.append({"etapa": "só MET/categoria/descrição", "motor_ms": t["ms_total"], "criados": t["total_criados"],
                   "fatos": fatos_a, "v5": [x for x in v5["violacoes"] if x["no"] == "atv_E3001"]})
    # (b) marcação por palavra-chave (o mesmo YAML do seed) e motor de novo
    marc = gerar_seed.Marcador(yaml.safe_load((RAIZ / "seed" / "marcacao.yaml").read_text(encoding="utf-8")))
    m = marc.marcar(NOVA["categoria"], NOVA["descricao"], NOVA["codigo"])
    _, ars = gerar_seed.atividade_compendium(NOVA, m)
    seed.carregar_arestas([a for a in ars if a["tipo"] != "INSTANCIA_DE" or a["para"] != "cls_cat_running"])
    t = motor.executar(limpar=False)
    fatos_b = [f for f in motor.fatos_inferidos(usuario="atv_E3001", limite=5000) if f["de"] == "atv_E3001"]
    cand = db.consulta("MATCH (u:Usuario)-[:CANDIDATA]->(:Atividade {id:'atv_E3001'}) RETURN u.nome AS n ORDER BY n",
                       nome="E3 candidatos")
    passos.append({"etapa": "com marcação", "marcacao": m, "motor_ms": t["ms_total"], "criados": t["total_criados"],
                   "fatos": fatos_b, "candidata_para": [c["n"] for c in cand]})
    db.consulta("MATCH (a:Atividade {id:'atv_E3001'}) DETACH DELETE a", nome="E3 limpar")

    # Q5: o mesmo, no OWL. A Q5 não tem MET nem categoria: o que dá para declarar é o tipo e o impacto.
    o2, erro = owlready()
    q5 = {"erro": erro}
    if o2:
        caminho = owl_com_triplas([("TrailRunning", "a", "NamedIndividual"), ("TrailRunning", "a", "AtividadeAerobica"),
                                   ("TrailRunning", "temImpacto", "Alto")])
        w, onto = carregar_owl(caminho)
        ms = raciocinar(w)
        x = onto.TrailRunning
        q5 = {"ms_hermit": ms, "tipos": sorted(c.name for c in x.is_a),
              "atendeObjetivo": sorted(o.name for o in x.atendeObjetivo),
              "contraindicadaPara": sorted(o.name for o in x.contraindicadaPara),
              "candidata_para": sorted(u.name for u in onto.Usuario.instances() if x in u.atividadeCandidata),
              "nivelMinimo": getattr(x.nivelMinimo, "name", None)}
        caminho.unlink()
    resumo = [
        ["Entrada", "MET 8,3, categoria Running, descrição", "tipo AtividadeAerobica + temImpacto Alto (sem MET: a Q5 não tem o conceito)"],
        ["O que foi preciso fazer", "inserir o nó; aplicar a marcação (mesmo YAML do seed); rodar o motor",
         "declarar o indivíduo; rodar o HermiT (sync_reasoner)"],
        ["Tempo de raciocínio", f"{passos[1]['motor_ms']} ms (motor sobre 612+1 atividades e 33 usuários)",
         f"{q5.get('ms_hermit', '—')} ms (HermiT sobre 11 atividades e 3 usuários)"],
        ["Classes deduzidas", ", ".join(sorted(f["para_nome"] for f in fatos_b if f["tipo"] == "INSTANCIA_DE")),
         ", ".join(q5.get("tipos", [])) or q5.get("erro")],
        ["Objetivos deduzidos", ", ".join(sorted(f["para_nome"] for f in fatos_b if f["tipo"] == "ATENDE_OBJETIVO")),
         ", ".join(q5.get("atendeObjetivo", []))],
        ["Contraindicações", ", ".join(sorted(f["para_nome"] for f in fatos_b if f["tipo"] == "CONTRAINDICADA_PARA")),
         ", ".join(q5.get("contraindicadaPara", []))],
        ["Nível mínimo", ", ".join(f["para_nome"] for f in fatos_b if f["tipo"] == "NIVEL_MINIMO"),
         q5.get("nivelMinimo") or "nenhum (a Q5 não deduz nível)"],
        ["Candidata para", f"{len(passos[1]['candidata_para'])} usuários", ", ".join(q5.get("candidata_para", []))],
    ]
    md = f"""
Atividade nova: “{NOVA['descricao']}”, MET {NOVA['met']}, categoria {NOVA['categoria']}.

{tabela(["", "KG (Neo4j + regras)", "Q5 (OWL + HermiT)"], resumo)}

Só com MET, categoria e descrição (sem a marcação), o motor já deduz intensidade, tipo (pela categoria), Cardio,
objetivos e nível mínimo ({len(fatos_a)} fatos), mas a V5 aponta **{', '.join(passos[0]['v5'][0]['faltando']) if passos[0]['v5'] else 'nada'}**
e a atividade fica fora da recomendação até receber impacto. Marcação aplicada: impacto `{m['impacto'][0]}`
(gatilho “{m['impacto'][1]}”), local {[v for v, _ in m['local']] or 'nenhum'}.

## Fatos deduzidos pelo motor (com marcação)

{tabela(["Tipo", "Para", "Regra", "It.", "Via", "Fonte"],
        [[f["tipo"], f["para_nome"], f["regra"], f["iteracao"], f["via"], f["fonte"] or ""]
         for f in fatos_b if f["tipo"] != "CANDIDATA"])}
"""
    salvar("E3", "Atividade nova", {"kg": passos, "q5": q5}, md)


# ---------------------------------------------------------------------------
# E4 — inconsistência
# ---------------------------------------------------------------------------
def e4():
    seed.reset("q5")
    motor.executar()
    consistencia.injetar_inconsistencia()
    t0 = time.perf_counter()
    trace = motor.executar(limpar=False)
    ver = consistencia.verificar()
    ms_kg = round((time.perf_counter() - t0) * 1000, 1)
    falhas = {v["id"]: v["violacoes"] for v in ver["verificacoes"] if not v["ok"]}
    rec = recomendador.recomendar(usuario="usr_ana", modo_q5=True, limite=3)
    consistencia.remover_inconsistencia()

    o2, erro = owlready()
    q5 = {"erro": erro}
    if o2:
        caminho = owl_com_triplas([("AtvInconsistente", "a", "NamedIndividual"),
                                   ("AtvInconsistente", "a", "AtividadeAerobica"),
                                   ("AtvInconsistente", "temImpacto", "Baixo"),
                                   ("AtvInconsistente", "temImpacto", "Alto")])
        w, _ = carregar_owl(caminho)
        try:
            ms = raciocinar(w)
            q5 = {"inconsistente": False, "ms": ms}
        except o2.OwlReadyInconsistentOntologyError as e:
            q5 = {"inconsistente": True, "excecao": type(e).__name__, "mensagem": str(e)[:300]}
        caminho.unlink()
    md = f"""
Atividade de teste com impacto Baixo e Alto ao mesmo tempo (`temImpacto` é funcional e Baixo ≠ Alto por `AllDifferent`).

{tabela(["", "KG (Neo4j)", "Q5 (OWL + HermiT)"], [
    ["Aceita o dado?", "sim — o Neo4j grava as duas arestas",
     "não — " + (q5.get("excecao", "") + " ao raciocinar" if q5.get("inconsistente") else str(q5.get("erro") or q5))],
    ["Como o erro aparece", f"verificações: {', '.join(falhas) or 'nenhuma'} ({ms_kg} ms com o motor)",
     "o reasoner recusa a ontologia inteira; nenhuma inferência sai"],
    ["Recomendação continua?", f"sim — Ana recebe {', '.join(x['nome'] for x in rec['recomendadas'])}",
     "não, até remover o indivíduo"],
])}

## Violações encontradas no KG

{tabela(["Verificação", "Violação"], [[k, json.dumps(x, ensure_ascii=False)] for k, v in falhas.items() for x in v])}
"""
    salvar("E4", "Inconsistência", {"kg": {"falhas": falhas, "trace": trace}, "q5": q5}, md)


# ---------------------------------------------------------------------------
# E5 — ausência de informação
# ---------------------------------------------------------------------------
def e5():
    seed.reset("q5")
    motor.executar()
    q = ("MATCH (a:Atividade) WHERE NOT EXISTS { (a)-[:EXIGE_EQUIPAMENTO]->() } "
         "RETURN a.nome AS nome ORDER BY nome")
    t0 = time.perf_counter()
    kg = [r["nome"] for r in db.consulta(q, nome="E5")]
    ms_kg = round((time.perf_counter() - t0) * 1000, 1)
    o2, erro = owlready()
    q5 = {"erro": erro}
    if o2:
        from owlready2 import Not, Thing
        w, onto = carregar_owl(OWL_DECL)
        with onto:
            class SemEquipamento(onto.Atividade):  # noqa: D401
                equivalent_to = [onto.Atividade & Not(onto.exigeEquipamento.some(Thing))]
        ms = raciocinar(w)
        q5 = {"consulta": "SemEquipamento ≡ Atividade and not (exigeEquipamento some Thing)",
              "instancias": sorted(x.name for x in SemEquipamento.instances()), "ms": ms}
    md = f"""
Pergunta: “quais atividades não exigem equipamento?”

{tabela(["", "KG (mundo fechado)", "Q5 (OWL, mundo aberto)"], [
    ["Consulta", f"`{q}`", f"`{q5.get('consulta', '—')}` + HermiT"],
    ["Resposta", ", ".join(kg), (", ".join(q5["instancias"]) or "nenhuma") if "instancias" in q5 else q5.get("erro")],
    ["Tempo", f"{ms_kg} ms", f"{q5.get('ms', '—')} ms"],
])}

No OWL, não declarar `exigeEquipamento` não significa “não exige”: a ausência do fato não autoriza a negação
(suposição de mundo aberto), então o HermiT não classifica nenhuma atividade em `SemEquipamento`. No Neo4j,
`NOT EXISTS` lê a ausência da aresta como falso (mundo fechado) e responde direto. Para o OWL concluir, cada
atividade precisaria de um axioma de fechamento (ex.: `exigeEquipamento max 0`).
"""
    salvar("E5", "Ausência de informação", {"kg": kg, "q5": q5}, md)


# ---------------------------------------------------------------------------
# E6 — escala
# ---------------------------------------------------------------------------
def dados_escala(n_atividades: int, n_usuarios: int) -> dict:
    q5 = gerar_seed.ler_owl_q5(OWL_DECL)
    codigos = None
    categorias = list(gerar_seed.CATEGORIAS) if n_atividades <= 612 else None  # None = Compendium inteiro
    if n_atividades <= 10:
        mapa = json.loads((RAIZ / "seed/fontes/mapeamento_q5_compendium.json").read_text(encoding="utf-8"))
        codigos = {v["codigo"] for v in mapa["atividades"].values()}
    d, _, _ = gerar_seed.montar_completo(q5, categorias, n_sinteticos=n_usuarios)
    if codigos:
        manter = {"atv_" + c for c in codigos}
        d["nos"]["Atividade"] = [a for a in d["nos"]["Atividade"] if a["id"] in manter]
        d["arestas"] = [a for a in d["arestas"]
                        if not (a["de"].startswith("atv_") and a["de"] not in manter)
                        and not (a["para"].startswith("atv_") and a["para"] not in manter)]
    return d


def hermit_escala(n_usuarios: int) -> float | None:
    """Mesma base da Q5 (10 atividades) com n usuários sintéticos a mais, no HermiT."""
    import random
    trip = []
    rnd = random.Random(42)
    objetivos = ["PerderPeso", "GanharForca", "MelhorarFlexibilidade", "ReduzirEstresse", "MelhorarCondicionamento"]
    for i in range(n_usuarios):
        u = f"Sint{i}"
        trip += [(u, "a", "NamedIndividual"), (u, "a", "Usuario"),
                 (u, "temNivel", rnd.choice(["Iniciante", "Intermediario", "Avancado"]))]
        trip += [(u, "temObjetivo", o) for o in rnd.sample(objetivos, 2)]
    caminho = owl_com_triplas(trip)
    w, _ = carregar_owl(caminho)
    ms = raciocinar(w)
    caminho.unlink()
    return ms


def e6(rapido: bool, continuar: bool = False):
    atividades = [10, 612, 1111]
    usuarios = [30, 300] if rapido else [30, 300, 3000]
    linhas, dados = [], []
    anteriores = {}
    if continuar and (RES / "E6.json").exists():
        for it in json.loads((RES / "E6.json").read_text(encoding="utf-8"))["kg"]:
            if "erro" not in it or it.get("interrompido"):
                anteriores[(it["caso"][0], it["caso"][1])] = it
    for na in atividades:
        for nu in usuarios:
            if (na, nu) in anteriores:
                item = anteriores[(na, nu)]
                print(f"  E6: {na} × {nu} reaproveitado de E6.json")
                dados.append(item)
                linhas.append([item["atividades"], item["usuarios"], item.get("carga_ms"), item.get("motor_ms"),
                               item.get("iteracoes"), item.get("inferidas"), item.get("r6_similar_a"),
                               item.get("recomendacao_ms"), item.get("erro", "")])
                continue
            print(f"  E6: {na} atividades × {nu} usuários")
            try:
                d = dados_escala(na, nu)
                seed.limpar()
                t0 = time.perf_counter()
                seed.carregar_dados("completo", d)
                carga = round((time.perf_counter() - t0) * 1000)
                t = motor.executar()
                tempos = []
                for _ in range(3):
                    t1 = time.perf_counter()
                    r = recomendador.recomendar(usuario="usr_ana")
                    tempos.append((time.perf_counter() - t1) * 1000)
                est = db.consulta("MATCH ()-[r {inferido:true}]->() RETURN count(r) AS n", nome="E6")[0]["n"]
                item = {"caso": [na, nu], "atividades": len(d["nos"]["Atividade"]), "usuarios": len(d["nos"]["Usuario"]),
                        "r6_similar_a": t["por_regra"].get("R6", {}).get("criados"),
                        "carga_ms": carga, "motor_ms": t["ms_total"], "iteracoes": t["iteracoes"],
                        "inferidas": est, "por_regra": t["por_regra"],
                        "recomendacao_ms": round(statistics.median(tempos)), "candidatas_ana": r["total_candidatas"]}
            except Exception as e:  # noqa: BLE001
                item = {"caso": [na, nu], "atividades": na, "usuarios": nu, "erro": f"{type(e).__name__}: {str(e)[:200]}"}
            dados.append(item)
            print(f"  E6: {na} × {nu} ok ({item.get('motor_ms')} ms de motor)" if "erro" not in item
                  else f"  E6: {na} × {nu} falhou: {item['erro']}")
            # Parcial a cada caso: os casos grandes levam dezenas de minutos e --continuar os reaproveita.
            (RES / "E6.json").write_text(json.dumps({"kg": dados, "parcial": True}, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
            linhas.append([item["atividades"], item["usuarios"], item.get("carga_ms"), item.get("motor_ms"),
                           item.get("iteracoes"), item.get("inferidas"), item.get("r6_similar_a"),
                           item.get("recomendacao_ms"), item.get("erro", "")])
    o2, erro = owlready()
    hermit = []
    if o2:
        for nu in [0] + usuarios:
            try:
                hermit.append({"atividades": 10, "usuarios": 3 + nu, "hermit_ms": hermit_escala(nu)})
            except Exception as e:  # noqa: BLE001
                hermit.append({"atividades": 10, "usuarios": 3 + nu, "erro": str(e)[:200]})
            print(f"  E6 HermiT: {hermit[-1]}")
    md = f"""
Base completa (taxonomia do perfil `completo`), usuários sintéticos com semente fixa. 10 atividades = as
equivalentes da Q5 no Compendium; 612 = recorte; 1.111 = Compendium inteiro. Tempo da recomendação = mediana de
3 chamadas para a Ana (inclui as 6–7 consultas e a montagem da justificativa).

## KG (Neo4j + motor Cypher)

{tabela(["Atividades", "Usuários", "Carga (ms)", "Motor (ms)", "Iterações", "Arestas inferidas", "SIMILAR_A (R6)", "Recomendação (ms)", "Erro"], linhas)}

R5 (`CANDIDATA`) cresce com usuários × atividades; R6 (`SIMILAR_A`) cresce com o quadrado do número de usuários,
e mais ainda quando o catálogo é pequeno (com 10 atividades, quase todo par de usuários passa do limiar 0,2).
Por isso R5 e R6 rodam em lotes por usuário (`CALL … IN TRANSACTIONS`); sem os lotes, 3.000 usuários estouram a
memória de transação do Neo4j (heap de 1 GB). O caso 1.111 × 3.000 foi interrompido: R6 terminou a primeira
passada (2,3 milhões de `SIMILAR_A`), mas a iteração de verificação do ponto fixo — que reexamina todos os pares —
não acabou em 11 h. Próximos passos: rodar R6 uma única vez fora do laço (ela só depende de `PRATICA`, que nenhuma
regra produz) e limitar os vizinhos por usuário (top-k).

## Q5 (Owlready2 + HermiT), mesma ontologia com usuários a mais

{tabela(["Atividades", "Usuários", "HermiT (ms)", "Erro"],
        [[h["atividades"], h["usuarios"], h.get("hermit_ms"), h.get("erro", "")] for h in hermit]) if hermit else erro}

O tempo do HermiT inclui iniciar a JVM a cada chamada (cerca de 1 s), como acontece no `sync_reasoner` da Q5.
"""
    salvar("E6", "Escala", {"kg": dados, "hermit": hermit, "hermit_erro": erro}, md)


# ---------------------------------------------------------------------------
# E7 — dados da Q5 × dados reais
# ---------------------------------------------------------------------------
def e7():
    res = {}
    for perfil in ("q5", "completo"):
        seed.reset(perfil)
        t = motor.executar()
        res[perfil] = {"motor": {k: t[k] for k in ("iteracoes", "total_criados", "ms_total", "por_regra")}}
        for uid in REFERENCIA_Q5:
            r = recomendador.recomendar(usuario=uid, modo_q5=(perfil == "q5"), limite=5)
            motivos = {}
            for d in r["descartadas"]:
                m = d["motivos"][0]
                chave = f"{m['motivo'].split(' (')[0]} ({m['regra']} via {m.get('via')})"
                motivos[chave] = motivos.get(chave, 0) + 1
            res[perfil][uid] = {
                "nome": r["usuario_info"]["nome"],
                "candidatas": r["total_candidatas"], "descartadas": len(r["descartadas"]),
                "motivos_descarte": dict(sorted(motivos.items(), key=lambda x: -x[1])[:4]),
                "top": [{"nome": x["nome"], "score": x["score"], "intensidade": x["intensidade"],
                         "componentes": x["componentes"], "plano": x["plano_semanal_min"]} for x in r["recomendadas"]],
                "similares": [s["nome"] for s in r["similares"][:3]],
            }
    linhas = []
    for uid in REFERENCIA_Q5:
        a, b = res["q5"][uid], res["completo"][uid]
        linhas.append([a["nome"], f"{a['candidatas']} / {a['descartadas']}",
                       "; ".join(f"{x['nome']} ({x['score']})" for x in a["top"][:3]),
                       f"{b['candidatas']} / {b['descartadas']}",
                       "; ".join(f"{x['nome']} ({x['score']}, {x['intensidade']})" for x in b["top"][:3])])
    motivos = []
    for uid in REFERENCIA_Q5:
        for k, v in res["completo"][uid]["motivos_descarte"].items():
            motivos.append([res["completo"][uid]["nome"], k, v])
    md = f"""
Ana, Bruno e Carla com os mesmos dados de perfil nos dois seeds. Perfil `q5` no modo Q5; perfil `completo` com os
pesos padrão, diversidade e similaridade.

{tabela(["Usuário", "q5: candidatas / descartadas", "q5: top 3", "completo: candidatas / descartadas", "completo: top 3"], linhas)}

Motor: perfil q5 {res['q5']['motor']['total_criados']} fatos em {res['q5']['motor']['iteracoes']} iterações
({res['q5']['motor']['ms_total']} ms); perfil completo {res['completo']['motor']['total_criados']} fatos em
{res['completo']['motor']['iteracoes']} iterações ({res['completo']['motor']['ms_total']} ms).

## Por que mudou (principais motivos de descarte no perfil completo, pelo trace)

{tabela(["Usuário", "Motivo (regra via classe)", "Atividades"], motivos)}

Com o Compendium, a intensidade vem do MET (R1) e passa a decidir objetivo (PerderPeso para moderada/vigorosa,
Condicionamento para Cardio) e nível mínimo (R3). Ana, iniciante, perde todas as vigorosas pelo nível; a lesão
no joelho veta as de alto impacto marcadas por palavra-chave.
"""
    salvar("E7", "Dados da Q5 × dados reais", res, md)


EXPERIMENTOS = {
    "E1": ("Mesmas recomendações", e1),
    "E2": ("Mesmas inferências", e2),
    "E3": ("Atividade nova", e3),
    "E4": ("Inconsistência", e4),
    "E5": ("Ausência de informação", e5),
    "E6": ("Escala", None),
    "E7": ("Dados da Q5 × dados reais", e7),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--so", default=",".join(EXPERIMENTOS), help="lista separada por vírgula, ex.: E1,E2")
    ap.add_argument("--rapido", action="store_true", help="E6 sem 3.000 usuários")
    ap.add_argument("--continuar", action="store_true", help="E6: reaproveita os casos sem erro de E6.json")
    args = ap.parse_args()
    db.aguardar()
    seed.criar_constraints()
    feitos = []
    try:
        for eid in [x.strip() for x in args.so.split(",") if x.strip()]:
            titulo, f = EXPERIMENTOS[eid]
            print(f"{eid} — {titulo}")
            t0 = time.perf_counter()
            try:
                e6(args.rapido, args.continuar) if eid == "E6" else f()
                feitos.append((eid, titulo, "ok", round(time.perf_counter() - t0, 1)))
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                feitos.append((eid, titulo, f"falhou: {e}", round(time.perf_counter() - t0, 1)))
    finally:
        print("Restaurando a base: perfil completo + motor")
        seed.reset("completo")
        motor.executar()
    indice = sorted(p.stem for p in RES.glob("E*.md"))
    (RES / "README.md").write_text(
        "# Resultados dos experimentos\n\nGerados por `experimentos/rodar_experimentos.py`.\n\n" +
        tabela(["Experimento", "Arquivo"], [[EXPERIMENTOS[i][0] if i in EXPERIMENTOS else i, f"[{i}.md]({i}.md)"]
                                           for i in indice]) +
        "\n\nÚltima execução: " + ", ".join(f"{e} {s} ({t} s)" for e, _, s, t in feitos) + "\n",
        encoding="utf-8")
    for e, t, s, d in feitos:
        print(f"{e} {t}: {s} ({d} s)")


if __name__ == "__main__":
    main()
