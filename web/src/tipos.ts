export type Item = { id: string; nome: string; ordem?: number; tipo?: string };

export type Catalogo = {
  perfil_seed: string;
  objetivos: Item[];
  niveis: Item[];
  impactos: Item[];
  restricoes: Item[];
  locais: Item[];
  equipamentos: Item[];
  categorias: { categoria: string; n: number }[];
  pesos_padrao: Pesos;
  limiar_similaridade: number;
};

export type Usuario = {
  id: string;
  nome: string;
  idade?: number;
  fonte?: string;
  nivel: string | null;
  objetivos: string[];
  restricoes: string[];
  locais: string[];
  equipamentos: string[];
  praticas: { id: string; nome: string }[];
  classes: { classe: string; regra?: string; via?: string }[];
};

export type Pesos = { objetivo: number; local: number; equipamento: number; similares: number; combina: number };

export type Filtros = { orcamento: number | null; intensidade_max: "" | "leve" | "moderada" | "vigorosa"; categorias: string[] };

export type Aresta = {
  tipo: string;
  de: string;
  para: string;
  de_nome?: string;
  para_nome?: string;
  origem: "declarada" | "marcacao" | "inferida";
  regra?: string;
  via?: string;
  fonte?: string;
  iteracao?: number;
  gatilho?: string;
  jaccard?: number;
};

export type Recomendada = {
  posicao: number;
  atividade: string;
  nome: string;
  codigo?: string;
  met?: number;
  metEstimado?: boolean;
  categoria?: string;
  grupo?: string;
  custoMensal?: number;
  jaPratica: boolean;
  intensidade: string | null;
  score: number;
  componentes: Record<"objetivos" | "local" | "equipamento" | "similares" | "combina", number>;
  detalhes: {
    objetivos: string[];
    locais: string[];
    equipamento_faltando: string[];
    similares: { usuario: string; jaccard: number }[];
    combina_com: string[];
  };
  plano_semanal_min: [number, number] | null;
  plano_nota: string;
  caminhos: string[][];
  arestas: Aresta[];
  arestas_inferidas: Aresta[];
};

export type Motivo = { filtro: string; motivo: string; regra: string; via?: string; fonte?: string };
export type Descartada = { atividade: string; nome: string; codigo?: string; met?: number; motivos: Motivo[]; caminhos: string[][] };
export type Similar = {
  atividade: string;
  nome: string;
  codigo?: string;
  met?: number;
  categoria?: string;
  somaJaccard: number;
  via: { usuario: string; nome: string; jaccard: number }[];
  caminhos: string[][];
};

export type Passo = { iteracao: number; regra: string; comando: string; nome: string; criados: number; ms: number };
export type Trace = {
  quando: string;
  usuario: string | null;
  iteracoes: number;
  ponto_fixo: boolean;
  total_criados: number;
  ms_total: number;
  removidas_antes: number;
  por_regra: Record<string, { criados: number; ms: number }>;
  passos: Passo[];
};

export type Consulta = { nome: string; cypher: string; parametros: Record<string, unknown>; linhas: number; ms: number };

export type Subgrafo = {
  nodes: { data: { id: string; label: string; rotulo: string; papel?: string } }[];
  edges: { data: { id: string; source: string; target: string; tipo: string; origem: string; regra?: string } }[];
};

export type Resposta = {
  usuario: string;
  usuario_info: Usuario;
  perfil_seed: string;
  modo_q5: boolean;
  pesos: Pesos;
  diversidade: boolean;
  total_candidatas: number;
  recomendadas: Recomendada[];
  omitidas_por_diversidade: { atividade: string; nome: string; score: number; motivo: string }[];
  descartadas: Descartada[];
  similares: Similar[];
  subgrafo: Subgrafo;
  motor_usuario: Trace | null;
  consultas: Consulta[];
};
