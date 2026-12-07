# Plano de execução — Mini-projeto IA: Recomendação baseada em Grafo de Conhecimento

Dec 7, 2026 · @Luiz Filipe

## Objetivo e escopo

O projeto é um sistema de recomendação de atividades físicas baseado em **Grafo de Conhecimento (KG)** no **Neo4j**. É a conversão da Questão 5 da Lista 2 (ontologia OWL 2 + HermiT) para grafo, ampliada com dados reais do **2024 Adult Compendium of Physical Activities** e regras gerais apoiadas nas **diretrizes da OMS de 2020**. Tudo sobe com `docker compose up` e tem uma interface que mostra a recomendação e **como ela foi obtida**: regras disparadas, fatos inferidos, caminho percorrido no grafo e consultas executadas.

Requisitos do enunciado (Prof. Evandro Costa, PPGI 2026.2):

1. **Modelagem do Grafo de Conhecimento.**
2. **Base de conhecimento** que represente o domínio, permita consultas e faça inferências automáticas por um motor de raciocínio.
3. **Sistema de recomendação** que receba dados do usuário, consulte o KG, gere recomendações justificadas e exiba os elementos usados na decisão.
4. **Inferência e raciocínio** com um mecanismo adequado ao propósito.

O Neo4j não tem raciocinador OWL embutido; neste projeto, o "reasoner" é o **motor de inferência por regras Cypher** descrito adiante.

**Dentro do escopo:** KG no Neo4j, geração do seed a partir das fontes, motor de inferência, verificações de consistência, recomendador com justificativa, interface de teste, API, experimentos de comparação com a Q5 e export do grafo.

**Fora do escopo:** autenticação, deploy em nuvem, uso de LLM dentro do sistema, Compendium para idosos e cadeirantes.

## Insumos do projeto

O projeto parte de três insumos: a Q5 (linha de base e cenário de comparação), o Compendium 2024 (dados reais das atividades) e as diretrizes da OMS de 2020 (conhecimento geral com fonte). Todos ficam no repositório, exceto a OMS, que entra como citação nas regras.

| Insumo | Arquivo no repositório | O que fornece | Uso no projeto |
| --- | --- | --- | --- |
| Notebook da Q5 | `q5/Q05_Ontologia_Recomendacao.ipynb` | Ontologia em Owlready2, recomendador, resultados | Referência do comportamento esperado |
| Ontologia declarada | `q5/atividades_declarado.owl` | Só fatos declarados (0 `atividadeCandidata`) | Fonte de `seed/q5_base.json` |
| Ontologia inferida | `q5/atividades.owl` | Fatos + inferências do HermiT (25 `atividadeCandidata`, 2 contraindicações) | Gabarito do experimento E2 |
| Compendium 2024 | `seed/fontes/compendium_2024_adulto.csv` | 1.111 atividades: categoria, código, MET, MET estimado, descrição | Atividades do perfil `completo` |
| Extração do Compendium | `scripts/extrair_compendium.py` | Regera o CSV a partir do PDF oficial | Reprodutibilidade |
| Diretrizes OMS 2020 | Citação nas regras | Adultos: 150–300 min/semana de atividade moderada ou 75–150 min de vigorosa; recomendações gerais para condições crônicas, não específicas por doença | Regras de intensidade e plano semanal |

**Sobre o CSV do Compendium.** 22 categorias e 1.111 atividades, todas as linhas do PDF publicado em pacompendium.com. O artigo cita 1.114; os códigos 11200 e 17120 aparecem só como "formerly code" dentro de descrições. 200 atividades têm MET estimado (código em vermelho no PDF), marcado na coluna `met_estimado`. Condições de uso: não alterar valores de MET e citar a fonte (Herrmann et al., 2024).

**Resultados de referência da Q5**, que o perfil `q5` tem de reproduzir:

| Usuário | Perfil | Recomendações (pontos) |
| --- | --- | --- |
| Ana, 52 | Iniciante, lesão no joelho, perder peso + reduzir estresse, prefere parque | Caminhada (5), Natação (4), Yoga (3) |
| Bruno, 28 | Avançado, força + condicionamento, prefere academia | Crossfit (5), Musculação (3), Pilates (3) |
| Carla, 35 | Intermediária, condicionamento + flexibilidade, prefere piscina | Hidroginástica (3), Natação (3), Alongamento (2) |

Consulta "baixo impacto que reduz estresse": Caminhada, Hidroginástica, Natação, Yoga. Atividade com impacto Baixo e Alto ao mesmo tempo: inconsistente.

Elementos da Q5 sem uso na recomendação, que o KG passa a usar: `Hipertensao`, `praticaAtividade`, `combinaCom`, custo, duração, `AtividadeAquatica`, `AtividadeParaIniciante`, `UsuarioIniciante`. O filtro de nível da Q5 é um dicionário Python (`NIVEL`); no KG vira a propriedade `ordem` do nó de nível.

## Decisões técnicas

O sistema roda em três containers (Neo4j, API, interface web), sobe com `docker compose up --build` e usa o Neo4j como único banco.

