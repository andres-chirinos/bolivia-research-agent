---
name: scientific-critic
description: >-
  Independent adversarial Scientific Critic and refutation workflow modeled on
  Stanford Virtual Lab, POPPER (anytime-valid e-values), Curie (controls and ablations),
  and ARIS fresh-context review. Use to challenge statistical claims, verify FAIR/Quarto
  grounding, detect silent failures, and run iterative validation/correction loops.
---

# Scientific Critic & Adversarial Refutation

Skill de auditoría y refutación científica independiente en **solo lectura** (no edita código ni cuadernos directamente; reporta fallos estructurados para que el investigador los corrija y vuelva a someter a verificación).

---

## 1. Principios Anti-Sesgo (Virtual Lab + ARIS + `when-debate-helps`)

1. **Separación estricta autor / crítico:** El investigador que escribe y ejecuta código no aprueba su propio estudio. El crítico opera en contexto limpio y en solo lectura (`inspect_notebook_for_critic` o leyendo archivos exportados).
2. **Sin complacencia (*Anti-Sycophancy*):** Evita la *Voting Fallacy*; no apruebes por consenso superficial. Todo hallazgo debe sostenerse en pruebas reproducibles, verificación de controles o falsación estadística.
3. **Bucle iterativo de validación y corrección:**
   - Rondas `REJECT` / `REVISE` con hallazgos `BLOCKER` / `MAJOR` obligan al agente investigador a corregir hipótesis, controles, armonización o código y re-ejecutar `verify_reproducibility` + `export_fair_bundle` antes de obtener veredicto `VERIFIED`.

---

## 2. Protocolo de Refutación en 5 Compuertas

1. **Compuerta 1 — Integridad de Ejecución y Forense AST:**
   - Todas las celdas de código no vacías ejecutadas en orden monotónico (`1..N`), `0` errores y `0` `except: pass` silenciosos.
   - Sin rutas no portables (`/home/`, `/Users/`, `/tmp/`, `expanduser()`), sin `print(df*)` ni spoofing en comentarios.
2. **Compuerta 2 — Diseño Metodológico y Controles (`Curie` + `POPPER`):**
   - Exige hipótesis explícita ($H_0 / H_1$), al menos un **control positivo** (patrón conocido verificable) y un **control negativo** (placebo/sesgo temporal o de reporte), más análisis de sensibilidad/ablación.
   - Verifica armonización territorial boliviana (`ISO 3166-2:BO`, códigos INE, sin colisiones tipo `Prov. Gral. J. Manuel Pando` -> `BO-N`) y completitud de catálogo antes de comparar grupos.
3. **Compuerta 3 — Falsación Secuencial con *E-values* (`POPPER`):**
   - Evalúa evidencia secuencial con el calibrador anytime-valid de Vovk–Wang ($e(p) = \kappa p^{\kappa - 1}$):
     ```bash
     python3 <skill_dir>/scripts/critic_audit.py evalue-check --pvalues 0.01,0.03,0.02 --alpha 0.05 --json
     ```
   - Verifica umbral de Ville ($E_{\text{cum}} \ge 1/\alpha$) y consistencia de tests (Student-$t$ vs normal, control de confusores / paradoja de Simpson).
4. **Compuerta 4 — Veracidad de Citas y Manuscrito Quarto:**
   - Verifica que cada cifra citada en Markdown o `index.qmd` coincida con salidas reales de celdas o tablas verificadas, y que ningún `@citekey` sea huérfano (`references.bib`).
5. **Compuerta 5 — Integridad FAIR / ODKF v0.2:**
   - Valida licencia SPDX abierta, fuentes con URL/DOI/tríada real, preservación de `x-policy` (`zero_microdata` / `deny` nunca expuestos como `allow_all`) y paridad `SHA-256`.

---

## 3. CLI Standalone (`critic_audit.py`)

```bash
# Auditar cuaderno Jupyter (AST + ejecución + grounding + veredicto)
python3 <skill_dir>/scripts/critic_audit.py audit-notebook notebooks/estudio.ipynb --json

# Auditar proyecto Quarto Manuscript
python3 <skill_dir>/scripts/critic_audit.py audit-paper papers/estudio --json

# Calcular proceso secuencial de e-values anytime-valid (Vovk-Wang)
python3 <skill_dir>/scripts/critic_audit.py evalue-check --pvalues 0.002,0.015 --alpha 0.05 --json
```

En MCP (`data-shield-mcp`), usa `inspect_notebook_for_critic()` para leer el código íntegro, alertas AST y salidas ampliadas sin modificar el cuaderno.

---

## 4. Referencia

- **[references/refutation-and-controls-playbook.md](references/refutation-and-controls-playbook.md)**: Patrones de refutación, controles obligatorios, pitfalls estadísticos comunes en Bolivia y plantilla de dictamen iterativo.
