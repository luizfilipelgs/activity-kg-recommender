# /// script
# requires-python = ">=3.11"
# dependencies = ["rdflib>=7.0", "pyyaml>=6.0"]
# ///
"""Gera o seed do grafo de conhecimento a partir das fontes versionadas.

Entradas:
  q5/atividades_declarado.owl              -> taxonomia da Q5 + seed/q5_base.json
  seed/fontes/compendium_2024_adulto.csv   -> atividades do perfil completo
  seed/fontes/mapeamento_q5_compendium.json
  seed/marcacao.yaml                       -> tipo, impacto, local, equipamento por palavra-chave

Saídas:
  seed/taxonomia.json   classes, hierarquia, definições, conhecimento de classe, fontes
  seed/q5_base.json     perfil q5 (só fatos declarados)
  seed/completo.json    perfil completo (recorte do Compendium + usuários)
  seed/cobertura.md     relatório da marcação por palavra-chave

O JSON contém apenas fatos declarados: nenhuma CANDIDATA, nenhuma classe definida
preenchida, nenhuma intensidade. Isso é trabalho do motor de inferência.

Uso:  uv run scripts/gerar_seed.py
"""
from __future__ import annotations

import csv
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import yaml
from rdflib import OWL, RDF, RDFS, Graph, URIRef
from rdflib.collection import Collection

RAIZ = Path(__file__).resolve().parent.parent
SEED = RAIZ / "seed"
FONTES = SEED / "fontes"
Q5 = RAIZ / "q5"

NS = "http://ppgi.ufal.br/ia/atividades.owl#"

# ---------------------------------------------------------------------------
# Vocabulário comum: OWL -> grafo
# ---------------------------------------------------------------------------
# Classes-raiz da Q5 viram rótulos de nó (não nós :Classe).
RAIZES = {
    "Usuario": "Usuario",
    "Atividade": "Atividade",
    "Objetivo": "Objetivo",
    "NivelCondicionamento": "NivelCondicionamento",
    "NivelImpacto": "NivelImpacto",
    "Local": "Local",
    "Equipamento": "Equipamento",
    "RestricaoFisica": "Restricao",
}
PREFIXO = {
    "Usuario": "usr_",
    "Atividade": "atv_",
    "Classe": "cls_",
    "Objetivo": "obj_",
    "NivelCondicionamento": "niv_",
    "NivelImpacto": "imp_",
    "Local": "loc_",
    "Equipamento": "eqp_",
    "Restricao": "res_",
}
PROP_OBJ = {
    "temObjetivo": "TEM_OBJETIVO",
    "temNivel": "TEM_NIVEL",
    "temRestricao": "TEM_RESTRICAO",
    "prefereLocal": "PREFERE_LOCAL",
    "possuiEquipamento": "POSSUI_EQUIPAMENTO",
    "praticaAtividade": "PRATICA",
    "atendeObjetivo": "ATENDE_OBJETIVO",
    "temImpacto": "TEM_IMPACTO",
    "nivelMinimo": "NIVEL_MINIMO",
    "realizadaEm": "REALIZADA_EM",
    "exigeEquipamento": "EXIGE_EQUIPAMENTO",
    "contraindicadaPara": "CONTRAINDICADA_PARA",
    "combinaCom": "COMBINA_COM",
}
PROP_DADO = {
    "nome": "nome",
    "idade": "idade",
    "duracaoMinutos": "duracaoMin",
    "gastoCaloricoHora": "gastoCaloricoHora",
    "custoMensal": "custoMensal",
}
NOMES = {
    "Natacao": "Natação",
    "Hidroginastica": "Hidroginástica",
    "Musculacao": "Musculação",
    "Intermediario": "Intermediário",
    "Avancado": "Avançado",
    "Hipertensao": "Hipertensão",
    "LesaoJoelho": "Lesão no joelho",
    "PerderPeso": "Perder peso",
    "GanharForca": "Ganhar força",
    "MelhorarFlexibilidade": "Melhorar flexibilidade",
    "ReduzirEstresse": "Reduzir estresse",
    "MelhorarCondicionamento": "Melhorar condicionamento",
    "TenisCorrida": "Tênis de corrida",
}
ORDEM_NIVEL = {"Iniciante": 1, "Intermediario": 2, "Avancado": 3}  # dicionário NIVEL da Q5
ORDEM_IMPACTO = {"Baixo": 1, "Moderado": 2, "Alto": 3}
TIPO_LOCAL = {"LocalAberto": "aberto", "LocalFechado": "fechado", "LocalAquatico": "aquático"}
TIPO_RESTRICAO = {"RestricaoArticular": "articular", "RestricaoCardiaca": "cardíaca"}


