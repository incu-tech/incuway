export const MAX_RANGE_DAYS = 92;

export function validateRange(from: Date, to: Date): string | null {
  const days = Math.round((to.getTime() - from.getTime()) / 86_400_000) + 1;
  if (to < from) return "La fecha de fin es anterior a la de inicio";
  if (days > MAX_RANGE_DAYS) return `El rango máximo es de ${MAX_RANGE_DAYS} días`;
  return null;
}
