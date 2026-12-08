// Caminhos do grafo que justificam cada decisão sobre as atividades $atividades do usuário $usuario:
// objetivo atendido (e a classe que o justificou), local, restrição, nível, equipamento,
// similaridade, combinação e as classes da atividade.
UNWIND $atividades AS aid
MATCH (u:Usuario {id: $usuario}), (a:Atividade {id: aid})
RETURN aid AS atividade,
  COLLECT { MATCH p = (u)-[:TEM_OBJETIVO]->(:Objetivo)<-[:ATENDE_OBJETIVO]-(a) RETURN p } +
  COLLECT { MATCH p = (u)-[:CANDIDATA]->(a) RETURN p } +
  COLLECT { MATCH p = (a)-[r:ATENDE_OBJETIVO {inferido: true}]->(o:Objetivo)<-[:ATENDE_OBJETIVO]-(c:Classe)
            WHERE c.nome = r.via AND (u)-[:TEM_OBJETIVO]->(o) RETURN p } +
  COLLECT { MATCH p = (u)-[:PREFERE_LOCAL]->(:Local)<-[:REALIZADA_EM]-(a) RETURN p } +
  COLLECT { MATCH p = (u)-[:TEM_RESTRICAO]->(:Restricao)<-[:CONTRAINDICADA_PARA]-(a) RETURN p } +
  COLLECT { MATCH p = (a)-[r:CONTRAINDICADA_PARA {inferido: true}]->(x:Restricao)<-[:CONTRAINDICADA_PARA]-(c:Classe)
            WHERE c.nome = r.via AND (u)-[:TEM_RESTRICAO]->(x) RETURN p } +
  COLLECT { MATCH p = (u)-[:TEM_NIVEL]->(:NivelCondicionamento) RETURN p } +
  COLLECT { MATCH p = (a)-[:NIVEL_MINIMO]->(:NivelCondicionamento) RETURN p } +
  COLLECT { MATCH p = (a)-[:EXIGE_EQUIPAMENTO]->(:Equipamento) RETURN p } +
  COLLECT { MATCH p = (a)-[:TEM_IMPACTO]->(:NivelImpacto) RETURN p } +
  COLLECT { MATCH p = (u)-[:SIMILAR_A]->(:Usuario)-[:PRATICA]->(a) RETURN p } +
  COLLECT { MATCH p = (u)-[:PRATICA]->(:Atividade)-[:COMBINA_COM]->(a) RETURN p } +
  COLLECT { MATCH p = (a)-[:INSTANCIA_DE]->(:Classe) RETURN p } +
  COLLECT { MATCH p = (a)-[:INSTANCIA_DE]->(:Classe)-[:SUBCLASSE_DE]->(d:Classe) WHERE (a)-[:INSTANCIA_DE]->(d) RETURN p } AS caminhos
