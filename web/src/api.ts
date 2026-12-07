const BASE = "/api";

async function pedir<T>(caminho: string, opcoes?: RequestInit): Promise<T> {
  const r = await fetch(BASE + caminho, {
    ...opcoes,
    headers: { "Content-Type": "application/json", ...(opcoes?.headers || {}) },
  });
  if (!r.ok) {
    let detalhe = r.statusText;
    try {
      const j = await r.json();
      detalhe = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {
      /* corpo sem JSON */
    }
    throw new Error(`${r.status} em ${caminho}: ${detalhe}`);
  }
  return r.json() as Promise<T>;
}

export const api = {
  get: <T,>(c: string) => pedir<T>(c),
  post: <T,>(c: string, corpo?: unknown) => pedir<T>(c, { method: "POST", body: corpo ? JSON.stringify(corpo) : undefined }),
  del: <T,>(c: string) => pedir<T>(c, { method: "DELETE" }),
};

export const CORES_REGRA: Record<string, string> = {
  R1: "#7048B8",
  R2: "#2F7FC1",
  R3: "#C2570C",
  R4: "#0E8A8A",
  R5: "#A07A00",
  R6: "#C2185B",
};

export const CORES_COMPONENTE: Record<string, string> = {
  objetivos: "#2F6F5E",
  local: "#6FA58F",
  similares: "#C2185B",
  combina: "#0E8A8A",
  equipamento: "#B42318",
};

export const ROTULO_COMPONENTE: Record<string, string> = {
  objetivos: "Objetivos atendidos",
  local: "Local preferido",
  equipamento: "Equipamento que falta",
  similares: "Usuários similares",
  combina: "Combina com o que pratica",
};