| Tema | Escolha | Motivo |
| --- | --- | --- |
| Banco de conhecimento | Neo4j 5.26 LTS Community, imagem oficial, com APOC | Citado no enunciado; versão LTS estável; APOC permite exportar o grafo em Cypher |
| Linguagem de consulta | Cypher | Linguagem nativa do Neo4j; consultas por padrão de caminho |
| Motor de inferência | Regras Cypher em arquivos `.cypher`, executadas pela API até não gerarem fato novo (ponto fixo) | O Neo4j não tem reasoner; regras explícitas e versionadas tornam cada inferência rastreável |
| Backend | Python 3.12, FastAPI, driver oficial `neo4j` | Mesma linguagem da Q5; API documentada automaticamente em `/docs` (Swagger) |
| Frontend | React + Vite + TypeScript, grafo com Cytoscape.js, servido por nginx | Controle total sobre a visualização do grafo percorrido e do trace |
| Dados | Fontes versionadas (`seed/fontes/`) + script `scripts/gerar_seed.py` que produz o seed em JSON; a API carrega o JSON na inicialização. Sem SQLite | O Neo4j já é o banco; o seed é reproduzível a partir das fontes |
| Marcação das atividades do Compendium | Regras por palavra-chave em `seed/marcacao.yaml`, aplicadas pelo gerador do seed, com relatório de cobertura | O Compendium não traz impacto, local, equipamento nem tipo; a marcação fica explícita e auditável |
| Recomendação por similaridade | Jaccard escrito em Cypher, sem plugin GDS | Sem dependência extra; o cálculo fica visível na própria consulta |
| Testes | pytest na API, incluindo a verificação de que o perfil `q5` reproduz os resultados da Q5 | Garante que a conversão está correta |
| Plugins fora do escopo | n10s (import de OWL) e GDS | O gerador lê o OWL em Python (rdflib); a similaridade é feita em Cypher |

## Arquitetura e estrutura do repositório

A interface fala só com a API; a API é a única que acessa o Neo4j, carrega o seed, executa as regras e monta as recomendações com seu trace.

| Serviço | Imagem / base | Porta | Papel |
| --- | --- | --- | --- |
| `neo4j` | `neo4j:5.26-community` + APOC | 7474 (Browser), 7687 (Bolt) | Guarda o grafo; Neo4j Browser para inspeção manual |
| `api` | `python:3.12-slim` + FastAPI | 8000 | Seed, motor de inferência, consistência, recomendação, trace |
| `web` | build Node + `nginx:alpine` | 3000 | Interface de teste e demonstração |

A API espera o Neo4j ficar saudável (`healthcheck` no compose), carrega o seed se o banco estiver vazio e executa o motor de inferência uma vez.

```
kg-recomendacao-atividades/
├── docker-compose.yml
├── .env.example              # senha do Neo4j, perfil do seed (q5 | completo)
├── README.md                 # como rodar + roteiro de demonstração
├── q5/                       # linha de base (somente leitura)
│   ├── Q05_Ontologia_Recomendacao.ipynb
│   ├── atividades_declarado.owl
│   └── atividades.owl
├── scripts/
│   ├── extrair_compendium.py # PDF → seed/fontes/compendium_2024_adulto.csv
│   └── gerar_seed.py         # fontes → seed/*.json + relatório de cobertura
├── seed/
│   ├── fontes/
│   │   ├── compendium_2024_adulto.csv
│   │   └── mapeamento_q5_compendium.json
│   ├── marcacao.yaml         # palavras-chave → tipo, impacto, local, equipamento
│   ├── taxonomia.json        # classes, hierarquia, conhecimento de classe, fontes
│   ├── q5_base.json          # gerado de q5/atividades_declarado.owl
│   ├── completo.json         # gerado: recorte do Compendium + usuários
│   └── cobertura.md          # gerado: quantas atividades receberam cada marcação
├── api/
│   ├── Dockerfile
│   ├── app/
│   │   ├── main.py           # rotas FastAPI
│   │   ├── db.py             # conexão e execução de Cypher com medição de tempo
│   │   ├── seed.py           # carga do JSON para o grafo
│   │   ├── motor.py          # regras até o ponto fixo + trace
│   │   ├── consistencia.py   # verificações V1–V5
│   │   └── recomendador.py   # filtros, pontuação, diversidade, similaridade, justificativa
│   ├── regras/               # um arquivo .cypher por regra
│   ├── consultas/            # recomendar.cypher, descartadas.cypher, caminho.cypher
│   └── tests/                # test_modo_q5.py, test_motor.py, test_consistencia.py
├── web/
│   ├── Dockerfile
│   └── src/                  # React + Cytoscape.js
├── experimentos/
│   ├── rodar_experimentos.py # E1–E7, salva JSON e tabelas Markdown
│   └── resultados/
└── export/                   # grafo.dump e grafo.cypher
```

Como rodar, do zero: `git clone`, `cp .env.example .env`, `docker compose up --build`, abrir `http://localhost:3000`.

## Modelo do grafo

O grafo guarda dois níveis de conhecimento: os **fatos sobre indivíduos** (Ana, "Jogging, general", Parque) e o **conhecimento sobre classes** ("toda atividade aeróbica moderada ou vigorosa melhora o condicionamento"), este como nós `:Classe` ligados por `SUBCLASSE_DE`. Uma atividade só precisa dizer seu MET, sua categoria e suas marcações; as regras classificam e ligam o resto, como o HermiT fazia na Q5.

**Nós**

