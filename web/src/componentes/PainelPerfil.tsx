import { useEffect, useState } from "react";
import { api, ROTULO_COMPONENTE } from "../api";
import type { Catalogo, Filtros, Item, Pesos, Usuario } from "../tipos";

/** Valor do seletor de usuário para começar um perfil do zero. */
export const NOVO_PERFIL = "__novo__";

export type FormPerfil = {
  nome: string;
  nivel: string;
  objetivos: string[];
  restricoes: string[];
  locais: string[];
  equipamentos: string[];
  praticas: { id: string; nome: string }[];
};

type Props = {
  catalogo: Catalogo;
  usuarios: Usuario[];
  selecionado: string;
  onUsuario: (id: string) => void;
  form: FormPerfil;
  onForm: (f: FormPerfil) => void;
  modificado: boolean;
  novo: boolean;
  onRestaurar: () => void;
  pesos: Pesos;
  onPesos: (p: Pesos) => void;
  filtros: Filtros;
  onFiltros: (f: Filtros) => void;
  modoQ5: boolean;
  onModoQ5: (v: boolean) => void;
  limite: number;
  onLimite: (n: number) => void;
};

function Chips({ itens, marcados, onTroca, nome }: { itens: Item[]; marcados: string[]; onTroca: (v: string[]) => void; nome: string }) {
  return (
    <div className="chips" role="group" aria-label={nome}>
      {itens.map((i) => {
        const on = marcados.includes(i.id);
        return (
          <button
            key={i.id}
            type="button"
            className={`chip ${on ? "on" : ""}`}
            aria-pressed={on}
            onClick={() => onTroca(on ? marcados.filter((x) => x !== i.id) : [...marcados, i.id])}
          >
            {i.nome}
          </button>
        );
      })}
    </div>
  );
}

