# Playbook de Refutación, Controles y Pitfalls en Datos de Bolivia

Referencia operativa para el **`scientific-critic-agent`** inspirada en **Stanford Virtual Lab**, **POPPER**, **Curie**, **paper-qa (`contracrow`)**, **DeepReviewer-v2** y **`when-debate-helps`**.

---

## 1. Controles Obligatorios antes de Aprobar un Estudio

| Tipo de Control | Qué verifica | Ejemplo en Bolivia / DataMesh |
| :--- | :--- | :--- |
| **Control Positivo** | El pipeline recupera una relación física o censal conocida | En `sismos`, la profundidad de subducción ($\ge 70\text{ km}$) debe aumentar hacia el este (zona Wadati–Benioff, $r > 0$). |
| **Control Negativo / Placebo** | Un corte sin efecto causal real debe permanecer nulo | Variación por día de semana (fin de semana vs. hábil) no debe explicar diferencias físicas de magnitud; aleatorizar etiquetas colapsa la señal. |
| **Completitud y Datos Faltantes (MNAR)** | Las diferencias no se deben a umbrales de detección ni sesgo de captura | Estimar $M_c$ por régimen (`70–300 km` vs `>=300 km` tienen completitudes distintas) y revisar si `NULL` se concentra en un periodo histórico. |
| **Confusor Espacial (Simpson)** | Un departamento dominante no invierte o fabrica la tendencia global | Controlar efectos fijos por código `ISO 3166-2:BO` (`BO-P` concentra alta sismicidad intermedia; excluir o estratificar). |
| **Control Secuencial (*E-values*)** | Evitar *p-hacking* ante múltiples miradas o subgrupos | Usar calibrador anytime-valid de Vovk–Wang (`critic_audit.py evalue-check`) y regla de Ville $E_{\text{cum}} \ge 1/\alpha$. |

---

## 2. Errores Frecuentes en Datos Bolivianos a Auditar Siempre

1. **Colisión nominal `Pando` (`BO-L` vs `BO-N`):** `Prov. Gral. J. Manuel Pando` pertenece a **La Paz (`BO-L`)**, nunca a Pando (`BO-N`). Verificar siempre con coordenadas o códigos INE de 6 dígitos (`02...` = La Paz, `09...` = Pando).
2. **Zona horaria vs UTC:** Fuentes institucionales bolivianas (SENAMHI, CNDC, BCB, San Calixto) suelen emitir timestamps en hora local `America/La_Paz` (`UTC-4`). No añadir `"Z"` sin convertir a UTC real.
3. **Políticas `zero_microdata` y `deny`:** Verificar en `datapackage.json` y `execution_manifest.json` que ningún microdato restringido haya sido empaquetado ni consultado con `SELECT *`.

---

## 3. Formato de Dictamen Iterativo del Crítico

```markdown
### Veredicto: [VERIFIED | REVISE | REJECT]
- **BLOCKER:** [fallo exacto en celda/archivo/hash + comando de reproducción + corrección exigida]
- **MAJOR:** [confusor no controlado / régimen mezclado / falta control negativo o e-value]
- **MINOR:** [estilo / higiene de salida / metadato complementario]
```