| Rótulo | Propriedades | Exemplos |
| --- | --- | --- |
| `Usuario` | `id`, `nome`, `idade`, `temporario` (perfil montado na interface) | Ana, Bruno, Carla, usuários sintéticos |
| `Atividade` | `id`, `nome`, `fonte` (`q5` ou `compendium`), `codigo`, `met`, `metEstimado`, `descricao`, `grupo` (texto antes da primeira vírgula da descrição), `duracaoMin`, `custoMensal` | Corrida (Q5); 12020 "Jogging, general, self-selected pace", MET 7,5 |
| `Classe` | `id`, `nome`, `definida` (true se preenchida por regra), `fonte` (citação quando houver) | AtividadeAerobica, Running, AtividadeVigorosa |
| `Objetivo` | `id`, `nome` | PerderPeso, ReduzirEstresse |
| `NivelCondicionamento` | `id`, `nome`, `ordem` (1 a 3) | Iniciante, Intermediario, Avancado |
| `NivelImpacto` | `id`, `nome`, `ordem` (1 a 3) | Baixo, Moderado, Alto |
| `Local` | `id`, `nome`, `tipo` (aberto, fechado, aquático) | Parque, Academia, Piscina, Casa |
| `Equipamento` | `id`, `nome` | Bicicleta, Halteres, Tapete, Esteira |
| `Restricao` | `id`, `nome`, `tipo` (articular, cardíaca) | LesaoJoelho, Hipertensao |

**Classes**

| Grupo | Classes | Como o indivíduo entra |
| --- | --- | --- |
| Tipos | AtividadeAerobica, AtividadeForca, AtividadeFlexibilidade, AtividadeEsportiva | Declarado (Q5) ou pela marcação; categorias do Compendium têm tipo padrão via `SUBCLASSE_DE` |
| Categorias do Compendium | Bicycling, Conditioning Exercise, Dancing, Running, Sports, Walking, Water Activities, Winter Activities | Declarado pelo seed (coluna `categoria`) |
| Intensidade (definidas) | AtividadeLeve (MET < 3), AtividadeModerada (3 ≤ MET < 6), AtividadeVigorosa (MET ≥ 6), AtividadeMuitoVigorosa (MET ≥ 9, subclasse de Vigorosa) | Regra R1 sobre `met` |
| Outras definidas | AtividadeCardio (Aeróbica ou Esportiva com MET ≥ 3), AtividadeBaixoImpacto, AtividadeAltoImpacto, AtividadeAquatica, AtividadeParaIniciante, UsuarioIniciante, UsuarioComRestricaoArticular | Regra R1 |

**Arestas declaradas** (vêm do seed)

| Tipo | De → Para |
| --- | --- |
| `TEM_OBJETIVO`, `TEM_NIVEL`, `TEM_RESTRICAO`, `PREFERE_LOCAL`, `POSSUI_EQUIPAMENTO`, `PRATICA` | Usuario → Objetivo, Nivel, Restricao, Local, Equipamento, Atividade |
| `INSTANCIA_DE` | Atividade ou Usuario → Classe |
| `TEM_IMPACTO`, `NIVEL_MINIMO`, `REALIZADA_EM`, `EXIGE_EQUIPAMENTO`, `ATENDE_OBJETIVO`, `COMBINA_COM` | Atividade → NivelImpacto, Nivel, Local, Equipamento, Objetivo, Atividade |
| `SUBCLASSE_DE` | Classe → Classe |
| `ATENDE_OBJETIVO`, `CONTRAINDICADA_PARA`, `NIVEL_MINIMO` | Classe → Objetivo, Restricao, Nivel (conhecimento de classe) |

Nas atividades do Compendium, `TEM_IMPACTO`, `REALIZADA_EM`, `EXIGE_EQUIPAMENTO` e o tipo vêm da marcação por palavra-chave e levam `origem: "marcacao"` e a palavra que disparou (`gatilho`).

**Arestas inferidas** (criadas pelo motor): `INSTANCIA_DE`, `ATENDE_OBJETIVO`, `CONTRAINDICADA_PARA`, `NIVEL_MINIMO`, `COMBINA_COM`, `CANDIDATA` e `SIMILAR_A`. Toda aresta inferida leva `inferido: true`, `regra` (ex.: `"R3"`), `iteracao`, `via` (a classe ou o caminho que a justificou) e, quando houver, `fonte` (ex.: `"OMS 2020"`, `"ilustrativa"`).

**Mapeamento OWL (Q5) → grafo**

| Na Q5 | No grafo |
| --- | --- |
| Indivíduo | Nó |
| Classe primitiva e hierarquia | Nó `:Classe` + `SUBCLASSE_DE` |
| Classe definida (`equivalent_to`) | Nó `:Classe {definida:true}` + regra R1 que cria `INSTANCIA_DE` |
| Axioma de subclasse com restrição | Aresta da classe (`ATENDE_OBJETIVO`, `CONTRAINDICADA_PARA`, `NIVEL_MINIMO`) + regra R3 que propaga aos indivíduos |
| Propriedade de objeto | Aresta |
| Propriedade de dados | Propriedade do nó |
| Propriedade inversa (`objetivoAtendidoPor`) | Dispensável: o grafo é percorrido nos dois sentidos |
| Propriedade simétrica (`combinaCom`) | Regra R4 cria a aresta contrária |
| Cadeia de propriedades (`atividadeCandidata`) | Regra R5 cria `CANDIDATA` |
| Funcional, `AllDifferent`, `AllDisjoint` | Constraints do Neo4j + verificações V1–V5 |
| Dicionário `NIVEL` em Python | Propriedade `ordem` do nó de nível |

A figura do esquema sai de `CALL db.schema.visualization()` no Neo4j Browser.

## Dados e seed

