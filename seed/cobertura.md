# Cobertura da marcação por palavra-chave

Gerado por `scripts/gerar_seed.py` a partir de `seed/marcacao.yaml`. Não editar à mão.

Atividades no recorte: **612** (248 grupos).

## Contagem por marcação

| Eixo | Valor | Atividades |
| --- | --- | --- |
| equipamento | (nenhum) | 489 |
| equipamento | eqp_bicicleta | 47 |
| equipamento | eqp_corda | 7 |
| equipamento | eqp_esqui | 22 |
| equipamento | eqp_esteira | 28 |
| equipamento | eqp_halteres | 7 |
| equipamento | eqp_tapete | 12 |
| impacto | imp_alto | 82 |
| impacto | imp_baixo | 222 |
| impacto | imp_moderado | 308 |
| local | (nenhum) | 445 |
| local | loc_academia | 79 |
| local | loc_casa | 6 |
| local | loc_parque | 43 |
| local | loc_piscina | 41 |
| tipo | cls_aerobica | 66 |
| tipo | cls_flexibilidade | 16 |
| tipo | cls_forca | 21 |

## Tipo

Categorias com tipo padrão (via `SUBCLASSE_DE` na taxonomia): Bicycling → cls_aerobica, Dancing → cls_aerobica, Running → cls_aerobica, Sports → cls_esportiva, Walking → cls_aerobica, Water Activities → cls_aerobica, Winter Activities → cls_aerobica.
Conditioning Exercise recebe o tipo pela marcação (padrão `cls_aerobica`).

Atividades sem tipo: **0**.

## Conflitos de impacto (primeira regra vence)

- `18366` Water jogging, vigorous effort — impacto: imp_baixo (categoria Water Activities), imp_alto (jogging) → **imp_baixo**
- `18374` Water running, 30 steps/min, slow — impacto: imp_baixo (categoria Water Activities), imp_alto (running) → **imp_baixo**
- `18375` Water running, 40 steps/min, moderate — impacto: imp_baixo (categoria Water Activities), imp_alto (running) → **imp_baixo**
- `18376` Water running, 50 steps/min, fast — impacto: imp_baixo (categoria Water Activities), imp_alto (running) → **imp_baixo**
- `18377` Water running, 60 steps/min, very fast — impacto: imp_baixo (categoria Water Activities), imp_alto (running) → **imp_baixo**

## Sem marcação

- Sem local: 445 (não pontuam local preferido).
- Sem equipamento: 489 (não sofrem penalidade de equipamento).
- Sem impacto: 0 (padrão `imp_moderado`).
