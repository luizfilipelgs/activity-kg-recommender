// R6 — Similaridade entre usuários (Jaccard sobre o histórico PRATICA), sem plugin GDS:
// J(u,v) = |A(u) ∩ A(v)| / |A(u) ∪ A(v)|. Cria SIMILAR_A quando J ≥ $limiar (padrão 0,2).
// Não existe na Q5. Com $usuario, só os pares que envolvem esse usuário. Perfis temporários (montados na
// interface) têm vizinhos, mas nunca são vizinhos de outro usuário: não mudam a recomendação dos outros.
// Executada em lotes por usuário (CALL ... IN TRANSACTIONS): o número de pares cresce com o quadrado
// do número de usuários.
MATCH (u:Usuario)
WHERE $usuario IS NULL OR u.id = $usuario
   OR EXISTS { (u)-[:PRATICA]->(:Atividade)<-[:PRATICA]-(:Usuario {id: $usuario}) }
CALL (u) {
  MATCH (u)-[:PRATICA]->(a:Atividade)<-[:PRATICA]-(v:Usuario)
  WHERE u <> v AND ($usuario IS NULL OR u.id = $usuario OR v.id = $usuario)
    AND NOT coalesce(v.temporario, false)   // um perfil da interface não vira vizinho de ninguém
  WITH u, v, count(DISTINCT a) AS inter
  WITH u, v, inter,
       COUNT { (u)-[:PRATICA]->(:Atividade) } AS nu,
       COUNT { (v)-[:PRATICA]->(:Atividade) } AS nv
  WITH u, v, inter, toFloat(inter) / (nu + nv - inter) AS j
  WHERE j >= $limiar AND NOT (u)-[:SIMILAR_A]->(v)
  MERGE (u)-[n:SIMILAR_A]->(v)
  SET n.inferido = true, n.regra = 'R6', n.iteracao = $iteracao, n.jaccard = round(j, 3),
      n.via = toString(inter) + ' atividade(s) em comum, Jaccard=' + toString(round(j, 3))
  RETURN count(n) AS c
} IN TRANSACTIONS OF 50 ROWS
RETURN sum(c) AS criados;
