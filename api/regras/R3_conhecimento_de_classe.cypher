// R3 — Conhecimento de classe: indivíduos herdam ATENDE_OBJETIVO, CONTRAINDICADA_PARA e
// NIVEL_MINIMO das suas classes.
// Equivalente na Q5: axiomas de subclasse com restrição (is_a.append(atendeObjetivo.value(...))).

// R3a — ATENDE_OBJETIVO
MATCH (x)-[:INSTANCIA_DE]->(c:Classe)-[k:ATENDE_OBJETIVO]->(o:Objetivo)
WHERE NOT (x)-[:ATENDE_OBJETIVO]->(o)
WITH x, o, c, k ORDER BY c.nome
WITH x, o, collect({c: c, k: k})[0] AS m
MERGE (x)-[n:ATENDE_OBJETIVO]->(o)
SET n.inferido = true, n.regra = 'R3', n.iteracao = $iteracao, n.via = m.c.nome, n.fonte = m.k.fonte
RETURN count(n) AS criados;

// R3b — CONTRAINDICADA_PARA
MATCH (x)-[:INSTANCIA_DE]->(c:Classe)-[k:CONTRAINDICADA_PARA]->(r:Restricao)
WHERE NOT (x)-[:CONTRAINDICADA_PARA]->(r)
WITH x, r, c, k ORDER BY c.nome
WITH x, r, collect({c: c, k: k})[0] AS m
MERGE (x)-[n:CONTRAINDICADA_PARA]->(r)
SET n.inferido = true, n.regra = 'R3', n.iteracao = $iteracao, n.via = m.c.nome, n.fonte = m.k.fonte
RETURN count(n) AS criados;

// R3c — NIVEL_MINIMO é funcional: vale o declarado; se não houver, o de maior ordem entre os herdados.
// Se um nível inferido antes ficar desatualizado (nova classe com ordem maior), ele é substituído.
MATCH (x:Atividade)-[:INSTANCIA_DE]->(c:Classe)-[k:NIVEL_MINIMO]->(nv:NivelCondicionamento)
WHERE NOT EXISTS { MATCH (x)-[d:NIVEL_MINIMO]->() WHERE coalesce(d.inferido, false) = false }
WITH x, c, k, nv ORDER BY nv.ordem DESC, c.nome
WITH x, collect({c: c, k: k, nv: nv})[0] AS m
OPTIONAL MATCH (x)-[antigo:NIVEL_MINIMO]->(atual)
WITH x, m, antigo, atual
WHERE antigo IS NULL OR atual <> m.nv
DELETE antigo
WITH x, m, m.nv AS nv
MERGE (x)-[n:NIVEL_MINIMO]->(nv)
SET n.inferido = true, n.regra = 'R3', n.iteracao = $iteracao, n.via = m.c.nome, n.fonte = m.k.fonte
RETURN count(n) AS criados;
