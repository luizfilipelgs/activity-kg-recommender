// R1 — Classes definidas
// Equivalente na Q5: classes com equivalent_to (o HermiT classifica os indivíduos).
// As definições ficam nos próprios nós :Classe {definida:true} (vêm de seed/taxonomia.json),
// então a mesma regra serve aos dois perfis. Quatro formas de definição:

// R1a — temValor (owl:hasValue): x pertence a C se x -[defRel]-> defValor.
// Ex.: AtividadeBaixoImpacto ≡ Atividade and temImpacto value Baixo; UsuarioIniciante; AtividadeParaIniciante.
MATCH (c:Classe {defTipo: 'temValor'})
MATCH (x)-[r]->(v {id: c.defValor})
WHERE type(r) = c.defRel AND c.defRotulo IN labels(x) AND NOT (x)-[:INSTANCIA_DE]->(c)
WITH DISTINCT x, c, v
MERGE (x)-[n:INSTANCIA_DE]->(c)
SET n.inferido = true, n.regra = 'R1', n.iteracao = $iteracao,
    n.via = c.defRel + ' ' + v.nome, n.fonte = c.fonte
RETURN count(n) AS criados;

// R1b — algumValorDe (owl:someValuesFrom): x pertence a C se x -[defRel]-> v e v é instância de defClasse.
// Ex.: AtividadeAquatica ≡ Atividade and realizadaEm some LocalAquatico.
MATCH (c:Classe {defTipo: 'algumValorDe'})
MATCH (x)-[r]->(v)-[:INSTANCIA_DE]->(d:Classe {id: c.defClasse})
WHERE type(r) = c.defRel AND c.defRotulo IN labels(x) AND NOT (x)-[:INSTANCIA_DE]->(c)
WITH x, c, d, v ORDER BY v.nome
WITH x, c, d, collect(v.nome) AS vs
MERGE (x)-[n:INSTANCIA_DE]->(c)
SET n.inferido = true, n.regra = 'R1', n.iteracao = $iteracao,
    n.via = c.defRel + ' ' + vs[0] + ' (' + d.nome + ')', n.fonte = c.fonte
RETURN count(n) AS criados;

// R1c — faixaMet: intensidade pelo MET do Compendium (leve < 3 ≤ moderada < 6 ≤ vigorosa; muito vigorosa ≥ 9).
MATCH (c:Classe {defTipo: 'faixaMet'})
MATCH (x:Atividade)
WHERE x.met IS NOT NULL AND x.met >= c.defMin AND (c.defMax IS NULL OR x.met < c.defMax)
  AND NOT (x)-[:INSTANCIA_DE]->(c)
MERGE (x)-[n:INSTANCIA_DE]->(c)
SET n.inferido = true, n.regra = 'R1', n.iteracao = $iteracao,
    n.via = 'met=' + toString(x.met), n.fonte = c.fonte
RETURN count(n) AS criados;

// R1d — algumaClasseEMet: x pertence a C se é instância de uma de defClasses e met ≥ defMin.
// Ex.: AtividadeCardio ≡ (AtividadeAerobica or AtividadeEsportiva) and MET ≥ 3 (OMS 2020).
MATCH (c:Classe {defTipo: 'algumaClasseEMet'})
MATCH (x:Atividade)-[:INSTANCIA_DE]->(t:Classe)
WHERE t.id IN c.defClasses AND x.met >= c.defMin AND NOT (x)-[:INSTANCIA_DE]->(c)
WITH x, c, t ORDER BY t.nome
WITH x, c, collect(t.nome) AS ts
MERGE (x)-[n:INSTANCIA_DE]->(c)
SET n.inferido = true, n.regra = 'R1', n.iteracao = $iteracao,
    n.via = ts[0] + ' e met=' + toString(x.met), n.fonte = c.fonte
RETURN count(n) AS criados;