O seed é gerado por `scripts/gerar_seed.py` a partir das fontes e tem dois perfis. O JSON contém **apenas fatos declarados**: nenhuma `CANDIDATA`, nenhuma classe definida preenchida, nenhuma intensidade. Isso é trabalho do motor.

| Perfil | Conteúdo | Uso |
| --- | --- | --- |
| `q5` | Taxonomia da Q5 + `q5_base.json` (lido de `atividades_declarado.owl`): 10 atividades, 4 locais, 4 equipamentos, 2 restrições, 5 objetivos, Ana, Bruno, Carla. Sem Compendium, sem regras novas | Testes de equivalência, E1, E2 |
| `completo` (padrão) | Taxonomia completa + recorte do Compendium + Ana, Bruno, Carla + cerca de 30 usuários sintéticos com histórico `PRATICA` | Demonstração, similaridade, E3–E7 |

O perfil é escolhido pela variável `SEED_PERFIL` ou por botão na interface. Recarregar apaga o grafo e recomeça do zero (`POST /seed/reset?perfil=`).

**Recorte do Compendium no perfil `completo`:** as 8 categorias de exercício e lazer, 612 das 1.111 atividades.

| Categoria | Atividades |
| --- | --- |
| Sports | 156 |
| Walking | 93 |
| Water Activities | 87 |
| Conditioning Exercise | 86 |
| Running | 66 |
| Winter Activities | 52 |
| Bicycling | 44 |
| Dancing | 28 |

No recorte, pelo MET: 48 leves, 198 moderadas, 366 vigorosas (181 com MET ≥ 9). As 612 atividades formam 248 grupos (texto antes da primeira vírgula, ex.: "Running", "Swimming laps"), usados para diversificar o ranking. Ficam fora categorias ocupacionais, domésticas e de inatividade.

**Marcação por palavra-chave** (`seed/marcacao.yaml`): o Compendium não informa tipo, impacto, local nem equipamento. O gerador aplica as regras abaixo sobre `categoria` e `descricao` e grava o resultado como fatos declarados, com `origem: "marcacao"` e o `gatilho`. A precedência fica no YAML, e `seed/cobertura.md` lista quantas atividades receberam cada marcação, as que ficaram sem e os conflitos.

| Marcação | Padrão | Palavras-chave (exemplos) |
| --- | --- | --- |
| Tipo | Running, Walking, Bicycling, Dancing, Water Activities, Winter Activities → Aeróbica; Sports → Esportiva | "resistance", "weight", "calisthenics", "kettle", "squat" → Força; "yoga", "pilates", "stretching", "tai chi" → Flexibilidade |
| Impacto | Moderado | Alto: "running", "jogging", "jump", "rope", "skipping", "trampoline", "high impact", "burpee". Baixo: categoria Water Activities ou Bicycling, "swimming", "aquatic", "elliptical", "rowing", "yoga", "pilates", "stretching", "walking" |
| Local | Nenhum (não pontua local) | "swimming", "aquatic", "water" → Piscina; "stationary", "treadmill", "ergometer", "class", "health club" → Academia; "hiking", "backpacking", "mountain", "cross country", "outdoor" → Parque; "home", "video" → Casa |
| Equipamento | Nenhum | "bicycl", "bike" → Bicicleta; "treadmill" → Esteira; "kettle", "weight", "resistance" → Halteres; "rope" → Corda; "yoga", "pilates", "mat" → Tapete; "ski" → Esqui |

**Mapeamento Q5 → Compendium** (`seed/fontes/mapeamento_q5_compendium.json`, proposta): liga as 10 atividades da Q5 às equivalentes no Compendium. Serve para dar histórico a Ana, Bruno e Carla no perfil `completo` e para o experimento E7.

| Q5 | Código | Descrição no Compendium | MET | Intensidade |
| --- | --- | --- | --- | --- |
| Corrida | 12020 | Jogging, general, self-selected pace | 7,5 | Vigorosa |
| Caminhada | 17160 | Walking for pleasure | 3,5 | Moderada |
| Ciclismo | 01010 | Bicycling, <10 mph, leisure | 4,0 | Moderada |
| Natação | 18240 | Swimming laps, freestyle, slow, recreational | 5,8 | Moderada |
| Hidroginástica | 18355 | Water aerobics, water calisthenics, general | 5,5 | Moderada |
| Musculação | 02054 | Resistance (weight) training, multiple exercises, 8-15 reps | 3,5 | Moderada |
| Crossfit | 02040 | Circuit training, including kettlebells, vigorous intensity | 7,5 | Vigorosa |
| Yoga | 02175 | Yoga, General | 2,3 | Leve |
| Pilates | 02105 | Pilates, general | 2,8 | Leve |
| Alongamento | 02101 | Stretching, mild | 2,3 | Leve |

**Usuários sintéticos:** cerca de 30, gerados com semente fixa. Têm idade de 18 a 80 anos, nível, 1 ou 2 objetivos, restrições com probabilidade baixa, local preferido, equipamentos e de 3 a 8 atividades em `PRATICA`, sorteadas entre as compatíveis com seus objetivos e restrições, para que a similaridade faça sentido.

**Regras do seed:**

- Ids estáveis e legíveis (`atv_12020`, `atv_q5_corrida`, `usr_ana`), com constraint de unicidade no Neo4j.
- Valores de MET do Compendium nunca são alterados.
- Usuários sintéticos e contraindicações sem fonte são marcados como fictícios ou ilustrativos nos próprios dados (`fonte`).

