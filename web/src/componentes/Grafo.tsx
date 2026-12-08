import { useEffect, useMemo, useRef, useState } from "react";
import cytoscape, { type Core } from "cytoscape";
import { CORES_REGRA } from "../api";
import type { Resposta } from "../tipos";

const COR_ROTULO: Record<string, string> = {
  Usuario: "#1D2B36",
  Atividade: "#2F6F5E",
  Classe: "#E6ECEA",
  Objetivo: "#D9EDE4",
  Restricao: "#F6D8D5",
  NivelCondicionamento: "#E3E8F4",
  NivelImpacto: "#EDE6F5",
  Local: "#F3EBD5",
  Equipamento: "#ECEFF1",
};

const NOME_ROTULO: Record<string, string> = {
  Usuario: "Usuário",
  Atividade: "Atividade",
  Classe: "Classe",
  Objetivo: "Objetivo",
  Restricao: "Restrição",
  NivelCondicionamento: "Nível de condicionamento",
  NivelImpacto: "Nível de impacto",
  Local: "Local",
  Equipamento: "Equipamento",
};

const NOME_PAPEL: Record<string, string> = {
  usuario: "usuário da recomendação",
  recomendada: "recomendada",
  descartada: "descartada",
  similar: "praticada por usuário similar",
};

// Cores da legenda de nós, na ordem em que aparecem
const LEGENDA_NOS: { nome: string; cor: string; forma?: "classe" }[] = [
  { nome: "Usuário", cor: COR_ROTULO.Usuario },
  { nome: "Atividade recomendada", cor: COR_ROTULO.Atividade },
  { nome: "Descartada", cor: "#B42318" },
  { nome: "De similar", cor: "#C2185B" },
  { nome: "Classe", cor: COR_ROTULO.Classe, forma: "classe" },
  { nome: "Objetivo", cor: COR_ROTULO.Objetivo },
  { nome: "Restrição", cor: COR_ROTULO.Restricao },
  { nome: "Local", cor: COR_ROTULO.Local },
  { nome: "Nível", cor: COR_ROTULO.NivelCondicionamento },
  { nome: "Equipamento", cor: COR_ROTULO.Equipamento },
];

// Anéis da disposição concêntrica: usuário no centro, atributos, atividades, classes por fora
const ANEL: Record<string, number> = {
  Usuario: 5,
  Objetivo: 4,
  Restricao: 4,
  NivelCondicionamento: 4,
  Local: 4,
  Equipamento: 3,
  NivelImpacto: 3,
  Atividade: 2,
  Classe: 1,
};

type DadosAresta = Resposta["subgrafo"]["edges"][number]["data"] & {
  via?: string;
  iteracao?: number;
  gatilho?: string;
  jaccard?: number;
};

function descricaoOrigem(a: DadosAresta): string {
  if (a.origem === "inferida") {
    const partes = [`inferida pela ${a.regra ?? "regra"}`];
    if (a.iteracao != null) partes.push(`iteração ${a.iteracao}`);
    if (a.via) partes.push(`via ${a.via}`);
    return partes.join(", ");
  }
  if (a.origem === "marcacao") return a.gatilho ? `marcação pela palavra-chave “${a.gatilho}”` : "marcação por palavra-chave";
  return "declarada (vem das fontes)";
}