def snake(nome: str) -> str:
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", nome)
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def id_classe(nome: str) -> str:
    s = snake(nome)
    if s.startswith("atividade_"):
        s = s[len("atividade_"):]
    return "cls_" + s


def nome_exibicao(local: str) -> str:
    return NOMES.get(local, re.sub(r"(?<=[a-z])(?=[A-Z])", " ", local))


def local_name(uri) -> str:
    return str(uri).split("#")[-1]


# ---------------------------------------------------------------------------
# 1. Q5: OWL declarado -> taxonomia da Q5 + q5_base.json
# ---------------------------------------------------------------------------
def ler_owl_q5(caminho: Path):
    g = Graph()
    g.parse(caminho)
    T = lambda n: URIRef(NS + n)  # noqa: E731

    classes: dict[str, dict] = {}
    subclasses, conhecimento, disjuncoes = [], [], []
    rotulo_de_classe: dict[str, str] = {}  # classe OWL -> rótulo-raiz

    def raiz_de(nome: str) -> str | None:
        if nome in RAIZES:
            return RAIZES[nome]
        for sup in g.objects(T(nome), RDFS.subClassOf):
            if isinstance(sup, URIRef) and str(sup).startswith(NS):
                return raiz_de(local_name(sup))
        return None

    for c in g.subjects(RDF.type, OWL.Class):
        if not isinstance(c, URIRef) or not str(c).startswith(NS):
            continue
        nome = local_name(c)
        rotulo_de_classe[nome] = raiz_de(nome)
        if nome in RAIZES:
            continue
        cid = id_classe(nome)
        cls = {"id": cid, "nome": nome, "definida": False, "fonte": "Q5", "perfis": ["q5", "completo"]}
        # hierarquia e axiomas de subclasse com restrição
        for sup in g.objects(c, RDFS.subClassOf):
            if isinstance(sup, URIRef):
                sn = local_name(sup)
                if str(sup).startswith(NS) and sn not in RAIZES:
                    subclasses.append({"de": cid, "para": id_classe(sn), "perfis": ["q5", "completo"]})
            elif (sup, RDF.type, OWL.Restriction) in g:
                prop = local_name(g.value(sup, OWL.onProperty))
                val = g.value(sup, OWL.hasValue)
                if val is not None:
                    conhecimento.append({"classe": cid, "tipo": PROP_OBJ[prop], "para_owl": local_name(val)})
        for d in g.objects(c, OWL.disjointWith):
            disjuncoes.append({"de": cid, "para": id_classe(local_name(d)), "perfis": ["q5", "completo"], "fonte": "Q5"})
        # classe definida (equivalent_to)
        eq = g.value(c, OWL.equivalentClass)
        if eq is not None:
            membros = list(Collection(g, g.value(eq, OWL.intersectionOf)))
            base = next(local_name(m) for m in membros if isinstance(m, URIRef))
            restr = next(m for m in membros if not isinstance(m, URIRef))
            prop = local_name(g.value(restr, OWL.onProperty))
            cls["definida"] = True
            cls["defRotulo"] = RAIZES[base]
            cls["defRel"] = PROP_OBJ[prop]
            hv = g.value(restr, OWL.hasValue)
            sv = g.value(restr, OWL.someValuesFrom)
            if hv is not None:
                cls["defTipo"] = "temValor"
                cls["defValor_owl"] = local_name(hv)
            else:
                cls["defTipo"] = "algumValorDe"
                cls["defClasse"] = id_classe(local_name(sv))
            cls["descricao"] = f"Definida (equivalent_to) na Q5: {base} and {prop} " + (
                f"value {local_name(hv)}" if hv is not None else f"some {local_name(sv)}")
        classes[cid] = cls

    # indivíduos
    individuos: dict[str, dict] = {}
    for ind in g.subjects(RDF.type, OWL.NamedIndividual):
        nome = local_name(ind)
        tipos = [local_name(t) for t in g.objects(ind, RDF.type) if t != OWL.NamedIndividual]
        rotulo = rotulo_de_classe[tipos[0]]
        individuos[nome] = {"owl": nome, "rotulo": rotulo, "tipos": tipos}

    def id_ind(nome: str) -> str:
        ind = individuos[nome]
        pre = PREFIXO[ind["rotulo"]]
        if ind["rotulo"] == "Atividade":
            pre += "q5_"
        return pre + snake(nome)

    for cls in classes.values():
        if "defValor_owl" in cls:
            cls["defValor"] = id_ind(cls.pop("defValor_owl"))
    for k in conhecimento:
        k["para"] = id_ind(k.pop("para_owl"))
        k["perfis"] = ["q5"] if k["classe"] == "cls_aerobica" else ["q5", "completo"]
        k["fonte"] = "Q5 (ilustrativa)" if k["tipo"] == "CONTRAINDICADA_PARA" else "Q5"

    nos: dict[str, list] = defaultdict(list)
    arestas: list[dict] = []
    for nome, ind in individuos.items():
        iid = id_ind(nome)
        rot = ind["rotulo"]
        props = {"id": iid, "nome": nome_exibicao(nome)}
        for p, o in g.predicate_objects(URIRef(NS + nome)):
            pn = local_name(p)
            if pn in PROP_DADO:
                v = o.toPython()
                props[PROP_DADO[pn]] = float(v) if pn == "custoMensal" else v
            elif pn in PROP_OBJ:
                arestas.append({"tipo": PROP_OBJ[pn], "de": iid, "para": id_ind(local_name(o))})
        if rot == "NivelCondicionamento":
            props["ordem"] = ORDEM_NIVEL[nome]
        if rot == "NivelImpacto":
            props["ordem"] = ORDEM_IMPACTO[nome]
        if rot == "Atividade":
            props["fonte"] = "q5"
        if rot == "Usuario":
            props["fonte"] = "q5"
            props["temporario"] = False
        for t in ind["tipos"]:
            if t in TIPO_LOCAL:
                props["tipo"] = TIPO_LOCAL[t]
            if t in TIPO_RESTRICAO:
                props["tipo"] = TIPO_RESTRICAO[t]
            if t not in RAIZES:
                arestas.append({"tipo": "INSTANCIA_DE", "de": iid, "para": id_classe(t)})
        nos[rot].append(props)

    for lista in nos.values():
        lista.sort(key=lambda n: n["id"])
    arestas.sort(key=lambda a: (a["tipo"], a["de"], a["para"]))
    return {
        "classes": classes,
        "subclasses": subclasses,
        "conhecimento": conhecimento,
        "disjuncoes": disjuncoes,
        "nos": dict(nos),
        "arestas": arestas,
        "id_ind": id_ind,
    }