## Motor de inferência e consistência

O motor executa seis regras Cypher genéricas em ordem fixa, repetindo o ciclo até uma iteração não criar fato novo (ponto fixo, limite de 10 iterações). As regras são as mesmas nos dois perfis; o que muda é a taxonomia carregada. Cada execução grava um trace: iteração, regra, fatos criados e tempo em ms.

| Regra | O que deduz | Equivalente na Q5 |
| --- | --- | --- |
| R1 Classes definidas | `INSTANCIA_DE` nas classes definidas: intensidade pelo `met`, AtividadeCardio (Aeróbica ou Esportiva com MET ≥ 3), impacto, aquática, para iniciante, UsuarioIniciante, UsuarioComRestricaoArticular | Classes com `equivalent_to` |
| R2 Herança | Se x é instância de C e C é subclasse de D, x é instância de D | Hierarquia de classes |
| R3 Conhecimento de classe | Indivíduos herdam `ATENDE_OBJETIVO`, `CONTRAINDICADA_PARA` e `NIVEL_MINIMO` das suas classes. `NIVEL_MINIMO` é funcional: vale o declarado; se não houver, o de maior `ordem` entre os herdados | Axiomas `is_a.append(...)` |
| R4 Simetria | `COMBINA_COM` nos dois sentidos | `SymmetricProperty` |
| R5 Cadeia | `(Usuario)-[:CANDIDATA]->(Atividade)` quando a atividade atende algum objetivo do usuário | `PropertyChain` de `atividadeCandidata` |
| R6 Similaridade | `(Usuario)-[:SIMILAR_A {jaccard}]->(Usuario)` pelo histórico `PRATICA`, acima de um limiar configurável (padrão 0,2) | Não existe na Q5 |

O ponto fixo é necessário: por exemplo, R3 dá `NIVEL_MINIMO` Iniciante a uma atividade moderada, e só na iteração seguinte R1 a classifica como AtividadeParaIniciante.

**Conhecimento de classe da taxonomia completa** (`seed/taxonomia.json`; cada aresta leva `fonte`):

| Classe | Conhecimento | Fonte |
| --- | --- | --- |
| AtividadeCardio | Atende MelhorarCondicionamento | OMS 2020 (atividade aeróbica moderada ou vigorosa) |
| AtividadeModerada, AtividadeVigorosa | Atendem PerderPeso | Modelagem (gasto energético pelo MET) |
| AtividadeForca | Atende GanharForca | Q5 |
| AtividadeFlexibilidade | Atende MelhorarFlexibilidade e ReduzirEstresse | Q5 + modelagem |
| Walking | Atende ReduzirEstresse | Modelagem (equivale à Caminhada da Q5) |
| AtividadeLeve, AtividadeModerada | Nível mínimo Iniciante | Modelagem |
| AtividadeVigorosa | Nível mínimo Intermediario | Modelagem |
| AtividadeMuitoVigorosa | Nível mínimo Avancado; contraindicada para Hipertensao | Modelagem; contraindicação ilustrativa |
| AtividadeAltoImpacto | Contraindicada para LesaoJoelho | Q5 (ilustrativa) |

Exemplo, R1 para intensidade (cada regra fica no seu arquivo em `api/regras/`, com comentário de origem):

```cypher
// R1: classes definidas por MET (intensidade)
UNWIND [
  {classe:'cls_leve',        min:0.0, max:3.0},
  {classe:'cls_moderada',    min:3.0, max:6.0},
  {classe:'cls_vigorosa',    min:6.0, max:1000.0},
  {classe:'cls_muito_vigorosa', min:9.0, max:1000.0}
] AS def
MATCH (a:Atividade) WHERE a.met >= def.min AND a.met < def.max
MATCH (c:Classe {id: def.classe})
WHERE NOT (a)-[:INSTANCIA_DE]->(c)
MERGE (a)-[r:INSTANCIA_DE]->(c)
SET r.inferido = true, r.regra = 'R1', r.via = 'met=' + toString(a.met), r.iteracao = $iteracao
RETURN count(r) AS criados
```

**Critérios de aceitação:**

- Perfil `q5`: o motor reproduz as inferências do HermiT. São 25 arestas `CANDIDATA`; 8 atividades de baixo impacto e 2 de alto (Corrida, Crossfit); Natação e Hidroginástica aquáticas; Ana como UsuarioIniciante e UsuarioComRestricaoArticular; Corrida e Crossfit contraindicadas para LesaoJoelho; Alongamento atendendo MelhorarFlexibilidade. A comparação automática usa `q5/atividades.owl` como gabarito.
- Perfil `completo`: 612 atividades classificadas em exatamente uma faixa entre leve, moderada e vigorosa (48 / 198 / 366); a atividade 12020 fica Vigorosa, Cardio e AltoImpacto, contraindicada para LesaoJoelho e com nível mínimo Intermediario.

**Verificações de consistência**, executadas depois de cada carga e de cada rodada do motor:

| Id | Verificação | Equivalente na Q5 | Efeito |
| --- | --- | --- | --- |
| V1 | Propriedade funcional: atividade com mais de um `TEM_IMPACTO` ou mais de um `NIVEL_MINIMO` final; usuário com mais de um `TEM_NIVEL` | `FunctionalProperty` | Relatada |
| V2 | Unicidade de `id` por rótulo | `AllDifferent` | Bloqueia a escrita (constraint do Neo4j) |
| V3 | Disjunção: instância de duas classes disjuntas (baixo e alto impacto; leve e vigorosa; local aberto e fechado) | `AllDisjoint` | Relatada |
| V4 | Domínio e imagem: aresta ligando rótulos errados (ex.: `TEM_OBJETIVO` para algo que não é `Objetivo`) | `Usuario >> Objetivo` | Relatada |
| V5 | Completude: atividade sem impacto, sem nível mínimo ou, no perfil `completo`, sem MET | Não existe (mundo aberto) | Relatada; a atividade sai da recomendação |

