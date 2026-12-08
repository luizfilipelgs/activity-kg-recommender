import { useState } from "react";
import { CORES_COMPONENTE, CORES_REGRA, ROTULO_COMPONENTE } from "../api";
import type { Aresta, Recomendada, Resposta } from "../tipos";

const ORDEM = ["objetivos", "local", "similares", "combina"] as const;

/** Barra do score: componentes positivos à direita do zero, penalidade de equipamento à esquerda. */
const NEG_MAX = 1.5; // espaço reservado à esquerda do zero para a penalidade de equipamento

function BarraScore({ r, escala }: { r: Recomendada; escala: number }) {
  const neg = Math.abs(Math.min(0, r.componentes.equipamento));
  const pct = (v: number) => `${(v / escala) * 100}%`;
  const titulo = Object.entries(r.componentes)
    .filter(([, v]) => v !== 0)
    .map(([k, v]) => `${ROTULO_COMPONENTE[k]}: ${v > 0 ? "+" : ""}${v}`)
    .join("\n");
  return (
    <div className="barra" title={titulo} aria-label={`Score ${r.score}. ${titulo.replace(/\n/g, "; ")}`}>
      <div className="barra-neg" style={{ flexBasis: `${(NEG_MAX / (escala + NEG_MAX)) * 100}%` }}>
        {neg > 0 && <span style={{ width: `${Math.min(1, neg / NEG_MAX) * 100}%`, background: CORES_COMPONENTE.equipamento }} />}
      </div>
      <div className="barra-zero" />
      <div className="barra-pos">
        {ORDEM.map((k) =>
          r.componentes[k] > 0 ? (
            <span key={k} style={{ width: pct(r.componentes[k]), background: CORES_COMPONENTE[k] }} />
          ) : null,
        )}
      </div>
    </div>
  );
}

export function SeloRegra({ a }: { a: Pick<Aresta, "origem" | "regra" | "gatilho" | "fonte"> }) {
  if (a.origem === "inferida" && a.regra)
    return (
      <span className="selo" style={{ borderColor: CORES_REGRA[a.regra] ?? "#888", color: CORES_REGRA[a.regra] ?? "#555" }}>
        {a.regra}
      </span>
    );
  if (a.origem === "marcacao") return <span className="selo marcacao" title={`palavra-chave: ${a.gatilho}`}>marcação</span>;
  return <span className="selo declarada">declarada</span>;
}