function BuscaPratica({ onAdicionar }: { onAdicionar: (a: { id: string; nome: string }) => void }) {
  const [busca, setBusca] = useState("");
  const [res, setRes] = useState<{ id: string; nome: string; codigo?: string }[]>([]);
  useEffect(() => {
    if (busca.trim().length < 2) {
      setRes([]);
      return;
    }
    const t = setTimeout(() => {
      api.get<{ id: string; nome: string; codigo?: string }[]>(`/atividades?busca=${encodeURIComponent(busca)}&limite=8`)
        .then(setRes)
        .catch(() => setRes([]));
    }, 250);
    return () => clearTimeout(t);
  }, [busca]);
  return (
    <div className="busca">
      <input
        type="search"
        placeholder="Adicionar atividade praticada…"
        value={busca}
        onChange={(e) => setBusca(e.target.value)}
        aria-label="Buscar atividade para o histórico"
      />
      {res.length > 0 && (
        <ul className="busca-res">
          {res.map((r) => (
            <li key={r.id}>
              <button
                type="button"
                onClick={() => {
                  onAdicionar({ id: r.id, nome: r.nome });
                  setBusca("");
                }}
              >
                {r.codigo && <span className="codigo">{r.codigo}</span>} {r.nome}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function PainelPerfil(p: Props) {
  const { catalogo, form, onForm } = p;
  const set = <K extends keyof FormPerfil>(k: K, v: FormPerfil[K]) => onForm({ ...form, [k]: v });
  const sinteticos = p.usuarios.filter((u) => u.fonte !== "q5");
  const daQ5 = p.usuarios.filter((u) => u.fonte === "q5");

  return (
    <div className="perfil">
      <div className="bloco">
        <label htmlFor="usuario" className="rotulo">Usuário</label>
        <select id="usuario" value={p.selecionado} onChange={(e) => p.onUsuario(e.target.value)}>
          <option value={NOVO_PERFIL}>Novo perfil (em branco)</option>
          <optgroup label="Da Q5">
            {daQ5.map((u) => (
              <option key={u.id} value={u.id}>{u.nome}, {u.idade}</option>
            ))}
          </optgroup>
          {sinteticos.length > 0 && (
            <optgroup label="Sintéticos (fictícios)">
              {sinteticos.map((u) => (
                <option key={u.id} value={u.id}>{u.nome}, {u.idade}</option>
              ))}
            </optgroup>
          )}
        </select>
        {p.novo ? (
          <>
            <label htmlFor="nome-perfil" className="rotulo pequeno">Nome</label>
            <input
              id="nome-perfil"
              type="text"
              value={form.nome}
              maxLength={60}
              onChange={(e) => set("nome", e.target.value)}
            />
            <p className="estado-perfil modificado">
              Perfil novo: vira um usuário temporário no grafo e o motor roda só para ele. Marque ao menos um objetivo.{" "}
              {p.modificado && (
                <button type="button" className="link" onClick={p.onRestaurar}>Limpar</button>
              )}
            </p>
          </>
        ) : p.modificado ? (
          <p className="estado-perfil modificado">
            Perfil modificado: vira um usuário temporário no grafo e o motor roda só para ele.{" "}
            <button type="button" className="link" onClick={p.onRestaurar}>Voltar ao original</button>
          </p>
        ) : (
          <p className="estado-perfil">Mude qualquer campo para testar um perfil novo.</p>
        )}
      </div>

      <div className="bloco">
        <span className="rotulo">Nível de condicionamento</span>
        <div className="segmentado" role="radiogroup" aria-label="Nível">
          {catalogo.niveis.map((n) => (
            <button
              key={n.id}
              type="button"
              role="radio"
              aria-checked={form.nivel === n.id}
              className={form.nivel === n.id ? "on" : ""}
              onClick={() => set("nivel", n.id)}
            >
              {n.nome}
            </button>
          ))}
        </div>
      </div>

      <div className="bloco">
        <span className="rotulo">Objetivos</span>
        <Chips nome="Objetivos" itens={catalogo.objetivos} marcados={form.objetivos} onTroca={(v) => set("objetivos", v)} />
      </div>

      <div className="bloco">
        <span className="rotulo">Restrições</span>
        <Chips nome="Restrições" itens={catalogo.restricoes} marcados={form.restricoes} onTroca={(v) => set("restricoes", v)} />
      </div>

      <div className="bloco">
        <span className="rotulo">Local preferido</span>
        <Chips nome="Local preferido" itens={catalogo.locais} marcados={form.locais} onTroca={(v) => set("locais", v)} />
      </div>

      <div className="bloco">
        <span className="rotulo">Equipamentos que possui</span>
        <Chips nome="Equipamentos" itens={catalogo.equipamentos} marcados={form.equipamentos} onTroca={(v) => set("equipamentos", v)} />
      </div>

      <div className="bloco">
        <span className="rotulo">Já pratica</span>
        {form.praticas.length === 0 && <p className="dica">Nenhuma. Sem histórico, a lista de similares fica vazia.</p>}
        <ul className="praticas">
          {form.praticas.map((a) => (
            <li key={a.id}>
              <span>{a.nome}</span>
              <button type="button" className="x" aria-label={`Remover ${a.nome}`} onClick={() => set("praticas", form.praticas.filter((x) => x.id !== a.id))}>
                ×
              </button>
            </li>
          ))}
        </ul>
        <BuscaPratica onAdicionar={(a) => !form.praticas.some((x) => x.id === a.id) && set("praticas", [...form.praticas, a])} />
      </div>

      <details className="bloco" open>
        <summary>Filtros opcionais</summary>
        <label className="linha">
          <span>Orçamento mensal (R$)</span>
          <input
            type="number"
            min={0}
            step={10}
            placeholder="sem limite"
            value={p.filtros.orcamento ?? ""}
            onChange={(e) => p.onFiltros({ ...p.filtros, orcamento: e.target.value === "" ? null : Number(e.target.value) })}
          />
        </label>
        <label className="linha">
          <span>Intensidade máxima</span>
          <select
            value={p.filtros.intensidade_max}
            onChange={(e) => p.onFiltros({ ...p.filtros, intensidade_max: e.target.value as Filtros["intensidade_max"] })}
          >
            <option value="">sem limite</option>
            <option value="leve">leve (MET &lt; 3)</option>
            <option value="moderada">até moderada (MET &lt; 6)</option>
            <option value="vigorosa">até vigorosa (MET &lt; 9)</option>
          </select>
        </label>
        {catalogo.categorias.length > 0 && (
          <>
            <span className="rotulo pequeno">Categorias do Compendium</span>
            <Chips
              nome="Categorias"
              itens={catalogo.categorias.map((c) => ({ id: c.categoria, nome: `${c.categoria} (${c.n})` }))}
              marcados={p.filtros.categorias}
              onTroca={(v) => p.onFiltros({ ...p.filtros, categorias: v })}
            />
          </>
        )}
      </details>

      <details className="bloco" open>
        <summary>Pontuação</summary>
        <label className="chave">
          <input type="checkbox" checked={p.modoQ5} onChange={(e) => p.onModoQ5(e.target.checked)} />
          <span>
            Modo Q5 <small>zera similares e combinação, sem diversidade, top 3</small>
          </span>
        </label>
        {(Object.keys(p.pesos) as (keyof Pesos)[]).map((k) => {
          const desligado = p.modoQ5 && (k === "similares" || k === "combina");
          return (
            <label key={k} className={`linha peso peso-${k === "objetivo" ? "objetivos" : k}`}>
              <span>{ROTULO_COMPONENTE[k === "objetivo" ? "objetivos" : k]}</span>
              <input
                type="number"
                step={0.5}
                value={desligado ? 0 : p.pesos[k]}
                disabled={desligado}
                onChange={(e) => p.onPesos({ ...p.pesos, [k]: Number(e.target.value) })}
              />
            </label>
          );
        })}
        <label className="linha">
          <span>Quantas recomendar</span>
          <input type="number" min={1} max={50} value={p.limite} onChange={(e) => p.onLimite(Math.max(1, Number(e.target.value)))} />
        </label>
      </details>
    </div>
  );
}
