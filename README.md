# Recomendação de atividades físicas com grafo de conhecimento

Mini-projeto de IA (PPGI 2026.2, Prof. Evandro Costa). Sistema de recomendação de atividades físicas baseado em
um **grafo de conhecimento no Neo4j**, com um **motor de inferência por regras Cypher** e uma interface que mostra a
recomendação e **como ela foi obtida**: regras disparadas, fatos inferidos, caminho percorrido no grafo e consultas
executadas.

É a conversão da Questão 5 da Lista 2 (ontologia OWL 2 + HermiT) para grafo, ampliada com dados reais do
**2024 Adult Compendium of Physical Activities** e regras gerais apoiadas nas **diretrizes da OMS de 2020**.
O plano completo está em [`Plano de execução — …md`](Plano%20de%20execução%20—%20Mini-projeto%20IA%20Recomendação%20baseada%20em%20Grafo%20de%20Conheciment.md).

## Como rodar

Requisitos: Docker com Compose v2.

```bash
git clone <este repositório> && cd activity-kg-recommender
```

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

Abra http://localhost:3000. Na primeira subida a API carrega o perfil `completo` e roda o motor (alguns segundos).

| Serviço | Endereço | Para quê |
| --- | --- | --- |
| Interface | http://localhost:3000 | Teste e demonstração |
| API (Swagger) | http://localhost:8000/docs | Todas as rotas documentadas |
| Neo4j Browser | http://localhost:7474 (usuário `neo4j`, senha do `.env`) | Explorar o grafo e rodar Cypher à mão |

Se a porta 3000 estiver ocupada, troque `WEB_PORT` no `.env`. As portas são publicadas só em `127.0.0.1`
(a API não tem autenticação, que está fora do escopo).

## Roteiro de demonstração

1. **Perfil q5.** No topo, clique em *Q5 (10 atividades)*. A base é recarregada a partir de
   `q5/atividades_declarado.owl` (só fatos declarados) e o motor roda. O modo Q5 liga sozinho.
2. **Comparar com a Q5.** Aba *Comparar com Q5*: Ana, Bruno e Carla recebem exatamente as recomendações da Q5
   (E1), e as 59 inferências do HermiT são as mesmas do motor (E2).
3. **Corrida vetada.** Com a Ana selecionada, veja em *Descartadas*: “contraindicada para Lesão no joelho, R3 via
   AtividadeAltoImpacto”. Clique nela: o grafo destaca o caminho Corrida → `INSTANCIA_DE` (R1) →
   AtividadeAltoImpacto → `CONTRAINDICADA_PARA` → Lesão no joelho ← Ana.
4. **Raciocínio.** Aba *Raciocínio*: o trace mostra iteração × regra, os fatos criados e o tempo; a lista de fatos
   inferidos traz a regra, a iteração e o `via` de cada um.
5. **Perfil completo.** Clique em *Completo (Compendium)*. A mesma Ana agora recebe atividades reais do Compendium,
   com código, MET, intensidade (R1) e plano semanal da OMS (moderada 150–300 min, vigorosa 75–150 min).
6. **Mudar o perfil na hora.** Tire a *Lesão no joelho* e suba o nível para *Avançado*: o perfil vira um usuário
   temporário, o motor roda só para ele e o ranking muda (aparecem as vigorosas e as de alto impacto).
7. **Similares.** A lista *Similares* mostra atividades praticadas por usuários com Jaccard ≥ 0,2 (regra R6), com
   o caminho `Usuario → SIMILAR_A → Usuario → PRATICA → Atividade`.
8. **Inconsistência.** Aba *Base* → *Injetar inconsistência*: a atividade de teste com impacto Baixo e Alto entra no
   grafo e as verificações V1 (funcional) e V3 (disjunção) apontam o erro. *Remover inconsistência* limpa.
9. **Consultas.** Aba *Consultas*: cada Cypher executado na requisição, com parâmetros, linhas e tempo. O botão copia
   a consulta com `:params` para colar no Neo4j Browser.

## Arquitetura

```
web (React + Vite + Cytoscape.js, nginx :3000) ──/api──▶ api (FastAPI :8000) ──Bolt──▶ neo4j (5.26 + APOC)
```

A interface fala só com a API. A API é a única que acessa o Neo4j: carrega o seed, executa as regras, roda as
verificações e monta as recomendações com o trace.

