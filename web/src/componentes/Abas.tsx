import { useEffect, useState } from "react";
import { api, CORES_REGRA } from "../api";
import type { Consulta, Resposta, Trace } from "../tipos";
import { SeloRegra } from "./Recomendacoes";

type Props = {
  resposta: Resposta | null;
  trace: Trace | null;
  onTrace: (t: Trace) => void;
  onBaseMudou: () => void;
  perfilSeed: string;
};

const ABAS = ["Raciocínio", "Consultas", "Base", "Comparar com Q5"] as const;

/** Valor JS → literal Cypher. O `:params` do Neo4j Browser avalia um mapa Cypher, que não aceita chaves entre aspas. */
export function literalCypher(v: unknown): string {
  if (v === null || v === undefined) return "null";
  if (typeof v === "string") return JSON.stringify(v);
  if (typeof v === "number") return Number.isFinite(v) ? String(v) : "null";
  if (typeof v === "boolean") return String(v);
  if (Array.isArray(v)) return `[${v.map(literalCypher).join(", ")}]`;
  if (typeof v === "object") {
    const pares = Object.entries(v as Record<string, unknown>).map(([k, x]) => {
      const chave = /^[A-Za-z_][A-Za-z0-9_]*$/.test(k) ? k : `\`${k.replace(/`/g, "``")}\``;
      return `${chave}: ${literalCypher(x)}`;
    });
    return `{${pares.join(", ")}}`;
  }
  return JSON.stringify(String(v));
}