O HermiT recusa a ontologia inconsistente; o Neo4j aceita o dado, e a inconsistência só aparece porque as verificações procuram por ela. O teste da Q5 (atividade com impacto Baixo e Alto) deve disparar V1 e V3.

## Mecanismo de recomendação

A recomendação é uma consulta Cypher sobre o grafo já inferido. Ela devolve as atividades ranqueadas, a pontuação separada por componente, as descartadas com o motivo, os caminhos do grafo que justificam cada decisão e uma sugestão de minutos por semana segundo a OMS.

Entrada: um usuário existente ou um perfil montado na interface. Um perfil novo vira um nó `Usuario {temporario:true}`; o motor roda as regras para ele, e o nó é apagado ao trocar o perfil ou no reset.

1. **Candidatas**: atividades ligadas ao usuário por `CANDIDATA` (regra R5).
2. **Filtros de segurança**, que eliminam e registram o motivo:
   - contraindicada para alguma restrição do usuário (caminho `Usuario→TEM_RESTRICAO→Restricao←CONTRAINDICADA_PARA←Atividade`);
   - nível mínimo com `ordem` maior que a do usuário;
   - dados incompletos (V5).
3. **Filtros opcionais**: custo mensal acima do orçamento; intensidade máxima escolhida na interface; categorias do Compendium.
4. **Pontuação**, com os pesos da Q5 como padrão e editáveis na interface.
5. **Diversidade**: no máximo uma atividade por `grupo` (ex.: só a melhor variação de "Running") e no máximo duas por categoria no top 10. Desligada no modo Q5.
6. **Plano semanal (OMS 2020)**: para cada recomendada, a faixa de minutos por semana conforme a intensidade: moderada 150–300 min; vigorosa 75–150 min. Leve não tem faixa e aparece como complementar.
7. **Justificativa**: para cada atividade, a lista de arestas usadas, cada uma marcada como declarada, marcada (palavra-chave) ou inferida (com a regra e a fonte).

| Componente | Peso padrão | Origem |
| --- | --- | --- |
| Objetivo do usuário atendido | +2 por objetivo | Q5 |
| Realizada no local preferido | +1 | Q5 |
| Exige equipamento que o usuário não tem | −0,5 | Q5 |
| Praticada por usuários similares | + peso × soma dos Jaccard (padrão 1; 0 no modo Q5) | Novo |
| Combina com atividade que o usuário já pratica | +0,5 (0 no modo Q5) | Novo, usa `COMBINA_COM` |

No **modo Q5** (perfil `q5`, pesos novos em zero, sem diversidade), o resultado tem de ser igual ao da Q5. Esse é o teste `test_modo_q5.py`.

**Recomendação por similaridade** (lista separada): atividades praticadas por usuários ligados por `SIMILAR_A`, que o usuário ainda não pratica e que passam nos mesmos filtros de segurança. A justificativa mostra o caminho `Usuario→SIMILAR_A→Usuario→PRATICA→Atividade` e o valor de Jaccard.

Formato da resposta de `POST /recomendar` (resumido):

```json
{
  "usuario": "usr_ana",
  "perfil_seed": "completo",
  "recomendadas": [
    {"atividade": "atv_17160", "nome": "Walking for pleasure", "codigo": "17160", "met": 3.5,
     "intensidade": "Moderada", "score": 4.0,
     "componentes": {"objetivos": 4, "local": 0, "equipamento": 0, "similares": 0, "combina": 0},
     "plano_semanal_min": [150, 300],
     "caminhos": [["usr_ana", "TEM_OBJETIVO", "obj_perder_peso", "ATENDE_OBJETIVO", "atv_17160"]],
     "arestas_inferidas": [{"tipo": "INSTANCIA_DE", "para": "AtividadeModerada", "regra": "R1", "via": "met=3.5"}]}
  ],
  "descartadas": [
    {"atividade": "atv_12020", "motivo": "contraindicada para LesaoJoelho",
     "evidencia": {"regra": "R3", "via": "AtividadeAltoImpacto", "fonte": "ilustrativa"}}
  ],
  "similares": [],
  "consultas": [{"nome": "recomendar", "cypher": "MATCH ...", "parametros": {}, "linhas": 10, "ms": 12}]
}
```

## Interface de teste e demonstração

A interface é uma tela única: os inputs ficam à esquerda, e a recomendação é recalculada a cada mudança (com espera de 300 ms). Ao lado aparece o resultado e, abaixo, o grafo percorrido e abas com o raciocínio. O objetivo é ver não só o que foi recomendado, mas por que, com que regras e com que consultas.

&#91;embedded content: esboço da tela de teste · 4 áreas + 4 abas\]

O perfil à esquerda alimenta as recomendações; o grafo e as abas mostram como a saída foi obtida.

