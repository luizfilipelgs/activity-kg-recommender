// Recomendação por similaridade: atividades praticadas por usuários ligados por SIMILAR_A (R6),
// que o usuário ainda não pratica e que passam nos mesmos filtros de segurança.
MATCH (u:Usuario {id: $usuario})-[s:SIMILAR_A]->(v:Usuario)-[:PRATICA]->(a:Atividade)
WHERE NOT (u)-[:PRATICA]->(a)
OPTIONAL MATCH (u)-[:TEM_NIVEL]->(nu:NivelCondicionamento)
WITH u, a, s, v, coalesce(nu.ordem, 1) AS ordemUsuario
WHERE NOT EXISTS { (u)-[:TEM_RESTRICAO]->(:Restricao)<-[:CONTRAINDICADA_PARA]-(a) }
  AND NOT EXISTS { (a)-[:NIVEL_MINIMO]->(nm:NivelCondicionamento) WHERE nm.ordem > ordemUsuario }
  AND EXISTS { (a)-[:TEM_IMPACTO]->() } AND EXISTS { (a)-[:NIVEL_MINIMO]->() }
WITH a, sum(s.jaccard) AS soma,
     collect({usuario: v.id, nome: v.nome, jaccard: s.jaccard}) AS via
RETURN a.id AS atividade, a.nome AS nome, a.codigo AS codigo, a.met AS met, a.categoria AS categoria,
       round(soma, 3) AS somaJaccard, via
ORDER BY somaJaccard DESC, nome
LIMIT $limite