function TabelaTrace({ t }: { t: Trace }) {
  const regras = Object.keys(t.por_regra);
  const iters = Array.from({ length: t.iteracoes }, (_, i) => i + 1);
  return (
    <>
      <p>
        {t.ponto_fixo ? "Ponto fixo" : "Limite de iterações"} em {t.iteracoes} iterações: {t.total_criados} fatos criados em{" "}
        {t.ms_total} ms{t.usuario ? ` (R5 e R6 restritas a ${t.usuario})` : ""}.
        {t.removidas_antes > 0 && ` ${t.removidas_antes} inferências anteriores apagadas antes.`}
      </p>
      <div className="rolagem-x">
        <table className="trace">
          <thead>
            <tr>
              <th>Regra</th>
              {iters.map((i) => (
                <th key={i}>Iteração {i}</th>
              ))}
              <th>Total</th>
            </tr>
          </thead>
          <tbody>
            {regras.map((r) => (
              <tr key={r}>
                <th style={{ color: CORES_REGRA[r] }}>
                  {r} <small>{t.passos.find((p) => p.regra === r)?.nome}</small>
                </th>
                {iters.map((i) => {
                  const ps = t.passos.filter((p) => p.regra === r && p.iteracao === i);
                  const n = ps.reduce((s, p) => s + p.criados, 0);
                  const ms = ps.reduce((s, p) => s + p.ms, 0);
                  return (
                    <td key={i} className={n === 0 ? "zero" : ""} title={ps.map((p) => `${p.comando}: ${p.criados} (${p.ms} ms)`).join("\n")}>
                      {n} <small>{ms.toFixed(0)} ms</small>
                    </td>
                  );
                })}
                <td>
                  <strong>{t.por_regra[r].criados}</strong>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

type Fato = { de: string; de_nome?: string; tipo: string; para: string; para_nome?: string; regra: string; iteracao: number; via?: string; fonte?: string };

function Raciocinio({ resposta, trace, onTrace }: Pick<Props, "resposta" | "trace" | "onTrace">) {
  const [regra, setRegra] = useState("");
  const [fatos, setFatos] = useState<Fato[]>([]);
  const [rodando, setRodando] = useState(false);
  const usuario = resposta?.usuario;
  useEffect(() => {
    const q = new URLSearchParams({ limite: "300" });
    if (regra) q.set("regra", regra);
    if (usuario && (regra === "R5" || regra === "R6" || regra === "")) q.set("usuario", usuario);
    api.get<Fato[]>(`/motor/fatos?${q}`).then(setFatos).catch(() => setFatos([]));
  }, [regra, usuario, trace]);

  return (
    <div>
      <div className="acoes">
        <button
          type="button"
          disabled={rodando}
          onClick={async () => {
            setRodando(true);
            try {
              onTrace(await api.post<Trace>("/motor/executar?limpar=true"));
            } finally {
              setRodando(false);
            }
          }}
        >
          {rodando ? "Rodando…" : "Rodar o motor do zero"}
        </button>
        <span className="dica">Apaga as arestas inferidas e roda R1–R6 até nenhuma regra criar fato novo.</span>
      </div>
      {resposta?.motor_usuario && (
        <>
          <h4>Motor para o perfil temporário</h4>
          <TabelaTrace t={resposta.motor_usuario} />
        </>
      )}
      <h4>Última execução completa</h4>
      {trace ? <TabelaTrace t={trace} /> : <p className="dica">O motor ainda não rodou nesta instância da API.</p>}
      <h4>
        Fatos inferidos{" "}
        <select value={regra} onChange={(e) => setRegra(e.target.value)} aria-label="Filtrar por regra">
          <option value="">sobre este usuário (todas as regras)</option>
          {Object.keys(CORES_REGRA).map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>
      </h4>
      <div className="rolagem">
        <table className="arestas">
          <tbody>
            {fatos.map((f, i) => (
              <tr key={i}>
                <td>
                  <SeloRegra a={{ origem: "inferida", regra: f.regra }} />
                </td>
                <td className="num">it {f.iteracao}</td>
                <td>
                  {f.de_nome ?? f.de} <em>{f.tipo}</em> {f.para_nome ?? f.para}
                </td>
                <td className="via">
                  {f.via && <>via {f.via}</>}
                  {f.fonte && <span className="fonte"> · {f.fonte}</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {fatos.length === 0 && <p className="dica">Nenhum fato para este filtro.</p>}
      </div>
    </div>
  );
}

function Consultas({ consultas }: { consultas: Consulta[] }) {
  const [copiado, setCopiado] = useState<number | null>(null);
  if (!consultas.length) return <p className="dica">As consultas aparecem depois da primeira recomendação.</p>;
  const total = consultas.reduce((s, c) => s + c.ms, 0);
  return (
    <div>
      <p>
        {consultas.length} consultas Cypher nesta requisição, {total.toFixed(1)} ms no total. Para rodar no Neo4j Browser
        (localhost:7474), use o botão abaixo e cole tudo no editor: a primeira linha define os parâmetros com <code>:params</code>.
      </p>
      {consultas.map((c, i) => (
        <details key={i} className="consulta" open={c.nome === "recomendar"}>
          <summary>
            <strong>{c.nome}</strong> <span className="meta">{c.linhas} linhas · {c.ms} ms</span>
          </summary>
          <div className="acoes">
            <button
              type="button"
              onClick={() => {
                const params = `:params ${literalCypher(c.parametros)};`;
                navigator.clipboard?.writeText(`${params}\n\n${c.cypher}`);
                setCopiado(i);
                setTimeout(() => setCopiado(null), 1500);
              }}
            >
              {copiado === i ? "Copiado" : "Copiar com parâmetros"}
            </button>
          </div>
          <pre className="cypher">{c.cypher}</pre>
          <pre className="params">{JSON.stringify(c.parametros, null, 1)}</pre>
        </details>
      ))}
    </div>
  );
}

type Estat = {
  nos: { rotulo: string; n: number }[];
  arestas: { tipo: string; origem: string; n: number }[];
  totais: Record<string, number>;
  inferidas_por_regra: { regra: string; n: number }[];
};
type Verif = { ok: boolean; verificacoes: { id: string; nome: string; q5: string; efeito: string; ok: boolean; violacoes: Record<string, unknown>[]; constraints?: string[] }[] };

function Base({ onBaseMudou, onTrace, perfilSeed }: Pick<Props, "onBaseMudou" | "onTrace" | "perfilSeed">) {
  const [est, setEst] = useState<Estat | null>(null);
  const [ver, setVer] = useState<Verif | null>(null);
  const [cob, setCob] = useState("");
  const [ocupado, setOcupado] = useState<string | null>(null);
  const [rodarMotor, setRodarMotor] = useState(true);
  const atualizar = () => {
    api.get<Estat>("/estatisticas").then(setEst);
    api.get<Verif>("/consistencia").then(setVer);
  };
  useEffect(() => {
    atualizar();
    api.get<{ markdown: string }>("/cobertura").then((r) => setCob(r.markdown));
  }, [perfilSeed]);

  const acao = async (nome: string, f: () => Promise<unknown>, mudaBase = true) => {
    setOcupado(nome);
    try {
      await f();
      if (mudaBase) onBaseMudou();
      atualizar();
    } finally {
      setOcupado(null);
    }
  };
  const tipos = est ? Array.from(new Set(est.arestas.map((a) => a.tipo))) : [];
  const n = (t: string, o: string) => est?.arestas.find((a) => a.tipo === t && a.origem === o)?.n ?? 0;

  return (
    <div className="base">
      <div className="acoes">
        {(["q5", "completo"] as const).map((p) => (
          <button key={p} type="button" disabled={!!ocupado} onClick={() => acao(`seed ${p}`, () => api.post(`/seed/reset?perfil=${p}&rodar_motor=${rodarMotor}`))}>
            {ocupado === `seed ${p}` ? "Carregando…" : `Recarregar ${p}`}
          </button>
        ))}
        <label className="chave">
          <input type="checkbox" checked={rodarMotor} onChange={(e) => setRodarMotor(e.target.checked)} /> rodar o motor depois de carregar
        </label>
        <button type="button" disabled={!!ocupado} onClick={() => acao("motor", async () => onTrace(await api.post<Trace>("/motor/executar?limpar=true")))}>
          Rodar o motor
        </button>
        <button type="button" disabled={!!ocupado} onClick={() => acao("inc", () => api.post("/teste/inconsistencia"))}>
          Injetar inconsistência
        </button>
        <button type="button" disabled={!!ocupado} onClick={() => acao("rem", () => api.del("/teste/inconsistencia"))}>
          Remover inconsistência
        </button>
        <button type="button" disabled={!!ocupado} onClick={() => acao("tmp", () => api.post("/teste/limpar-temporarios"), false)}>
          Limpar perfis temporários
        </button>
      </div>

      {est && (
        <div className="duas">
          <div>
            <h4>Arestas: {est.totais.declarada} declaradas · {est.totais.marcacao} marcadas · {est.totais.inferida} inferidas</h4>
            <table className="numeros">
              <thead>
                <tr>
                  <th>Tipo</th>
                  <th>Declaradas</th>
                  <th>Marcadas</th>
                  <th>Inferidas</th>
                </tr>
              </thead>
              <tbody>
                {tipos.map((t) => (
                  <tr key={t}>
                    <td>{t}</td>
                    <td>{n(t, "declarada") || ""}</td>
                    <td>{n(t, "marcacao") || ""}</td>
                    <td>{n(t, "inferida") || ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <h4>Nós</h4>
            <table className="numeros">
              <tbody>
                {est.nos.map((x) => (
                  <tr key={x.rotulo}>
                    <td>{x.rotulo}</td>
                    <td>{x.n}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <h4>Inferidas por regra</h4>
            <p>
              {est.inferidas_por_regra.map((r) => (
                <span key={r.regra} className="selo" style={{ borderColor: CORES_REGRA[r.regra], color: CORES_REGRA[r.regra] }}>
                  {r.regra}: {r.n}
                </span>
              ))}
            </p>
          </div>
        </div>
      )}

      {ver && (
        <>
          <h4>Consistência {ver.ok ? "— tudo certo" : "— há violações"}</h4>
          <ul className="verificacoes">
            {ver.verificacoes.map((v) => (
              <li key={v.id} className={v.ok ? "ok" : "falha"}>
                <strong>
                  {v.id} {v.nome}
                </strong>{" "}
                <span className="meta">
                  Q5: {v.q5} · efeito: {v.efeito}
                </span>
                {v.constraints && <div className="meta">Constraints: {v.constraints.join(", ")}</div>}
                {v.ok ? (
                  <div>Nenhuma violação.</div>
                ) : (
                  <ul>
                    {v.violacoes.slice(0, 10).map((x, i) => (
                      <li key={i}>
                        <code>{JSON.stringify(x)}</code>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {cob && (
        <details>
          <summary>Cobertura da marcação por palavra-chave</summary>
          <pre className="markdown">{cob}</pre>
        </details>
      )}
    </div>
  );
}

type Comparacao = {
  perfil_seed: string;
  todos_iguais: boolean;
  usuarios: { usuario: string; nome: string; iguais: boolean; q5: { nome: string; score: number }[]; kg: { nome: string; score: number; codigo?: string }[] }[];
  e2: null | { hermit_total: number; kg_total: number; iguais: number; so_hermit: unknown[]; so_kg: unknown[]; implicitas_no_hermit: { de: string; tipo: string; para: string; motivo: string }[]; ignorados_owl: unknown[] };
};

function Comparar({ perfilSeed }: { perfilSeed: string }) {
  const [c, setC] = useState<Comparacao | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  useEffect(() => {
    api.get<Comparacao>("/comparar/q5").then(setC).catch((e) => setErro(e.message));
  }, [perfilSeed]);
  if (erro) return <p className="aviso-erro">{erro}</p>;
  if (!c) return <p className="dica">Comparando…</p>;
  return (
    <div>
      <p>
        Base atual: <strong>{c.perfil_seed}</strong>, modo Q5, top 3.{" "}
        {c.perfil_seed === "q5"
          ? c.todos_iguais
            ? "O KG reproduz exatamente a Q5 (experimento E1)."
            : "Há diferenças em relação à Q5."
          : "No perfil completo as atividades são as do Compendium, então os nomes diferem por construção (experimento E7). Carregue o perfil q5 para o E1."}
      </p>
      <table className="comparacao">
        <thead>
          <tr>
            <th>Usuário</th>
            <th>Q5 (Owlready2 + HermiT)</th>
            <th>KG (Neo4j + regras Cypher)</th>
          </tr>
        </thead>
        <tbody>
          {c.usuarios.map((u) => (
            <tr key={u.usuario} className={u.iguais ? "igual" : "diferente"}>
              <th>{u.nome}</th>
              <td>
                <ol>
                  {u.q5.map((x, i) => (
                    <li key={i}>
                      {x.nome} ({x.score})
                    </li>
                  ))}
                </ol>
              </td>
              <td>
                <ol>
                  {u.kg.map((x, i) => (
                    <li key={i} className={u.q5[i] && u.q5[i].nome === x.nome && u.q5[i].score === x.score ? "" : "dif"}>
                      {x.nome} ({x.score})
                    </li>
                  ))}
                </ol>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {c.e2 && (
        <>
          <h4>E2 — mesmas inferências</h4>
          <p>
            O HermiT deduziu {c.e2.hermit_total} fatos (atividades.owl − atividades_declarado.owl); o motor deduziu {c.e2.kg_total}.{" "}
            <strong>{c.e2.iguais} iguais</strong>, {c.e2.so_hermit.length} só no HermiT, {c.e2.so_kg.length} só no KG.{" "}
            {c.e2.ignorados_owl.length} triplas de <code>objetivoAtendidoPor</code> ignoradas (inversa, dispensável no grafo).
          </p>
          {c.e2.implicitas_no_hermit.length > 0 && (
            <ul>
              {c.e2.implicitas_no_hermit.map((f, i) => (
                <li key={i}>
                  {f.de} <em>{f.tipo}</em> {f.para} — {f.motivo}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

export function Abas({ resposta, trace, onTrace, onBaseMudou, perfilSeed }: Props) {
  const [aba, setAba] = useState<(typeof ABAS)[number]>("Raciocínio");
  return (
    <div className="abas">
      <div role="tablist" className="abas-lista">
        {ABAS.map((a) => (
          <button key={a} role="tab" type="button" aria-selected={aba === a} className={aba === a ? "on" : ""} onClick={() => setAba(a)}>
            {a}
            {a === "Consultas" && resposta ? ` (${resposta.consultas.length})` : ""}
          </button>
        ))}
      </div>
      <div role="tabpanel" className="abas-painel">
        {aba === "Raciocínio" && <Raciocinio resposta={resposta} trace={trace} onTrace={onTrace} />}
        {aba === "Consultas" && <Consultas consultas={resposta?.consultas ?? []} />}
        {aba === "Base" && <Base onBaseMudou={onBaseMudou} onTrace={onTrace} perfilSeed={perfilSeed} />}
        {aba === "Comparar com Q5" && <Comparar perfilSeed={perfilSeed} />}
      </div>
    </div>
  );
}
