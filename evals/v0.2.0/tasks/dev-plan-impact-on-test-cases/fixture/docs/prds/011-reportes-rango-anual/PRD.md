# PRD — Reportes con rango anual (TS-11)

## Status
Approved (Gate 1 passed 03/12/2026)

## Problem
Admins need yearly reports; `/reportes` only accepts 92 days.

## Functional requirements
- FR 1: The `/reportes` period accepts ranges up to 366 days (was 92).
- FR 2: A range longer than 366 days shows «El rango máximo es de 366 días».
- FR 3: Ranges longer than 92 days group the table by month.

## Non-goals
Exporting.

## Open questions
None.