| Área | Conteúdo | Para que serve |
| --- | --- | --- |
| Perfil (esquerda) | Usuário existente ou perfil novo: objetivos, nível, restrições, local preferido, equipamentos, orçamento, intensidade máxima, categorias; perfil do seed (q5 ou completo); pesos da pontuação; chave "modo Q5" que zera os pesos novos | Mudar o input e ver o efeito na hora |
| Recomendações | Ranking com código do Compendium, MET, intensidade, score decomposto em barras por componente e plano semanal (OMS); lista de similares; descartadas com o motivo e a regra que as vetou | A saída e sua explicação resumida |
| Grafo percorrido | Cytoscape.js com o subgrafo usado: usuário, objetivos, restrições, atividades, classes. Arestas declaradas contínuas; inferidas tracejadas e coloridas por regra. Clicar numa atividade destaca o caminho que a justifica | Ver o caminho que levou a cada decisão |
| Aba Raciocínio | Trace do motor: iterações, regra, fatos criados, tempo; lista dos fatos inferidos com `via` | Ver o que o motor deduziu e em que ordem |
| Aba Consultas | Cada Cypher executado na requisição, com parâmetros, linhas devolvidas e tempo em ms; botão para copiar e rodar no Neo4j Browser | Transparência técnica e depuração |
| Aba Base | Contagem de nós e arestas (declaradas × inferidas); resultado das verificações V1–V5; cobertura da marcação por palavra-chave; botões: recarregar seed (`q5` ou `completo`), rodar motor, injetar inconsistência, limpar | Controle do estado da base durante a demonstração |
| Aba Comparar com Q5 | Tabela lado a lado: resultado do KG × resultado de referência da Q5 por usuário, com diferenças destacadas | Experimento E1 ao vivo |

**Rotas da API** (documentadas em `http://localhost:8000/docs`):

| Método e rota | Função |
| --- | --- |
| `GET /saude` | Estado da API e do Neo4j |
| `GET /catalogo` | Objetivos, níveis, restrições, locais, equipamentos (para montar os inputs) |
| `GET /usuarios` | Usuários cadastrados |
| `POST /recomendar` | Perfil ou id + pesos → recomendações, descartadas, similares, caminhos, consultas |
| `GET /subgrafo?usuario=` | Nós e arestas percorridos, no formato do Cytoscape |
| `POST /motor/executar` | Roda as regras até o ponto fixo e devolve o trace |
| `GET /motor/trace` | Último trace |
| `GET /consistencia` | Resultado de V1–V5 |
| `POST /seed/reset?perfil=` | Recarrega a base (`q5` ou `completo`) |
| `POST /teste/inconsistencia` | Insere a atividade de teste com impacto Baixo e Alto |
| `GET /estatisticas` | Contagens declaradas × inferidas |

O Neo4j Browser (`http://localhost:7474`) continua disponível para explorar o grafo inteiro e rodar consultas à mão durante o vídeo.

## Experimentos de comparação com a Q5

A análise crítica do relatório se apoia em sete experimentos rodados nos dois sistemas com os mesmos dados. O script `experimentos/rodar_experimentos.py` executa todos e salva cada resultado em `experimentos/resultados/` (JSON + tabela Markdown pronta para o relatório).

| Id | Experimento | Como medir | O que se espera observar |
| --- | --- | --- | --- |
| E1 | Mesmas recomendações | Perfil `q5`, modo Q5; comparar com os resultados de referência | Resultado idêntico; prova que a conversão está correta |
| E2 | Mesmas inferências | Diferença entre `atividades.owl` e `atividades_declarado.owl` (o que o HermiT deduziu) × arestas `inferido: true` do perfil `q5` | Mesmo conjunto; no KG cada fato tem regra e `via` |
| E3 | Atividade nova | Inserir uma atividade só com MET, categoria e descrição (perfil `completo`) e a equivalente na Q5 | O que cada sistema deduz sozinho e o que precisou ser feito (rodar o reasoner × rodar o motor) |
| E4 | Inconsistência | Atividade com impacto Baixo e Alto | HermiT rejeita a ontologia; Neo4j aceita o dado e V1/V3 apontam o erro |
| E5 | Ausência de informação | "Quais atividades não exigem equipamento?" | Mundo aberto (OWL) não conclui; mundo fechado (Neo4j) responde direto |
| E6 | Escala | Tempo do motor e da recomendação com 10, 612 e 1.111 atividades e com 30, 300 e 3.000 usuários sintéticos; opcional: mesma base em Owlready2/HermiT | Curva de tempo de cada abordagem |
| E7 | Dados da Q5 × dados reais | Ana, Bruno e Carla nos perfis `q5` e `completo` | Como o Compendium e as regras novas mudam as recomendações, explicado pelo trace |

Critérios do quadro-resumo da análise crítica: representação, forma de inferência, garantia de consistência, suposição de mundo, pontuação e graus, explicabilidade, esforço para adicionar dados, esforço para mudar regras, escalabilidade, recomendação colaborativa e ferramentas. Cada célula do quadro cita o experimento que a sustenta.

## Artefatos do repositório

O repositório entrega os itens técnicos do enunciado e os insumos do relatório. Relatório, vídeo e registro de uso de LLM ficam fora deste plano.