# ---------------------------------------------------------------------------
# 2. Taxonomia completa (Q5 + Compendium + OMS 2020)
# ---------------------------------------------------------------------------
FONTES_CITACAO = {
    "Q5": "Lista 2, Questão 5 — ontologia OWL 2 (Owlready2 + HermiT)",
    "Q5 (ilustrativa)": "Axioma da Q5 sem fonte clínica — conhecimento ilustrativo",
    "OMS 2020": "Bull FC et al. WHO 2020 guidelines on physical activity and sedentary behaviour. Br J Sports Med. 2020;54(24):1451–1462",
    "Compendium 2024": "Herrmann SD et al. 2024 Adult Compendium of Physical Activities. J Sport Health Sci. 2024;13(1):6–12",
    "modelagem": "Decisão de modelagem deste projeto",
    "ilustrativa": "Conhecimento ilustrativo, sem fonte clínica",
    "marcacao": "Marcação por palavra-chave (seed/marcacao.yaml)",
    "ficticio": "Dado sintético gerado com semente fixa",
}

CATEGORIAS = {
    "Bicycling": "cls_aerobica",
    "Conditioning Exercise": None,  # tipo vem da marcação
    "Dancing": "cls_aerobica",
    "Running": "cls_aerobica",
    "Sports": "cls_esportiva",
    "Walking": "cls_aerobica",
    "Water Activities": "cls_aerobica",
    "Winter Activities": "cls_aerobica",
}


def id_categoria(cat: str) -> str:
    return "cls_cat_" + snake(cat)


