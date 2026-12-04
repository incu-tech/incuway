import { test, expect } from "@playwright/test";

test("REP-PER-001 · un rango de 92 días se acepta", async ({ page }) => {
  await page.goto("/reportes?desde=2026-01-01&hasta=2026-04-02");
  await expect(page.getByText("Horas por persona")).toBeVisible();
});

test("REP-PER-002 · un rango de 93 días se rechaza", async ({ page }) => {
  await page.goto("/reportes?desde=2026-01-01&hasta=2026-04-03");
  await expect(page.getByText("El rango máximo es de 92 días")).toBeVisible();
});