export function Grafo({ resposta, foco, onFoco }: { resposta: Resposta | null; foco: string | null; onFoco: (id: string | null) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);
  const [no, setNo] = useState<string | null>(null);
  const [dica, setDica] = useState<{ x: number; y: number; texto: string } | null>(null);

  // Atividade em foco pela lista: o painel mostra ela
  useEffect(() => {
    if (foco) setNo(foco);
  }, [foco]);

  // Nova resposta: fecha o painel se o nó sumiu
  useEffect(() => {
    setNo((atual) => (atual && resposta?.subgrafo.nodes.some((n) => n.data.id === atual) ? atual : null));
  }, [resposta]);

  useEffect(() => {
    if (!ref.current || !resposta) return;
    const usuario = resposta.usuario;
    cy.current?.destroy();
    const instancia = cytoscape({
      container: ref.current,
      elements: [...resposta.subgrafo.nodes, ...resposta.subgrafo.edges],
      wheelSensitivity: 0.3,
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            "font-family": "Atkinson Hyperlegible, sans-serif",
            "font-size": 10,
            "min-zoomed-font-size": 6,
            "text-wrap": "ellipsis",
            "text-max-width": "120px",
            "text-valign": "bottom",
            "text-margin-y": 3,
            color: "#1D2B36",
            "text-background-color": "#FBFCFC",
            "text-background-opacity": 0.85,
            "text-background-padding": "1px",
            width: 16,
            height: 16,
            "background-color": (n) => COR_ROTULO[n.data("rotulo")] ?? "#ccc",
            "border-width": 1,
            "border-color": "#7E8C88",
          },
        },
        { selector: "node[rotulo = 'Classe']", style: { shape: "round-rectangle", width: 22, height: 12 } },
        { selector: "node[rotulo = 'Atividade']", style: { width: 18, height: 18, "border-color": "#1E4C40" } },
        { selector: "node[papel = 'descartada']", style: { "background-color": "#B42318", "border-color": "#7A1A12" } },
        { selector: "node[papel = 'similar']", style: { "background-color": "#C2185B" } },
        { selector: `node[id = '${usuario}']`, style: { width: 30, height: 30, "font-size": 13, "font-weight": "bold" } },
        { selector: "node[rotulo = 'Usuario']", style: { "background-color": "#1D2B36" } },
        {
          selector: "edge",
          style: {
            width: 1.2,
            "curve-style": "bezier",
            "target-arrow-shape": "triangle",
            "arrow-scale": 0.6,
            "line-color": "#8A9793",
            "target-arrow-color": "#8A9793",
            label: "",
            "font-size": 8,
            color: "#5B6966",
            "text-rotation": "autorotate",
            "text-background-color": "#FFFFFF",
            "text-background-opacity": 0.8,
            "text-background-padding": "1px",
          },
        },
        { selector: "edge[origem = 'marcacao']", style: { "line-style": "dotted", width: 1.4 } },
        {
          selector: "edge[origem = 'inferida']",
          style: {
            "line-style": "dashed",
            width: 1.6,
            "line-color": (e) => CORES_REGRA[e.data("regra")] ?? "#888",
            "target-arrow-color": (e) => CORES_REGRA[e.data("regra")] ?? "#888",
          },
        },
        { selector: ".apagado", style: { opacity: 0.12 } },
        { selector: "node.destaque", style: { "border-width": 3, "border-color": "#1D2B36", "font-size": 11, "text-wrap": "wrap", "z-index": 10 } },
        { selector: "edge.destaque", style: { width: 2.6, label: "data(tipo)", color: "#1D2B36", "z-index": 9 } },
        { selector: "node.escolhido", style: { "border-width": 4, "border-color": "#E0A100", "font-size": 13, "font-weight": "bold" } },
      ],
      layout: {
        name: "concentric",
        concentric: (n) => (n.id() === usuario ? 10 : ANEL[n.data("rotulo")] ?? 0),
        levelWidth: () => 1,
        minNodeSpacing: 22,
        animate: false,
      },
    });
    instancia.on("tap", "node", (e) => {
      const n = e.target;
      setNo(n.id());
      onFoco(n.data("rotulo") === "Atividade" ? n.id() : null);
    });
    instancia.on("tap", (e) => {
      if (e.target === instancia) {
        setNo(null);
        onFoco(null);
      }
    });
    instancia.on("mouseover", "node", (e) => {
      const p = e.target.renderedPosition();
      setDica({ x: p.x, y: p.y, texto: `${e.target.data("label")} · ${NOME_ROTULO[e.target.data("rotulo")] ?? e.target.data("rotulo")}` });
      if (ref.current) ref.current.style.cursor = "pointer";
    });
    instancia.on("mouseout", "node", () => {
      setDica(null);
      if (ref.current) ref.current.style.cursor = "";
    });
    instancia.on("viewport", () => setDica(null));
    cy.current = instancia;
    return () => {
      instancia.destroy();
      cy.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resposta]);

  // Destaque: o caminho que justifica a atividade em foco, ou os vizinhos do nó escolhido
  useEffect(() => {
    const c = cy.current;
    if (!c || !resposta) return;
    c.resize(); // o painel de detalhes abre ou fecha ao lado e muda a largura da tela
    c.elements().removeClass("apagado destaque escolhido");
    const item = foco
      ? resposta.recomendadas.find((r) => r.atividade === foco) ??
        resposta.descartadas.find((d) => d.atividade === foco) ??
        resposta.similares.find((s) => s.atividade === foco)
      : undefined;
    if (item) {
      const nos = new Set<string>();
      const arestas = new Set<string>();
      for (const cam of item.caminhos) {
        for (let i = 0; i < cam.length; i += 2) nos.add(cam[i]);
        for (let i = 1; i < cam.length; i += 2) {
          arestas.add(`${cam[i - 1]}|${cam[i]}|${cam[i + 1]}`);
          arestas.add(`${cam[i + 1]}|${cam[i]}|${cam[i - 1]}`);
        }
      }
      c.elements().addClass("apagado");
      c.nodes().filter((n) => nos.has(n.id())).removeClass("apagado").addClass("destaque");
      c.edges().filter((e) => arestas.has(e.id())).removeClass("apagado").addClass("destaque");
    } else if (no && c.getElementById(no).nonempty()) {
      const alvo = c.getElementById(no);
      const vizinhanca = alvo.closedNeighborhood();
      c.elements().addClass("apagado");
      vizinhanca.removeClass("apagado").addClass("destaque");
    } else {
      c.animate({ fit: { eles: c.elements(), padding: 20 } }, { duration: 250 });
      return;
    }
    if (no) c.getElementById(no).addClass("escolhido").removeClass("apagado");
    const destacados = c.elements(".destaque, .escolhido");
    if (destacados.length) c.animate({ fit: { eles: destacados, padding: 90 } }, { duration: 250 });
  }, [foco, no, resposta]);

  const detalhe = useMemo(() => {
    if (!resposta || !no) return null;
    const n = resposta.subgrafo.nodes.find((x) => x.data.id === no)?.data;
    if (!n) return null;
    const nomes = new Map(resposta.subgrafo.nodes.map((x) => [x.data.id, x.data.label]));
    const ligacoes = (resposta.subgrafo.edges.map((e) => e.data) as DadosAresta[])
      .filter((a) => a.source === no || a.target === no)
      .map((a) => {
        const saindo = a.source === no;
        const outro = saindo ? a.target : a.source;
        return { a, saindo, outro, nomeOutro: nomes.get(outro) ?? outro };
      })
      .sort((x, y) => Number(y.saindo) - Number(x.saindo) || x.a.tipo.localeCompare(y.a.tipo));
    return { n, ligacoes };
  }, [resposta, no]);

  const escolher = (id: string) => {
    setNo(id);
    const rotulo = resposta?.subgrafo.nodes.find((x) => x.data.id === id)?.data.rotulo;
    onFoco(rotulo === "Atividade" ? id : null);
  };

  return (
    <div className="grafo">
      <div className="grafo-cabeca">
        <h3>Grafo percorrido</h3>
        <ul className="legenda">
          <li>
            <i className="linha-solida" /> declarada
          </li>
          <li>
            <i className="linha-pontilhada" /> marcação (palavra-chave)
          </li>
          {Object.entries(CORES_REGRA).map(([r, cor]) => (
            <li key={r}>
              <i className="linha-tracejada" style={{ borderColor: cor }} /> {r}
            </li>
          ))}
        </ul>
      </div>
      <ul className="legenda legenda-nos" aria-label="Cores dos nós">
        {LEGENDA_NOS.map((l) => (
          <li key={l.nome}>
            <i className={l.forma === "classe" ? "no-classe" : "no"} style={{ background: l.cor }} /> {l.nome}
          </li>
        ))}
      </ul>
      <div className={`grafo-area${detalhe ? " com-detalhe" : ""}`}>
        <div className="grafo-moldura">
          <div
            ref={ref}
            className="grafo-tela"
            role="img"
            aria-label="Subgrafo usado na recomendação. Clique num nó para ver o que ele é e com quem se liga."
          />
          {dica && (
            <div className="grafo-dica" style={{ left: dica.x, top: dica.y }} aria-hidden="true">
              {dica.texto}
            </div>
          )}
        </div>
        {detalhe && (
          <aside className="grafo-detalhe" aria-label="Detalhes do nó">
            <div className="grafo-detalhe-topo">
              <span className="tipo-no">
                <i
                  className={detalhe.n.rotulo === "Classe" ? "no-classe" : "no"}
                  style={{
                    background:
                      detalhe.n.papel === "descartada" ? "#B42318" : detalhe.n.papel === "similar" ? "#C2185B" : COR_ROTULO[detalhe.n.rotulo] ?? "#ccc",
                  }}
                />
                {NOME_ROTULO[detalhe.n.rotulo] ?? detalhe.n.rotulo}
                {detalhe.n.papel && detalhe.n.papel !== "usuario" ? ` · ${NOME_PAPEL[detalhe.n.papel] ?? detalhe.n.papel}` : ""}
              </span>
              <button
                type="button"
                className="x"
                aria-label="Fechar detalhes"
                onClick={() => {
                  setNo(null);
                  onFoco(null);
                }}
              >
                ×
              </button>
            </div>
            <h4>{detalhe.n.label}</h4>
            <p className="id-no">
              <code>{detalhe.n.id}</code>
            </p>
            <p className="dica">
              {detalhe.ligacoes.length} {detalhe.ligacoes.length === 1 ? "ligação" : "ligações"} neste subgrafo. Clique num vizinho para ir até ele.
            </p>
            <ul className="ligacoes">
              {detalhe.ligacoes.map(({ a, saindo, outro, nomeOutro }) => (
                <li key={a.id}>
                  <span className="seta">
                    {saindo ? "" : "← "}
                    <span
                      className="tipo-aresta"
                      style={a.origem === "inferida" && a.regra ? { color: CORES_REGRA[a.regra] } : undefined}
                    >
                      {a.tipo}
                    </span>
                    {saindo ? " →" : ""}
                  </span>
                  <button type="button" className="link" onClick={() => escolher(outro)}>
                    {nomeOutro}
                  </button>
                  <small>{descricaoOrigem(a)}</small>
                </li>
              ))}
            </ul>
          </aside>
        )}
      </div>
      <p className="dica">
        {no
          ? "Clique no fundo ou no × para ver o grafo inteiro."
          : "Clique em qualquer nó (ou numa atividade da lista) para ver o que ele é e com quem se liga. Role para dar zoom e arraste para mover."}
      </p>
    </div>
  );
}
