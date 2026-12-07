// R5 — Cadeia de propriedades: (Usuario)-[:CANDIDATA]->(Atividade) quando a atividade atende
// algum objetivo do usuário. Equivalente na Q5: atividadeCandidata ≡ temObjetivo ∘ objetivoAtendidoPor.
// Com $usuario, roda só para esse usuário (perfil temporário montado na interface).
MATCH (u:Usuario)-[:TEM_OBJETIVO]->(o:Objetivo)<-[:ATENDE_OBJETIVO]-(a:Atividade)
WHERE ($usuario IS NULL OR u.id = $usuario) AND NOT (u)-[:CANDIDATA]->(a)
WITH u, a, collect(o.nome) AS objetivos
MERGE (u)-[n:CANDIDATA]->(a)
SET n.inferido = true, n.regra = 'R5', n.iteracao = $iteracao,
    n.via = 'TEM_OBJETIVO ' + reduce(s = '', x IN objetivos | s + CASE s WHEN '' THEN '' ELSE ', ' END + x) + ' ← ATENDE_OBJETIVO'
RETURN count(n) AS criados;