```
q5/                       linha de base (somente leitura): atividades_declarado.owl, atividades.owl (HermiT)
seed/fontes/              compendium_2024_adulto.csv, mapeamento_q5_compendium.json
seed/marcacao.yaml        palavras-chave → tipo, impacto, local, equipamento (com precedência)
seed/*.json, cobertura.md gerados por scripts/gerar_seed.py (não editar à mão)
scripts/                  gerar_seed.py, extrair_compendium.py, exportar_grafo.sh, restaurar_grafo.sh
api/app/                  db, seed, motor, consistencia, recomendador, comparacao, main (rotas)
api/regras/               R1…R6, um arquivo .cypher por regra
api/consultas/            recomendar, descartadas, similares, caminho
api/tests/                pytest contra o Neo4j real
web/src/                  interface
experimentos/             rodar_experimentos.py (E1–E7) e resultados/
export/                   grafo.dump e grafo.cypher
```

## Modelo do grafo

- **Nós**: `Usuario`, `Atividade`, `Classe`, `Objetivo`, `NivelCondicionamento`, `NivelImpacto`, `Local`,
  `Equipamento`, `Restricao` (constraint de unicidade de `id` em cada um).
- **Classes** como nós `:Classe` ligados por `SUBCLASSE_DE`. As classes definidas (`definida: true`) guardam a
  própria definição (`defTipo` = `temValor`, `algumValorDe`, `faixaMet` ou `algumaClasseEMet`), e a mesma regra R1
  serve aos dois perfis.
- **Conhecimento de classe** como arestas da classe (`ATENDE_OBJETIVO`, `CONTRAINDICADA_PARA`, `NIVEL_MINIMO`),
  cada uma com `fonte` (Q5, OMS 2020, modelagem, ilustrativa).
- **Arestas inferidas** levam `inferido: true`, `regra`, `iteracao`, `via` e, quando houver, `fonte`. As marcadas
  por palavra-chave levam `origem: "marcacao"` e o `gatilho`.

Para ver o esquema: `CALL db.schema.visualization()` no Neo4j Browser.

## Motor de inferência

Seis regras Cypher em ordem fixa, repetidas até uma iteração não criar fato novo (ponto fixo, limite de 10):

| Regra | O que deduz | Equivalente na Q5 |
| --- | --- | --- |
| R1 Classes definidas | `INSTANCIA_DE` em classes definidas (intensidade pelo MET, Cardio, impacto, aquática, para iniciante, usuário iniciante, com restrição articular) | `equivalent_to` |
| R2 Herança | instância de C e C ⊑ D ⇒ instância de D | hierarquia |
| R3 Conhecimento de classe | indivíduos herdam objetivos, contraindicações e nível mínimo (funcional: o de maior ordem) | `is_a.append(...)` |
| R4 Simetria | `COMBINA_COM` nos dois sentidos | `SymmetricProperty` |
| R5 Cadeia | `CANDIDATA` quando a atividade atende um objetivo do usuário | `PropertyChain` |
| R6 Similaridade | `SIMILAR_A {jaccard}` pelo histórico `PRATICA` (limiar 0,2) | não existe |

Verificações de consistência (aba *Base*, `GET /consistencia`): V1 funcional, V2 unicidade (constraint),
V3 disjunção, V4 domínio e imagem, V5 completude.

## API

| Método e rota | Função |
| --- | --- |
| `GET /saude` | Estado da API e do Neo4j |
| `GET /catalogo` | Objetivos, níveis, restrições, locais, equipamentos, categorias |
| `GET /usuarios` | Usuários cadastrados, com o perfil de cada um |
| `GET /atividades?busca=` | Busca de atividades (para montar o histórico) |
| `POST /recomendar` | Perfil ou id + pesos + filtros → recomendadas, descartadas, similares, caminhos, subgrafo, consultas |
| `GET /subgrafo?usuario=` | Nós e arestas percorridos, no formato do Cytoscape |
| `POST /motor/executar` | Roda R1–R6 até o ponto fixo e devolve o trace |
| `GET /motor/trace` · `GET /motor/regras` · `GET /motor/fatos` | Último trace, regras, fatos inferidos |
| `GET /consistencia` | V1–V5 |
| `POST /seed/reset?perfil=q5\|completo` | Recarrega a base |
| `POST` / `DELETE /teste/inconsistencia` | Insere / remove a atividade com impacto Baixo e Alto |
| `GET /estatisticas` | Contagens declaradas × marcadas × inferidas |
| `GET /comparar/q5` | E1 (e E2 no perfil q5) ao vivo |