def montar_taxonomia(q5) -> dict:
    classes = dict(q5["classes"])
    subclasses = list(q5["subclasses"])
    conhecimento = list(q5["conhecimento"])
    disjuncoes = list(q5["disjuncoes"])
    C = ["completo"]

    def add(cid, nome, perfis=C, **kw):
        classes[cid] = {"id": cid, "nome": nome, "definida": False, "perfis": perfis, **kw}

    add("cls_esportiva", "AtividadeEsportiva", fonte="modelagem")
    for cat, tipo in CATEGORIAS.items():
        add(id_categoria(cat), cat, fonte="Compendium 2024", categoriaCompendium=cat,
            descricao=f"Categoria '{cat}' do 2024 Adult Compendium")
        if tipo:
            subclasses.append({"de": id_categoria(cat), "para": tipo, "perfis": C})
    faixa = dict(definida=True, defTipo="faixaMet", defRotulo="Atividade", fonte="Compendium 2024")
    add("cls_leve", "AtividadeLeve", defMin=0.0, defMax=3.0, descricao="MET < 3", **faixa)
    add("cls_moderada", "AtividadeModerada", defMin=3.0, defMax=6.0, descricao="3 ≤ MET < 6", **faixa)
    add("cls_vigorosa", "AtividadeVigorosa", defMin=6.0, descricao="MET ≥ 6", **faixa)
    add("cls_muito_vigorosa", "AtividadeMuitoVigorosa", defMin=9.0, descricao="MET ≥ 9", **faixa)
    subclasses.append({"de": "cls_muito_vigorosa", "para": "cls_vigorosa", "perfis": C})
    add("cls_cardio", "AtividadeCardio", definida=True, defTipo="algumaClasseEMet", defRotulo="Atividade",
        defClasses=["cls_aerobica", "cls_esportiva"], defMin=3.0, fonte="OMS 2020",
        descricao="(AtividadeAerobica or AtividadeEsportiva) and MET ≥ 3")

    def k(classe, tipo, para, fonte):
        conhecimento.append({"classe": classe, "tipo": tipo, "para": para, "fonte": fonte, "perfis": C})

    k("cls_cardio", "ATENDE_OBJETIVO", "obj_melhorar_condicionamento", "OMS 2020")
    k("cls_moderada", "ATENDE_OBJETIVO", "obj_perder_peso", "modelagem")
    k("cls_vigorosa", "ATENDE_OBJETIVO", "obj_perder_peso", "modelagem")
    k("cls_flexibilidade", "ATENDE_OBJETIVO", "obj_reduzir_estresse", "modelagem")
    k(id_categoria("Walking"), "ATENDE_OBJETIVO", "obj_reduzir_estresse", "modelagem")
    k("cls_leve", "NIVEL_MINIMO", "niv_iniciante", "modelagem")
    k("cls_moderada", "NIVEL_MINIMO", "niv_iniciante", "modelagem")
    k("cls_vigorosa", "NIVEL_MINIMO", "niv_intermediario", "modelagem")
    k("cls_muito_vigorosa", "NIVEL_MINIMO", "niv_avancado", "modelagem")
    k("cls_muito_vigorosa", "CONTRAINDICADA_PARA", "res_hipertensao", "ilustrativa")

    # Disjunções (V3). Baixo/Alto impacto decorrem de temImpacto funcional + AllDifferent na Q5.
    disjuncoes.append({"de": "cls_baixo_impacto", "para": "cls_alto_impacto", "perfis": ["q5", "completo"], "fonte": "Q5"})
    for a, b in [("cls_leve", "cls_moderada"), ("cls_leve", "cls_vigorosa"), ("cls_moderada", "cls_vigorosa")]:
        disjuncoes.append({"de": a, "para": b, "perfis": C, "fonte": "Compendium 2024"})

    return {
        "descricao": "Classes, hierarquia (SUBCLASSE_DE), definições (classes definidas, regra R1), "
                     "conhecimento de classe (regra R3) e disjunções (V3). Cada item traz os perfis em que vale.",
        "fontes": FONTES_CITACAO,
        "classes": sorted(classes.values(), key=lambda c: c["id"]),
        "subclasses": subclasses,
        "conhecimento": conhecimento,
        "disjuncoes": disjuncoes,
    }


