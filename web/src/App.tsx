import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import type { Catalogo, Filtros, Pesos, Resposta, Trace, Usuario } from "./tipos";
import { NOVO_PERFIL, PainelPerfil, type FormPerfil } from "./componentes/PainelPerfil";
import { Recomendacoes } from "./componentes/Recomendacoes";
import { Grafo } from "./componentes/Grafo";
import { Abas } from "./componentes/Abas";

const PESOS_INICIAIS: Pesos = { objetivo: 2, local: 1, equipamento: -0.5, similares: 1, combina: 0.5 };
const FILTROS_INICIAIS: Filtros = { orcamento: null, intensidade_max: "", categorias: [] };

function formDoUsuario(u: Usuario): FormPerfil {
  return {
    nome: u.nome,
    nivel: u.nivel ?? "niv_iniciante",
    objetivos: u.objetivos,
    restricoes: u.restricoes,
    locais: u.locais,
    equipamentos: u.equipamentos,
    praticas: u.praticas,
  };
}

const FORM_EM_BRANCO: FormPerfil = {
  nome: "Meu perfil",
  nivel: "niv_iniciante",
  objetivos: [],
  restricoes: [],
  locais: [],
  equipamentos: [],
  praticas: [],
};

const igual = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

export default function App() {
  const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
  const [usuarios, setUsuarios] = useState<Usuario[]>([]);
  const [selecionado, setSelecionado] = useState<string>("usr_ana");
  const [form, setForm] = useState<FormPerfil | null>(null);
  const [pesos, setPesos] = useState<Pesos>(PESOS_INICIAIS);
  const [filtros, setFiltros] = useState<Filtros>(FILTROS_INICIAIS);
  const [modoQ5, setModoQ5] = useState(false);
  const [limite, setLimite] = useState(10);
  const [resposta, setResposta] = useState<Resposta | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [foco, setFoco] = useState<string | null>(null);
  const [trace, setTrace] = useState<Trace | null>(null);
  const [versaoBase, setVersaoBase] = useState(0);
  const pedidoAtual = useRef(0);
  const selecionadoRef = useRef(selecionado);
  selecionadoRef.current = selecionado;

  const novo = selecionado === NOVO_PERFIL;
  const usuarioBase = usuarios.find((u) => u.id === selecionado) ?? null;
  const modificado = useMemo(
    () => !!form && (novo ? !igual(FORM_EM_BRANCO, form) : !!usuarioBase && !igual(formDoUsuario(usuarioBase), form)),
    [form, usuarioBase, novo],
  );

  // Carrega catálogo e usuários (e de novo a cada troca de seed)
  const carregarBase = useCallback(async () => {
    try {
      const [c, us] = await Promise.all([api.get<Catalogo>("/catalogo"), api.get<Usuario[]>("/usuarios")]);
      setCatalogo(c);
      setUsuarios(us);
      // Perfil novo: recomeça em branco (os ids do catálogo mudam entre os perfis do seed)
      if (selecionadoRef.current === NOVO_PERFIL) {
        setForm({ ...FORM_EM_BRANCO });
        api.get<Trace>("/motor/trace").then(setTrace).catch(() => setTrace(null));
        setErro(null);
        return;
      }
      const alvo = us.find((u) => u.id === selecionadoRef.current) ?? us[0];
      if (alvo) {
        setSelecionado(alvo.id);
        setForm(formDoUsuario(alvo));
      }
      api.get<Trace>("/motor/trace").then(setTrace).catch(() => setTrace(null));
      setErro(null);
    } catch (e) {
      setErro(`A API não respondeu. Confira se os containers estão de pé (docker compose ps). ${(e as Error).message}`);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    carregarBase();
  }, [carregarBase, versaoBase]);

  // Recalcula a recomendação a cada mudança (espera de 300 ms)
  useEffect(() => {
    if (!form || (!usuarioBase && !novo)) return;
    const id = ++pedidoAtual.current;
    const t = setTimeout(async () => {
      setCarregando(true);
      const corpo = {
        ...(novo || modificado
          ? {
              perfil: {
                nome: novo ? form.nome.trim() || FORM_EM_BRANCO.nome : `${form.nome} (modificado)`,
                nivel: form.nivel,
                objetivos: form.objetivos,
                restricoes: form.restricoes,
                locais: form.locais,
                equipamentos: form.equipamentos,
                praticas: form.praticas.map((p) => p.id),
              },
            }
          : { usuario: selecionado }),
        pesos,
        modo_q5: modoQ5,
        limite,
        filtros: { ...filtros, intensidade_max: filtros.intensidade_max || null },
      };
      try {
        const r = await api.post<Resposta>("/recomendar", corpo);
        if (id === pedidoAtual.current) {
          setResposta(r);
          setErro(null);
        }
      } catch (e) {
        if (id === pedidoAtual.current) setErro((e as Error).message);
      } finally {
        if (id === pedidoAtual.current) setCarregando(false);
      }
    }, 300);
    return () => clearTimeout(t);
  }, [form, pesos, filtros, modoQ5, limite, selecionado, modificado, usuarioBase, novo]);

  const escolherUsuario = (id: string) => {
    const u = usuarios.find((x) => x.id === id);
    setSelecionado(id);
    if (id === NOVO_PERFIL) setForm({ ...FORM_EM_BRANCO });
    else if (u) setForm(formDoUsuario(u));
    setFoco(null);
  };

  const trocarModoQ5 = (v: boolean) => {
    setModoQ5(v);
    setLimite(v ? 3 : 10);
  };

  const aposMudarBase = () => {
    setResposta(null);
    setFoco(null);
    setVersaoBase((v) => v + 1);
  };

  const perfilSeed = catalogo?.perfil_seed ?? "…";

  return (
    <div className="app">
      <header className="topo">
        <div className="marca">
          <h1>Recomendação de atividades físicas</h1>
          <p>Grafo de conhecimento no Neo4j · motor de regras Cypher · 2024 Adult Compendium + OMS 2020</p>
        </div>
        <div className="seed-escolha" role="group" aria-label="Perfil do seed">
          <span>Base carregada</span>
          {(["q5", "completo"] as const).map((p) => (
            <button
              key={p}
              className={perfilSeed === p ? "ativo" : ""}
              onClick={async () => {
                if (perfilSeed === p) return;
                setCarregando(true);
                try {
                  await api.post(`/seed/reset?perfil=${p}`);
                  trocarModoQ5(p === "q5");
                  aposMudarBase();
                } catch (e) {
                  setErro((e as Error).message);
                } finally {
                  setCarregando(false);
                }
              }}
            >
              {p === "q5" ? "Q5 (10 atividades)" : "Completo (Compendium)"}
            </button>
          ))}
        </div>
      </header>

      {erro && (
        <div className="aviso-erro" role="alert">
          {erro}
        </div>
      )}

      <main className="grade">
        <aside className="col-perfil">
          {catalogo && form && (
            <PainelPerfil
              catalogo={catalogo}
              usuarios={usuarios}
              selecionado={selecionado}
              onUsuario={escolherUsuario}
              form={form}
              onForm={setForm}
              modificado={modificado}
              novo={novo}
              onRestaurar={() => (novo ? setForm({ ...FORM_EM_BRANCO }) : usuarioBase && setForm(formDoUsuario(usuarioBase)))}
              pesos={pesos}
              onPesos={setPesos}
              filtros={filtros}
              onFiltros={setFiltros}
              modoQ5={modoQ5}
              onModoQ5={trocarModoQ5}
              limite={limite}
              onLimite={setLimite}
            />
          )}
        </aside>

        <section className="col-resultado" aria-busy={carregando}>
          <Recomendacoes resposta={resposta} carregando={carregando} foco={foco} onFoco={setFoco} />
        </section>

        <section className="col-grafo">
          <Grafo resposta={resposta} foco={foco} onFoco={setFoco} />
        </section>

        <section className="col-abas">
          <Abas
            resposta={resposta}
            trace={trace}
            onTrace={setTrace}
            onBaseMudou={aposMudarBase}
            perfilSeed={perfilSeed}
          />
        </section>
      </main>
    </div>
  );
}
