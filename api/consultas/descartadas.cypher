// Candidatas eliminadas pelos filtros, com o motivo e a evidência (regra, via, fonte) da aresta que vetou.
MATCH (u:Usuario {id: $usuario})-[:CANDIDATA]->(a:Atividade)
OPTIONAL MATCH (u)-[:TEM_NIVEL]->(nu:NivelCondicionamento)
WITH u, a, nu, coalesce(nu.ordem, 1) AS ordemUsuario
WITH a,
  COLLECT { MATCH (u)-[:TEM_RESTRICAO]->(r:Restricao)<-[c:CONTRAINDICADA_PARA]-(a)
            RETURN {filtro: 'seguranca', motivo: 'contraindicada para ' + r.nome,
                    regra: coalesce(c.regra, 'declarada'), via: c.via, fonte: c.fonte} } +
  COLLECT { MATCH (a)-[n:NIVEL_MINIMO]->(nm:NivelCondicionamento) WHERE nm.ordem > ordemUsuario
            RETURN {filtro: 'seguranca', motivo: 'exige nível ' + nm.nome + ' (usuário: ' + coalesce(nu.nome, '?') + ')',
                    regra: coalesce(n.regra, 'declarada'), via: n.via, fonte: n.fonte} } +
  CASE WHEN NOT EXISTS { (a)-[:TEM_IMPACTO]->() } OR NOT EXISTS { (a)-[:NIVEL_MINIMO]->() }
            OR (a.fonte = 'compendium' AND a.met IS NULL)
       THEN [{filtro: 'seguranca', motivo: 'dados incompletos', regra: 'V5', via: null, fonte: null}] ELSE [] END +
  CASE WHEN $orcamento IS NOT NULL AND a.custoMensal > $orcamento
       THEN [{filtro: 'opcional', motivo: 'custo mensal ' + toString(a.custoMensal) + ' acima do orçamento', regra: 'filtro', via: null, fonte: null}] ELSE [] END +
  CASE WHEN $metMax IS NOT NULL AND a.met >= $metMax
       THEN [{filtro: 'opcional', motivo: 'intensidade acima da máxima escolhida (met=' + toString(a.met) + ')', regra: 'filtro', via: null, fonte: null}] ELSE [] END +
  CASE WHEN size($categorias) > 0 AND NOT a.categoria IN $categorias
       THEN [{filtro: 'opcional', motivo: 'categoria ' + a.categoria + ' fora das escolhidas', regra: 'filtro', via: null, fonte: null}] ELSE [] END
  AS motivos
WHERE size(motivos) > 0
RETURN a.id AS atividade, a.nome AS nome, a.codigo AS codigo, a.met AS met, motivos
ORDER BY motivos[0].filtro DESC, nome