# ---------------------------------------------------------------------------
# 3. Marcação por palavra-chave
# ---------------------------------------------------------------------------
class Marcador:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.uso = Counter()
        self.conflitos: list[str] = []

    @staticmethod
    def _casa(regra: dict, cat: str, desc: str) -> str | None:
        if "categorias" in regra and cat not in regra["categorias"]:
            return None
        for ex in regra.get("exceto", []):
            if re.search(r"\b" + ex, desc, re.I):
                return None
        if "palavras" not in regra:
            return f"categoria {cat}"
        for p in regra["palavras"]:
            m = re.search(r"\b" + p, desc, re.I)
            if m:
                return m.group(0).lower()
        return None

    def marcar(self, cat: str, desc: str, codigo: str) -> dict:
        out = {"tipo": [], "impacto": None, "local": [], "equipamento": []}
        # tipo (acumula)
        for r in self.cfg["tipo"]["regras"]:
            g = self._casa(r, cat, desc)
            if g:
                out["tipo"].append((r["classe"], g))
        if not out["tipo"] and CATEGORIAS.get(cat) is None:  # sem tipo padrão (ou fora do recorte)
            out["tipo"].append((self.cfg["tipo"]["padrao"], "(padrão)"))
        # impacto (primeira vence)
        casados = []
        for r in self.cfg["impacto"]["regras"]:
            g = self._casa(r, cat, desc)
            if g:
                casados.append((r["valor"], g))
        if casados:
            out["impacto"] = casados[0]
            if len({v for v, _ in casados}) > 1:
                self.conflitos.append(
                    f"`{codigo}` {desc[:70]} — impacto: " +
                    ", ".join(f"{v} ({g})" for v, g in casados) + f" → **{casados[0][0]}**")
        else:
            out["impacto"] = (self.cfg["impacto"]["padrao"], "(padrão)")
        # local e equipamento (acumulam)
        for eixo in ("local", "equipamento"):
            vistos = set()
            for r in self.cfg[eixo]:
                g = self._casa(r, cat, desc)
                if g and r["valor"] not in vistos:
                    vistos.add(r["valor"])
                    out[eixo].append((r["valor"], g))
        for c, _ in out["tipo"]:
            self.uso[("tipo", c)] += 1
        self.uso[("impacto", out["impacto"][0])] += 1
        for eixo in ("local", "equipamento"):
            for v, _ in out[eixo]:
                self.uso[(eixo, v)] += 1
            if not out[eixo]:
                self.uso[(eixo, "(nenhum)")] += 1
        return out


# ---------------------------------------------------------------------------
# 4. Perfil completo
# ---------------------------------------------------------------------------
CATALOGO_EXTRA = {
    "NivelImpacto": [{"id": "imp_moderado", "nome": "Moderado", "ordem": 2}],
    "Equipamento": [
        {"id": "eqp_esteira", "nome": "Esteira"},
        {"id": "eqp_corda", "nome": "Corda"},
        {"id": "eqp_esqui", "nome": "Esqui"},
    ],
}

# Atividades "populares" de onde saem os históricos sintéticos (para que a similaridade
# tenha sobreposição suficiente com ~30 usuários).
POPULARES = [
    "12020", "12150", "17160", "17200", "17082", "01010", "01200", "18240", "18310", "18355",
    "18368", "02054", "02040", "02175", "02150", "02105", "02101", "02048", "02071", "02005",
    "02310", "02022", "02056", "02210", "15610", "15055", "15675", "15720", "03042", "15670",
    "15430", "15110",
]

NOMES_SINTETICOS = [
    "Aline", "Bernardo", "Camila", "Diego", "Eduarda", "Fábio", "Gabriela", "Heitor", "Isabela",
    "João", "Karina", "Lucas", "Marina", "Nicolas", "Olívia", "Paulo", "Quitéria", "Rafael",
    "Sofia", "Tiago", "Úrsula", "Vinícius", "Wanda", "Xavier", "Yasmin", "Zeca", "Beatriz",
    "Caio", "Débora", "Enzo",
]
OBJETIVOS = ["obj_perder_peso", "obj_ganhar_forca", "obj_melhorar_flexibilidade",
             "obj_reduzir_estresse", "obj_melhorar_condicionamento"]


