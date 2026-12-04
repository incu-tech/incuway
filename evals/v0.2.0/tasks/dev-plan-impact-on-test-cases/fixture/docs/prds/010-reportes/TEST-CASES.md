# TEST-CASES — Reportes de horas (TS-10)

## 1. Encabezado
**Rutas:** /reportes
**Actualizado:** 10/11/2026

### Alcance
Pantalla `/reportes` para admin: período y tabla de horas por persona.

### Fuentes leídas
`docs/prds/010-reportes/PRD.md`, `src/reports/period.ts`, `e2e/reportes-casos.spec.ts`

### Convenciones
IDs `REP-<ÁREA>-NNN`. Áreas: `PER` período · `DIS` tabla.

## 2. Tabla índice
| ID | Caso | Tipo | Prioridad | Rol | FR | Nivel sugerido | Cobertura actual | Estado |
|---|---|---|---|---|---|---|---|---|
| REP-PER-001 | Un rango de 92 días se acepta | Borde | Alta | admin | 3 | E2E | e2e/reportes-casos.spec.ts › REP-PER-001 | Vigente |
| REP-PER-002 | Un rango de 93 días se rechaza | Borde | Alta | admin | 3 | E2E | e2e/reportes-casos.spec.ts › REP-PER-002 | Vigente |
| REP-PER-003 | Fin anterior al inicio muestra error | Error | Media | admin | 3 | Unitario | Sin test · sin evidencia | Vigente |
| REP-DIS-001 | La tabla ordena por horas descendente | Feliz | Media | admin | 4 | E2E | Manual previa: docs/prds/010-reportes/TESTING.md › Escenario 2 · a formalizar | Vigente |

## 3. Casos por caso de uso

### 3.1 Período (REP-PER)
```gherkin
# REP-PER-001 · Borde · Alta · admin · FR 3
Escenario: Un rango de exactamente 92 días se acepta
  Dado que soy admin
  Cuando abro "/reportes?desde=2026-01-01&hasta=2026-04-02"
  Entonces veo «Horas por persona»
```

```gherkin
# REP-PER-002 · Borde · Alta · admin · FR 3
Escenario: Un rango de 93 días se rechaza
  Dado que soy admin
  Cuando abro "/reportes?desde=2026-01-01&hasta=2026-04-03"
  Entonces veo «El rango máximo es de 92 días»
```

```gherkin
# REP-PER-003 · Error · Media · admin · FR 3
Escenario: Fin anterior al inicio
  Dado que soy admin
  Cuando abro "/reportes?desde=2026-02-01&hasta=2026-01-01"
  Entonces veo «La fecha de fin es anterior a la de inicio»
```

### 3.2 Tabla (REP-DIS)
```gherkin
# REP-DIS-001 · Feliz · Media · admin · FR 4
# Cobertura previa: prueba manual documentada en docs/prds/010-reportes/TESTING.md › Escenario 2.
# A formalizar: falta el test automatizado.
Escenario: La tabla ordena por horas descendente
  Dado que soy admin
  Cuando abro "/reportes"
  Entonces la primera fila es la persona con más horas
```

## 4. Datos de prueba necesarios
Semana fija 05/10/2026.

## 5. Preguntas abiertas
| # | Pregunta | Dónde se ve | Casos |
|---|---|---|---|
| Q-01 | ¿El rango cuenta ambos extremos? | `src/reports/period.ts:4` | REP-PER-001 |

## 6. Posibles bugs encontrados
| # | Severidad | Confianza | Qué pasa | Dónde | Por qué es un bug | Caso |
|---|---|---|---|---|---|---|
| B1 | Baja | Probable | — | — | — | REP-PER-003 |

## 7. Resumen
4 casos.