## Dados e seed

```bash
uv run scripts/gerar_seed.py
```

Regera `seed/taxonomia.json`, `seed/q5_base.json`, `seed/completo.json` e `seed/cobertura.md` a partir de
`q5/atividades_declarado.owl`, do CSV do Compendium, do mapeamento Q5 → Compendium e de `seed/marcacao.yaml`.
O seed tem só fatos declarados.

- Perfil `q5`: 10 atividades, 3 usuários (Ana, Bruno, Carla), taxonomia da Q5.
- Perfil `completo`: 612 atividades do Compendium (8 categorias de exercício e lazer; 48 leves, 198 moderadas,
  366 vigorosas, 248 grupos), Ana, Bruno e Carla com histórico ilustrativo e 30 usuários sintéticos (semente 42).

Usuários sintéticos são fictícios (`fonte: "ficticio"`). Contraindicações sem fonte clínica levam
`fonte: "ilustrativa"`. Os valores de MET do Compendium nunca são alterados.

`scripts/extrair_compendium.py` regera o CSV a partir do PDF oficial (o PDF não acompanha o repositório):

```bash
uv run scripts/extrair_compendium.py caminho/1_2024-adult-compendium_1_2024.pdf --comparar
```

## Testes

Os testes rodam contra o Neo4j do compose e, ao terminar, deixam a base de volta no perfil `completo`.

```bash
docker compose exec api pytest -q
```

Incluem a reprodução exata da Q5 (`test_modo_q5.py`), os critérios de aceitação do motor nos dois perfis e a
equivalência com o HermiT (`test_motor.py`), V1–V5 (`test_consistencia.py`), o perfil completo
(`test_recomendador_completo.py`) e todas as rotas (`test_api.py`).

## Experimentos E1–E7

O serviço `experimentos` tem Python, Java e Owlready2 (HermiT), para rodar os dois lados com os mesmos dados:

```bash
docker compose --profile experimentos run --rm experimentos
```

Para rodar só alguns, ou o E6 sem 3.000 usuários:

```bash
docker compose --profile experimentos run --rm experimentos --so E1,E2 --rapido
```

Resultados em [`experimentos/resultados/`](experimentos/resultados/README.md) (JSON + tabela Markdown):
E1 mesmas recomendações, E2 mesmas inferências, E3 atividade nova, E4 inconsistência, E5 ausência de informação
(mundo aberto × fechado), E6 escala, E7 dados da Q5 × dados reais.

## Export do grafo

```bash
scripts/exportar_grafo.sh
```

Gera `export/grafo.cypher` (`apoc.export.cypher.all`) e `export/grafo.dump` (`neo4j-admin database dump`),
com a base atual e todas as inferências. Para restaurar:

```bash
scripts/restaurar_grafo.sh
```

Ou, a partir do Cypher:

```bash
scripts/restaurar_grafo.sh cypher
```

Os dois modos substituem a base atual (o modo `cypher` também apaga constraints e índices antes de recriá-los). Os
arquivos versionados em `export/` são o perfil `completo` com o motor executado: 698 nós, 19.631 arestas, das quais
17.073 inferidas. Os dois caminhos de restauração foram conferidos contra essa base (mesmas contagens por rótulo e tipo
de aresta, mesmas constraints e a mesma recomendação para a Ana).

Depois do experimento de escala (E6), recrie o volume antes de exportar (`docker compose down -v && docker compose up -d`): o dump carrega o espaço que as milhões de arestas
apagadas deixaram no armazenamento (409 MB contra 1,4 MB).

## Fontes

- Herrmann SD et al. *2024 Adult Compendium of Physical Activities: a third update of the energy costs of human
  activities.* J Sport Health Sci. 2024;13(1):6–12. [pacompendium.com](https://pacompendium.com/adult-compendium/)
- Bull FC et al. *World Health Organization 2020 guidelines on physical activity and sedentary behaviour.*
  Br J Sports Med. 2020;54(24):1451–1462. [PMC7719906](https://pmc.ncbi.nlm.nih.gov/articles/PMC7719906/)
