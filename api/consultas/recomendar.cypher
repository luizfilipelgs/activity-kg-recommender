// Recomendação sobre o grafo já inferido.
// 1. candidatas: CANDIDATA (regra R5)
// 2. filtros de segurança: contraindicação, nível mínimo, completude (V5)
// 3. filtros opcionais: orçamento, intensidade máxima (MET), categorias
// 4. pontuação por componente, com pesos vindos de $pesos
MATCH (u:Usuario {id: $usuario})-[:CANDIDATA]->(a:Atividade)
OPTIONAL MATCH (u)-[:TEM_NIVEL]->(nu:NivelCondicionamento)
WITH u, a, coalesce(nu.ordem, 1) AS ordemUsuario
WHERE NOT EXISTS { (u)-[:TEM_RESTRICAO]->(:Restricao)<-[:CONTRAINDICADA_PARA]-(a) }
  AND NOT EXISTS { (a)-[:NIVEL_MINIMO]->(nm:NivelCondicionamento) WHERE nm.ordem > ordemUsuario }
  AND EXISTS { (a)-[:TEM_IMPACTO]->() } AND EXISTS { (a)-[:NIVEL_MINIMO]->() }
  AND NOT (a.fonte = 'compendium' AND a.met IS NULL)
  AND ($orcamento IS NULL OR a.custoMensal IS NULL OR a.custoMensal <= $orcamento)
  AND ($metMax IS NULL OR a.met IS NULL OR a.met < $metMax)
  AND (size($categorias) = 0 OR a.categoria IN $categorias)
WITH u, a,
  COLLECT { MATCH (u)-[:TEM_OBJETIVO]->(o:Objetivo)<-[:ATENDE_OBJETIVO]-(a) RETURN o.nome } AS objetivos,
  COLLECT { MATCH (u)-[:PREFERE_LOCAL]->(l:Local)<-[:REALIZADA_EM]-(a) RETURN l.nome } AS locais,
  COLLECT { MATCH (a)-[:EXIGE_EQUIPAMENTO]->(e:Equipamento) WHERE NOT (u)-[:POSSUI_EQUIPAMENTO]->(e) RETURN e.nome } AS faltando,
  COLLECT { MATCH (u)-[s:SIMILAR_A]->(v:Usuario)-[:PRATICA]->(a) RETURN {usuario: v.nome, jaccard: s.jaccard} } AS similares,
  COLLECT { MATCH (u)-[:PRATICA]->(p:Atividade)-[:COMBINA_COM]->(a) RETURN p.nome } AS combina,
  COLLECT { MATCH (a)-[:INSTANCIA_DE]->(c:Classe) WHERE c.defTipo = 'faixaMet' RETURN c.nome ORDER BY c.defMin } AS faixas,
  EXISTS { (u)-[:PRATICA]->(a) } AS jaPratica
WITH a, objetivos, locais, faltando, similares, combina, faixas, jaPratica,
  $pesos.objetivo * size(objetivos) AS cObjetivos,
  CASE WHEN size(locais) > 0 THEN $pesos.local ELSE 0.0 END AS cLocal,
  $pesos.equipamento * size(faltando) AS cEquipamento,
  $pesos.similares * reduce(s = 0.0, x IN similares | s + x.jaccard) AS cSimilares,
  CASE WHEN size(combina) > 0 THEN $pesos.combina ELSE 0.0 END AS cCombina
RETURN a.id AS atividade, a.nome AS nome, a.codigo AS codigo, a.met AS met, a.metEstimado AS metEstimado,
       a.categoria AS categoria, a.grupo AS grupo, a.grupoNome AS grupoNome, a.custoMensal AS custoMensal,
       faixas, jaPratica, objetivos, locais, faltando, similares, combina,
       {objetivos: cObjetivos, local: cLocal, equipamento: cEquipamento, similares: cSimilares, combina: cCombina} AS componentes,
       cObjetivos + cLocal + cEquipamento + cSimilares + cCombina AS score
ORDER BY score DESC, nome ASC