def ler_compendium(categorias: list[str] | None):
    with open(FONTES / "compendium_2024_adulto.csv", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    if categorias is not None:
        linhas = [r for r in linhas if r["categoria"] in categorias]
    return linhas


def atividade_compendium(r: dict, marc: dict) -> tuple[dict, list[dict]]:
    aid = "atv_" + r["codigo"]
    grupo_txt = r["descricao"].split(",")[0].strip()
    no = {
        "id": aid,
        "nome": r["descricao"],
        "fonte": "compendium",
        "codigo": r["codigo"],
        "met": float(r["met"]),
        "metEstimado": r["met_estimado"] == "true",
        "descricao": r["descricao"],
        "categoria": r["categoria"],
        "grupo": grupo_txt.lower(),
        "grupoNome": grupo_txt,
    }
    arestas = [{"tipo": "INSTANCIA_DE", "de": aid, "para": id_categoria(r["categoria"]),
                "props": {"origem": "compendium", "fonte": "Compendium 2024"}}]
    m = lambda g: {"origem": "marcacao", "gatilho": g}  # noqa: E731
    for c, g in marc["tipo"]:
        arestas.append({"tipo": "INSTANCIA_DE", "de": aid, "para": c, "props": m(g)})
    v, g = marc["impacto"]
    arestas.append({"tipo": "TEM_IMPACTO", "de": aid, "para": v, "props": m(g)})
    for v, g in marc["local"]:
        arestas.append({"tipo": "REALIZADA_EM", "de": aid, "para": v, "props": m(g)})
    for v, g in marc["equipamento"]:
        arestas.append({"tipo": "EXIGE_EQUIPAMENTO", "de": aid, "para": v, "props": m(g)})
    return no, arestas


def _aprox_compativel(info: dict, objetivos, restricoes, nivel_ordem) -> bool:
    """Aproximação, só para sortear históricos plausíveis (o motor decide de verdade)."""
    met, tipos, imp, cat = info["met"], info["tipos"], info["impacto"], info["categoria"]
    atende = {
        "obj_perder_peso": met >= 3,
        "obj_melhorar_condicionamento": met >= 3 and bool(tipos & {"cls_aerobica", "cls_esportiva"}),
        "obj_ganhar_forca": "cls_forca" in tipos,
        "obj_melhorar_flexibilidade": "cls_flexibilidade" in tipos,
        "obj_reduzir_estresse": "cls_flexibilidade" in tipos or cat == "Walking",
    }
    if not any(atende[o] for o in objetivos):
        return False
    if "res_lesao_joelho" in restricoes and imp == "imp_alto":
        return False
    if "res_hipertensao" in restricoes and met >= 9:
        return False
    limite = {1: 6, 2: 9, 3: 1000}[nivel_ordem]
    return met < limite


def usuarios_sinteticos(n: int, atividades_info: dict, semente: int = 42, prefixo: str = "usr_sint_"):
    rnd = random.Random(semente)
    nos, arestas = [], []
    pool = [c for c in POPULARES if "atv_" + c in atividades_info] or list(atividades_info)[:40]
    niveis = [("niv_iniciante", 1), ("niv_intermediario", 2), ("niv_avancado", 3)]
    for i in range(n):
        uid = f"{prefixo}{i + 1:04d}"
        nome = NOMES_SINTETICOS[i % len(NOMES_SINTETICOS)] + (f" {i // len(NOMES_SINTETICOS) + 1}" if i >= len(NOMES_SINTETICOS) else "")
        nivel, ordem = rnd.choice(niveis)
        objs = rnd.sample(OBJETIVOS, rnd.choice([1, 2]))
        restr = [r for r, p in (("res_lesao_joelho", 0.15), ("res_hipertensao", 0.1)) if rnd.random() < p]
        local = rnd.choice(["loc_parque", "loc_academia", "loc_piscina", "loc_casa"])
        equips = rnd.sample(["eqp_tenis_corrida", "eqp_bicicleta", "eqp_tapete", "eqp_halteres",
                             "eqp_esteira", "eqp_corda"], rnd.choice([0, 1, 2, 3]))
        nos.append({"id": uid, "nome": nome, "idade": rnd.randint(18, 80), "fonte": "ficticio", "temporario": False})
        arestas.append({"tipo": "TEM_NIVEL", "de": uid, "para": nivel})
        arestas += [{"tipo": "TEM_OBJETIVO", "de": uid, "para": o} for o in objs]
        arestas += [{"tipo": "TEM_RESTRICAO", "de": uid, "para": r} for r in restr]
        arestas.append({"tipo": "PREFERE_LOCAL", "de": uid, "para": local})
        arestas += [{"tipo": "POSSUI_EQUIPAMENTO", "de": uid, "para": e} for e in equips]
        compat = [c for c in pool if _aprox_compativel(atividades_info["atv_" + c], objs, restr, ordem)]
        if len(compat) < 3:
            compat = [c for c in pool if _aprox_compativel(atividades_info["atv_" + c], OBJETIVOS, restr, ordem)]
        k = min(len(compat), rnd.randint(3, 8))
        for c in rnd.sample(compat, k):
            arestas.append({"tipo": "PRATICA", "de": uid, "para": "atv_" + c, "props": {"fonte": "ficticio"}})
    return nos, arestas


def montar_completo(q5, categorias: list[str] | None, n_sinteticos: int = 30, semente: int = 42,
                    marcacao: dict | None = None):
    marcacao = marcacao or yaml.safe_load((SEED / "marcacao.yaml").read_text(encoding="utf-8"))
    marcador = Marcador(marcacao)
    nos: dict[str, list] = {}
    # catálogo: o mesmo da Q5 (objetivos, níveis, impactos, locais, equipamentos, restrições) + extras
    for rot in ("Objetivo", "NivelCondicionamento", "NivelImpacto", "Local", "Equipamento", "Restricao"):
        nos[rot] = [dict(n) for n in q5["nos"][rot]] + CATALOGO_EXTRA.get(rot, [])
        nos[rot].sort(key=lambda n: (n.get("ordem", 0), n["id"]))
    arestas = [a for a in q5["arestas"] if a["de"].startswith(("loc_", "res_"))]  # tipos de local e restrição

    linhas = ler_compendium(categorias)
    nos["Atividade"] = []
    info = {}
    for r in linhas:
        marc = marcador.marcar(r["categoria"], r["descricao"], r["codigo"])
        no, ars = atividade_compendium(r, marc)
        nos["Atividade"].append(no)
        arestas += ars
        tipos = {c for c, _ in marc["tipo"]}
        if CATEGORIAS.get(r["categoria"]):
            tipos.add(CATEGORIAS[r["categoria"]])
        info[no["id"]] = {"met": no["met"], "tipos": tipos, "impacto": marc["impacto"][0], "categoria": r["categoria"]}

    # Ana, Bruno e Carla com os mesmos dados da Q5 + histórico ilustrativo pelo mapeamento
    mapa = json.loads((FONTES / "mapeamento_q5_compendium.json").read_text(encoding="utf-8"))
    cod = {k: "atv_" + v["codigo"] for k, v in mapa["atividades"].items()}
    nos["Usuario"] = [dict(u) for u in q5["nos"]["Usuario"]]
    arestas += [a for a in q5["arestas"] if a["de"].startswith("usr_")]
    for nome, praticas in mapa["historico_ilustrativo"].items():
        for p in praticas:
            if cod[p] in info:
                arestas.append({"tipo": "PRATICA", "de": "usr_" + snake(nome), "para": cod[p],
                                "props": {"fonte": "ilustrativa", "via": f"mapeamento Q5 {p} → {cod[p]}"}})
    # COMBINA_COM da Q5 levado ao Compendium
    for a in q5["arestas"]:
        if a["tipo"] == "COMBINA_COM":
            de = cod[next(k for k in cod if a["de"] == "atv_q5_" + snake(k))]
            para = cod[next(k for k in cod if a["para"] == "atv_q5_" + snake(k))]
            if de in info and para in info:
                arestas.append({"tipo": "COMBINA_COM", "de": de, "para": para,
                                "props": {"fonte": "Q5", "via": "mapeamento Q5 → Compendium"}})
    sint_nos, sint_ar = usuarios_sinteticos(n_sinteticos, info, semente)
    nos["Usuario"] += sint_nos
    arestas += sint_ar
    return {"nos": nos, "arestas": arestas}, marcador, linhas


def relatorio_cobertura(marcador: Marcador, linhas: list[dict], nos_atv: list[dict], arestas: list[dict]) -> str:
    n = len(linhas)
    por_atv = defaultdict(lambda: defaultdict(list))
    for a in arestas:
        if a["de"].startswith("atv_") and a.get("props", {}).get("origem") == "marcacao":
            por_atv[a["de"]][a["tipo"]].append(a["para"])
    sem_tipo = [x for x in nos_atv
                if CATEGORIAS.get(x["categoria"]) is None and not por_atv[x["id"]]["INSTANCIA_DE"]]
    linhas_md = [
        "# Cobertura da marcação por palavra-chave",
        "",
        "Gerado por `scripts/gerar_seed.py` a partir de `seed/marcacao.yaml`. Não editar à mão.",
        "",
        f"Atividades no recorte: **{n}** ({len({x['grupo'] for x in nos_atv})} grupos).",
        "",
        "## Contagem por marcação",
        "",
        "| Eixo | Valor | Atividades |",
        "| --- | --- | --- |",
    ]
    for (eixo, valor), c in sorted(marcador.uso.items()):
        linhas_md.append(f"| {eixo} | {valor} | {c} |")
    linhas_md += ["", "## Tipo", "",
                  "Categorias com tipo padrão (via `SUBCLASSE_DE` na taxonomia): " +
                  ", ".join(f"{k} → {v}" for k, v in CATEGORIAS.items() if v) + ".",
                  f"Conditioning Exercise recebe o tipo pela marcação (padrão `{marcador.cfg['tipo']['padrao']}`).",
                  "", f"Atividades sem tipo: **{len(sem_tipo)}**."]
    for x in sem_tipo:
        linhas_md.append(f"- `{x['codigo']}` {x['descricao']}")
    linhas_md += ["", "## Conflitos de impacto (primeira regra vence)", ""]
    linhas_md += [f"- {c}" for c in marcador.conflitos] or ["Nenhum."]
    sem_local = sum(1 for x in nos_atv if not por_atv[x["id"]]["REALIZADA_EM"])
    sem_eq = sum(1 for x in nos_atv if not por_atv[x["id"]]["EXIGE_EQUIPAMENTO"])
    linhas_md += ["", "## Sem marcação", "",
                  f"- Sem local: {sem_local} (não pontuam local preferido).",
                  f"- Sem equipamento: {sem_eq} (não sofrem penalidade de equipamento).",
                  "- Sem impacto: 0 (padrão `imp_moderado`).", ""]
    return "\n".join(linhas_md)


def _limpar_classe(c: dict) -> dict:
    return {k: v for k, v in c.items() if not k.endswith("_owl")}


def gerar(saida: Path = SEED) -> dict:
    q5 = ler_owl_q5(Q5 / "atividades_declarado.owl")
    tax = montar_taxonomia(q5)
    tax["classes"] = [_limpar_classe(c) for c in tax["classes"]]
    marcacao = yaml.safe_load((SEED / "marcacao.yaml").read_text(encoding="utf-8"))
    q5_base = {
        "perfil": "q5",
        "descricao": "Gerado de q5/atividades_declarado.owl — apenas fatos declarados (0 atividadeCandidata).",
        "nos": q5["nos"],
        "arestas": q5["arestas"],
    }
    completo, marcador, linhas = montar_completo(q5, marcacao["recorte"]["categorias"], marcacao=marcacao)
    completo = {"perfil": "completo",
                "descricao": "Recorte do 2024 Adult Compendium (8 categorias de exercício e lazer) + "
                             "Ana, Bruno, Carla + 30 usuários sintéticos (semente 42).",
                **completo}
    (saida / "taxonomia.json").write_text(json.dumps(tax, ensure_ascii=False, indent=1), encoding="utf-8")
    (saida / "q5_base.json").write_text(json.dumps(q5_base, ensure_ascii=False, indent=1), encoding="utf-8")
    (saida / "completo.json").write_text(json.dumps(completo, ensure_ascii=False, indent=1), encoding="utf-8")
    (saida / "cobertura.md").write_text(
        relatorio_cobertura(marcador, linhas, completo["nos"]["Atividade"], completo["arestas"]), encoding="utf-8")
    return {"taxonomia": tax, "q5": q5_base, "completo": completo}


if __name__ == "__main__":
    r = gerar()
    for nome, d in (("q5_base", r["q5"]), ("completo", r["completo"])):
        cont = {k: len(v) for k, v in d["nos"].items()}
        print(f"{nome}: {cont}, arestas={len(d['arestas'])}")
    print(f"taxonomia: {len(r['taxonomia']['classes'])} classes")
