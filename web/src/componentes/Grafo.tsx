import { useEffect, useRef } from "react";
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

export function Grafo({ resposta, foco, onFoco }: { resposta: Resposta | null; foco: string | null; onFoco: (id: string | null) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const cy = useRef<Core | null>(null);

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
            "font-size": 9,
            "text-wrap": "ellipsis",
            "text-max-width": "110px",
            "text-valign": "bottom",
            "text-margin-y": 3,
            color: "#1D2B36",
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
        { selector: `node[id = '${usuario}']`, style: { width: 30, height: 30, "font-size": 12, "font-weight": "bold" } },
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
        { selector: "node.destaque", style: { "border-width": 3, "border-color": "#1D2B36" } },
        { selector: "edge.destaque", style: { width: 2.6, label: "data(tipo)", color: "#1D2B36" } },
        { selector: "node.destaque", style: { "font-size": 11 } },
      ],
      layout: {
        name: "concentric",
        concentric: (n) => (n.id() === usuario ? 10 : ANEL[n.data("rotulo")] ?? 0),
        levelWidth: () => 1,
        minNodeSpacing: 22,
        animate: false,
      },
    });
    instancia.on("tap", "node[rotulo = 'Atividade']", (e) => onFoco(e.target.id()));
    instancia.on("tap", (e) => {
      if (e.target === instancia) onFoco(null);
    });
    cy.current = instancia;
    return () => {
      instancia.destroy();
      cy.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resposta]);

  // Destaca o caminho que justifica a atividade em foco
  useEffect(() => {
    const c = cy.current;
    if (!c || !resposta) return;
    c.elements().removeClass("apagado destaque");
    if (!foco) {
      c.animate({ fit: { eles: c.elements(), padding: 20 } }, { duration: 250 });
      return;
    }
    const item =
      resposta.recomendadas.find((r) => r.atividade === foco) ??
      resposta.descartadas.find((d) => d.atividade === foco) ??
      resposta.similares.find((s) => s.atividade === foco);
    if (!item) return;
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
    const destacados = c.elements(".destaque");
    if (destacados.length) c.animate({ fit: { eles: destacados, padding: 90 } }, { duration: 250 });
  }, [foco, resposta]);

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
      <div ref={ref} className="grafo-tela" role="img" aria-label="Subgrafo usado na recomendação. Clique numa atividade para destacar o caminho." />
      <p className="dica">
        {foco ? "Caminho em destaque. Clique no fundo para ver tudo." : "Clique numa atividade (aqui ou na lista) para destacar o caminho que a justifica."}
      </p>
    </div>
  );
}
