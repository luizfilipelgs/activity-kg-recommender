// R5 — Cadeia de propriedades: (Usuario)-[:CANDIDATA]->(Atividade) quando a atividade atende
// algum objetivo do usuário. Equivalente na Q5: atividadeCandidata ≡ temObjetivo ∘ objetivoAtendidoPor.
// Com $usuario, roda só para esse usuário (perfil temporário montado na interface).
// Executada em lotes por usuário (CALL ... IN TRANSACTIONS) para não estourar a memória de transação
// quando há milhares de usuários × centenas de atividades.
MATCH (u:Usuario)
WHERE $usuario IS NULL OR u.id = $usuario
CALL (u) {
  MATCH (u)-[:TEM_OBJETIVO]->(o:Objetivo)<-[:ATENDE_OBJETIVO]-(a:Atividade)
  WHERE NOT (u)-[:CANDIDATA]->(a)
  WITH u, a, o ORDER BY o.nome   // via estável entre execuções
  WITH u, a, collect(o.nome) AS objetivos
  MERGE (u)-[n:CANDIDATA]->(a)
  SET n.inferido = true, n.regra = 'R5', n.iteracao = $iteracao,
      n.via = 'TEM_OBJETIVO ' + reduce(s = '', x IN objetivos | s + CASE s WHEN '' THEN '' ELSE ', ' END + x) + ' ← ATENDE_OBJETIVO'
  RETURN count(n) AS c
} IN TRANSACTIONS OF 100 ROWS
RETURN sum(c) AS criados;
