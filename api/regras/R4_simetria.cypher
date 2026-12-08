// R4 — Simetria: COMBINA_COM vale nos dois sentidos.
// Equivalente na Q5: combinaCom é SymmetricProperty.
MATCH (a:Atividade)-[:COMBINA_COM]->(b:Atividade)
WHERE NOT (b)-[:COMBINA_COM]->(a)
MERGE (b)-[n:COMBINA_COM]->(a)
SET n.inferido = true, n.regra = 'R4', n.iteracao = $iteracao,
    n.via = a.nome + ' COMBINA_COM ' + b.nome
RETURN count(n) AS criados;
