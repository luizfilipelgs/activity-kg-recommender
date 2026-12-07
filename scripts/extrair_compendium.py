# /// script
# requires-python = ">=3.11"
# dependencies = ["pdfplumber>=0.11"]
# ///
"""Regera seed/fontes/compendium_2024_adulto.csv a partir do PDF oficial do 2024 Adult Compendium.

Fonte: Herrmann SD et al. 2024 Adult Compendium of Physical Activities. J Sport Health Sci. 2024;13(1):6–12.
PDF: https://pacompendium.com/wp-content/uploads/2025/02/1_2024-adult-compendium_1_2024.pdf

Colunas: categoria, codigo, met, met_estimado, descricao. O MET estimado é o código impresso em vermelho no PDF.
Condições de uso: não alterar valores de MET e citar a fonte.

Uso:
    uv run scripts/extrair_compendium.py caminho/do.pdf            # gera o CSV
    uv run scripts/extrair_compendium.py caminho/do.pdf --comparar # só compara com o CSV versionado

Observação: o PDF não acompanha o repositório (baixe-o do endereço acima). Os códigos 11200 e 17120
aparecem só como "formerly code" dentro de descrições e não são linhas da tabela.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import pdfplumber

SAIDA = Path(__file__).resolve().parent.parent / "seed" / "fontes" / "compendium_2024_adulto.csv"
CODIGO = re.compile(r"^\d{5}$")
MET = re.compile(r"^\d{1,2}(\.\d{1,2})?$")


def vermelho(cor) -> bool:
    if not cor:
        return False
    c = list(cor) if isinstance(cor, (list, tuple)) else [cor]
    if len(c) == 3:  # RGB
        return c[0] > 0.6 and c[1] < 0.35 and c[2] < 0.35
    if len(c) == 4:  # CMYK
        return c[1] > 0.6 and c[2] > 0.6 and c[3] < 0.4
    return False


def extrair(pdf: Path) -> list[dict]:
    linhas, categoria = [], None
    with pdfplumber.open(pdf) as doc:
        for pagina in doc.pages:
            palavras = pagina.extract_words(keep_blank_chars=False, extra_attrs=["non_stroking_color", "size"])
            por_linha: dict[int, list] = {}
            for w in palavras:
                por_linha.setdefault(round(w["top"] / 3), []).append(w)
            for _, ws in sorted(por_linha.items()):
                ws.sort(key=lambda w: w["x0"])
                textos = [w["text"] for w in ws]
                if len(textos) >= 3 and CODIGO.match(textos[0]) and MET.match(textos[1]):
                    linhas.append({"categoria": categoria, "codigo": textos[0], "met": textos[1],
                                   "met_estimado": "true" if vermelho(ws[0]["non_stroking_color"]) else "false",
                                   "descricao": " ".join(textos[2:])})
                elif linhas and not CODIGO.match(textos[0]) and ws[0]["x0"] > 100 and categoria:
                    # continuação da descrição na linha seguinte
                    linhas[-1]["descricao"] += " " + " ".join(textos)
                elif len(textos) <= 4 and all(t[:1].isupper() or t == "&" for t in textos):
                    categoria = " ".join(textos)  # título de categoria (ex.: "Water Activities")
    return linhas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--comparar", action="store_true")
    a = ap.parse_args()
    novas = extrair(a.pdf)
    if a.comparar:
        with open(SAIDA, encoding="utf-8") as f:
            atuais = {r["codigo"]: r for r in csv.DictReader(f)}
        difs = [(n["codigo"], k) for n in novas for k in ("met", "met_estimado", "categoria")
                if n["codigo"] in atuais and atuais[n["codigo"]][k] != n[k]]
        faltando = set(atuais) - {n["codigo"] for n in novas}
        print(f"extraídas {len(novas)}, versionadas {len(atuais)}, divergências {len(difs)}, faltando {len(faltando)}")
        sys.exit(1 if difs or faltando else 0)
    with open(SAIDA, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["categoria", "codigo", "met", "met_estimado", "descricao"])
        w.writeheader()
        w.writerows(novas)
    print(f"{len(novas)} atividades → {SAIDA}")


if __name__ == "__main__":
    main()
