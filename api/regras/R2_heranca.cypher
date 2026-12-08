// R2 — Herança: se x é instância de C e C é subclasse (transitiva) de D, x é instância de D.
// Equivalente na Q5: hierarquia de classes (rdfs:subClassOf).
MATCH (x)-[:INSTANCIA_DE]->(c:Classe)-[:SUBCLASSE_DE*1..]->(d:Classe)
WHERE NOT (x)-[:INSTANCIA_DE]->(d)
WITH x, d, c ORDER BY c.nome
WITH x, d, collect(c.nome) AS origens
MERGE (x)-[n:INSTANCIA_DE]->(d)
SET n.inferido = true, n.regra = 'R2', n.iteracao = $iteracao, n.via = origens[0]
RETURN count(n) AS criados;