function Justificativa({ r }: { r: Recomendada }) {
  const relevantes = r.arestas.filter((a) => !["TEM_NIVEL"].includes(a.tipo));
  return (
    <div className="justificativa">
      <h4>Caminhos no grafo</h4>
      <ul className="caminhos">
        {r.caminhos
          .filter((c) => c[0].startsWith("usr_"))
          .map((c, i) => (
            <li key={i}>
              {c.map((p, j) => (j % 2 === 1 ? <em key={j}> {p} </em> : <code key={j}>{p}</code>))}
            </li>
          ))}
      </ul>
      <h4>Arestas usadas</h4>
      <table className="arestas">
        <tbody>
          {relevantes.map((a, i) => (
            <tr key={i}>
              <td>
                <SeloRegra a={a} />
              </td>
              <td>
                {a.de_nome ?? a.de} <em>{a.tipo}</em> {a.para_nome ?? a.para}
              </td>
              <td className="via">
                {a.via && <>via {a.via}</>}
                {a.gatilho && <>“{a.gatilho}”</>}
                {a.fonte && <span className="fonte"> · {a.fonte}</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Cartao({ r, escala, foco, onFoco }: { r: Recomendada; escala: number; foco: boolean; onFoco: () => void }) {
  const [aberto, setAberto] = useState(false);
  return (
    <li className={`rec ${foco ? "foco" : ""}`}>
      <button type="button" className="rec-cabeca" onClick={onFoco} aria-pressed={foco}>
        <span className="pos">{r.posicao}</span>
        <span className="rec-nome">
          <strong>{r.nome}</strong>
          <span className="meta">
            {r.codigo && <span className="codigo">{r.codigo}</span>}
            {r.met != null && (
              <span>
                MET {r.met}
                {r.metEstimado && <abbr title="MET estimado no Compendium">*</abbr>}
              </span>
            )}
            {r.intensidade && <span className={`intens ${r.intensidade.replace(" ", "-").toLowerCase()}`}>{r.intensidade}</span>}
            {r.categoria && <span>{r.categoria}</span>}
            {r.custoMensal != null && <span>R$ {r.custoMensal}/mês</span>}
            {r.jaPratica && <span className="ja">já pratica</span>}
          </span>
        </span>
        <span className="score">{r.score}</span>
      </button>
      <BarraScore r={r} escala={escala} />
      <p className="porque">
        {r.detalhes.objetivos.length > 0 && <>Atende {r.detalhes.objetivos.join(" e ").toLowerCase()}. </>}
        {r.detalhes.locais.length > 0 && <>Feita em {r.detalhes.locais.join(", ")}. </>}
        {r.detalhes.equipamento_faltando.length > 0 && <>Falta {r.detalhes.equipamento_faltando.join(", ").toLowerCase()}. </>}
        {r.detalhes.similares.length > 0 && (
          <>Praticada por {r.detalhes.similares.map((s) => `${s.usuario} (J=${s.jaccard})`).join(", ")}. </>
        )}
        {r.detalhes.combina_com.length > 0 && <>Combina com {r.detalhes.combina_com.join(", ")}. </>}
      </p>
      <p className="plano">
        {r.plano_semanal_min ? (
          <>
            Plano semanal: <strong>{r.plano_semanal_min[0]}–{r.plano_semanal_min[1]} min</strong> <small>({r.plano_nota})</small>
          </>
        ) : (
          <small>{r.plano_nota}</small>
        )}
      </p>
      <button type="button" className="link" onClick={() => setAberto(!aberto)} aria-expanded={aberto}>
        {aberto ? "Esconder a justificativa" : `Ver a justificativa (${r.arestas_inferidas.length} arestas inferidas)`}
      </button>
      {aberto && <Justificativa r={r} />}
    </li>
  );
}

export function Recomendacoes({
  resposta,
  carregando,
  foco,
  onFoco,
}: {
  resposta: Resposta | null;
  carregando: boolean;
  foco: string | null;
  onFoco: (id: string | null) => void;
}) {
  const [todasDescartadas, setTodasDescartadas] = useState(false);
  if (!resposta) return <p className="vazio">{carregando ? "Calculando…" : "Escolha um usuário para ver as recomendações."}</p>;
  const escala = Math.max(4, ...resposta.recomendadas.map((r) => r.score + Math.abs(Math.min(0, r.componentes.equipamento)))) + 1;
  const desc = todasDescartadas ? resposta.descartadas : resposta.descartadas.slice(0, 8);
  const alterna = (id: string) => onFoco(foco === id ? null : id);
  const u = resposta.usuario_info;

  return (
    <div className={`resultado ${carregando ? "recalculando" : ""}`}>
      <div className="resumo">
        <h2>
          Para {u.nome}
          {resposta.modo_q5 && <span className="tag">modo Q5</span>}
        </h2>
        <p>
          {resposta.total_candidatas} candidatas pela regra R5 · {resposta.descartadas.length} descartadas pelos filtros ·{" "}
          {resposta.recomendadas.length} recomendadas{resposta.diversidade ? " com diversidade" : ""}
        </p>
        <ul className="legenda">
          {(["objetivos", "local", "similares", "combina", "equipamento"] as const).map((k) => (
            <li key={k}>
              <i style={{ background: CORES_COMPONENTE[k] }} /> {ROTULO_COMPONENTE[k]} ({resposta.pesos[k === "objetivos" ? "objetivo" : k]})
            </li>
          ))}
        </ul>
      </div>

      {resposta.recomendadas.length === 0 ? (
        <p className="vazio">
          Nenhuma atividade passou. Escolha ao menos um objetivo (a regra R5 liga o usuário às atividades que atendem seus objetivos)
          ou afrouxe os filtros.
        </p>
      ) : (
        <ol className="recs">
          {resposta.recomendadas.map((r) => (
            <Cartao key={r.atividade} r={r} escala={escala} foco={foco === r.atividade} onFoco={() => alterna(r.atividade)} />
          ))}
        </ol>
      )}

      <div className="duas">
        <div>
          <h3>Similares</h3>
          {resposta.similares.length === 0 ? (
            <p className="dica">Sem usuários similares (Jaccard ≥ 0,2 sobre o histórico). Adicione atividades em “Já pratica”.</p>
          ) : (
            <ul className="lista-simples">
              {resposta.similares.map((s) => (
                <li key={s.atividade} className={foco === s.atividade ? "foco" : ""}>
                  <button type="button" className="link-linha" onClick={() => alterna(s.atividade)}>
                    <strong>{s.nome}</strong>
                    <span className="meta">
                      {s.via.map((v) => `${v.nome} J=${v.jaccard}`).join(", ")} · soma {s.somaJaccard}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h3>Descartadas</h3>
          {resposta.descartadas.length === 0 ? (
            <p className="dica">Nenhuma candidata foi vetada.</p>
          ) : (
            <ul className="lista-simples">
              {desc.map((d) => (
                <li key={d.atividade} className={`desc ${foco === d.atividade ? "foco" : ""}`}>
                  <button type="button" className="link-linha" onClick={() => alterna(d.atividade)}>
                    <strong>{d.nome}</strong>
                    {d.motivos.map((m, i) => (
                      <span key={i} className="motivo">
                        {m.motivo}
                        <SeloRegra a={{ origem: m.regra?.startsWith("R") ? "inferida" : "declarada", regra: m.regra }} />
                        {m.via && <span className="via"> via {m.via}</span>}
                        {m.fonte && <span className="fonte"> · {m.fonte}</span>}
                      </span>
                    ))}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {resposta.descartadas.length > 8 && (
            <button type="button" className="link" onClick={() => setTodasDescartadas(!todasDescartadas)}>
              {todasDescartadas ? "Mostrar menos" : `Mostrar todas as ${resposta.descartadas.length}`}
            </button>
          )}
        </div>
      </div>
      {resposta.omitidas_por_diversidade.length > 0 && (
        <details className="omitidas">
          <summary>{resposta.omitidas_por_diversidade.length} omitidas pela diversidade</summary>
          <ul>
            {resposta.omitidas_por_diversidade.map((o) => (
              <li key={o.atividade}>
                {o.nome} ({o.score}) — {o.motivo}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
