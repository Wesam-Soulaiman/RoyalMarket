export function formatSyp(value: string, language: string, suffix: string): string {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return `${value} ${suffix}`;
  return `${new Intl.NumberFormat(language, { maximumFractionDigits: 2 }).format(amount)} ${suffix}`;
}