| Exigência do enunciado | Artefato | Onde |
| --- | --- | --- |
| Arquivo do grafo de conhecimento | Dump do Neo4j (`neo4j-admin database dump`), export em Cypher (`apoc.export.cypher.all`) e o seed JSON | `export/grafo.dump`, `export/grafo.cypher`, `seed/` |
| Código-fonte | Repositório completo, com README de execução | Raiz do repositório |
| Exemplos de consultas e inferências | Regras e consultas Cypher; trace do motor (`GET /motor/trace`); resultados de E2 e E5 | `api/regras/`, `api/consultas/`, `experimentos/resultados/` |
| Mecanismo de recomendação | Consulta de recomendação e respostas de exemplo com caminhos | `api/consultas/recomendar.cypher`, `experimentos/resultados/` |
| Base da análise crítica | Tabelas de E1–E7 em Markdown | `experimentos/resultados/` |
| Demonstração | Roteiro de demonstração no README | `README.md` |

Roteiro de demonstração do README: subir com `docker compose up`; carregar o perfil `q5`, rodar o motor e abrir a aba Comparar com Q5; recomendar para Ana e mostrar a Corrida vetada pela regra R3; trocar para o perfil `completo` e mostrar a mesma Ana com atividades do Compendium, intensidade e plano semanal; mudar o perfil na hora (tirar a lesão, subir o nível) e ver o ranking mudar; mostrar a lista de similares; injetar a inconsistência e mostrar V1/V3.

## Etapas de execução

São 11 etapas em ordem de dependência, cada uma com critério de pronto verificável. As etapas 1 a 6 formam o núcleo que já atende o enunciado com os dados da Q5.

- [ ] **1. Esqueleto do repositório e do compose**

  Pronto quando: `docker compose up --build` sobe `neo4j`, `api` e `web`; `GET /saude` responde ok; a página abre em `localhost:3000`.
- [ ] **2. Fontes e gerador do seed**

  Pronto quando: `q5/` e `seed/fontes/` estão no repositório; `scripts/gerar_seed.py` gera `q5_base.json` (10 atividades, 3 usuários, nenhum fato inferido), `taxonomia.json`, `completo.json` (612 atividades do Compendium) e `cobertura.md`; nenhuma atividade do recorte fica sem tipo.
- [ ] **3. Carga no Neo4j e constraints**

  Pronto quando: os dois perfis carregam pelo reset; as constraints existem; as contagens de nós batem com o JSON.
- [ ] **4. Motor de inferência R1–R5 com trace**

  Pronto quando: os critérios de aceitação dos perfis `q5` e `completo` passam em `test_motor.py`.
- [ ] **5. Verificações de consistência V1–V5**

  Pronto quando: a base limpa passa em todas; a atividade de teste com impacto Baixo e Alto dispara V1 e V3.
- [ ] **6. Recomendador no modo Q5**

  Pronto quando: `test_modo_q5.py` passa (mesmo resultado da Q5) e a resposta traz componentes, descartadas, caminhos e consultas.
- [ ] **7. Recomendador no perfil completo e similaridade (R6)**

  Pronto quando: diversidade, plano semanal, filtros opcionais e lista de similares aparecem na resposta; Ana não recebe nenhuma atividade de alto impacto.
- [ ] **8. API completa**

  Pronto quando: todas as rotas da tabela respondem e estão documentadas em `/docs`.
- [ ] **9. Interface web**

  Pronto quando: mudar qualquer input recalcula o ranking; o grafo mostra o caminho ao clicar numa atividade; as abas Raciocínio, Consultas, Base e Comparar com Q5 funcionam.
- [ ] **10. Experimentos E1–E7**

  Pronto quando: `rodar_experimentos.py` gera todos os resultados em `experimentos/resultados/`.
- [ ] **11. Export do grafo e README**

  Pronto quando: `export/grafo.dump` e `export/grafo.cypher` restauram a base num Neo4j vazio; um clone limpo roda seguindo só o README, incluindo o roteiro de demonstração.

## Riscos

| Risco | Mitigação |
| --- | --- |
| Regras Cypher divergirem do HermiT | Critério de aceitação da etapa 4 e E2 automático, com `q5/atividades.owl` como gabarito |
| Marcação por palavra-chave errar (ex.: "Water jogging" alto ou baixo impacto) | Precedência explícita no YAML; `cobertura.md` lista conflitos e atividades sem marcação; correções no YAML, nunca no código |
| Ranking cheio de variações quase iguais ("Running, 6 mph", "Running, 7 mph") | Diversidade por `grupo` e por categoria |
| `CANDIDATA` crescer demais (usuários × centenas de atividades) | Índices por `id`; para perfil temporário, R5 roda só para aquele usuário; medido em E6 |
| Motor entrar em ciclo | `MERGE` com `WHERE NOT` em toda regra + limite de 10 iterações |
| Perfis temporários sujarem a base | Nó marcado `temporario:true`, removido ao trocar de perfil e no reset |
| Conhecimento sem fonte (contraindicações) | Propriedade `fonte: "ilustrativa"` na aresta, exibida na justificativa |
| Incompatibilidade de versão Neo4j × APOC | Versões fixadas no compose (`neo4j:5.26-community`) |

## Fontes

- Herrmann SD et al. *2024 Adult Compendium of Physical Activities: a third update of the energy costs of human activities.* J Sport Health Sci. 2024;13(1):6–12. [pacompendium.com/adult-compendium](https://pacompendium.com/adult-compendium/) · [PDF usado](https://pacompendium.com/wp-content/uploads/2025/02/1_2024-adult-compendium_1_2024.pdf)
- Bull FC et al. *World Health Organization 2020 guidelines on physical activity and sedentary behaviour.* Br J Sports Med. 2020;54(24):1451–1462. [PMC7719906](https://pmc.ncbi.nlm.nih.gov/articles/PMC7719906/)
