const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function monthLabel(ym: string | null | undefined): string {
  if (!ym) return "—";
  const [y, m] = ym.split("-");
  const mi = Number(m) - 1;
  if (Number.isNaN(mi)) return ym;
  return `${MONTHS[mi]} ${y}`;
}

export function monthIndexLabel(months: string[], i: number | null): string {
  if (i === null || i < 0 || i >= months.length) return "not by Dec 2036";
  return monthLabel(months[i]);
}

export function money(v: number | null | undefined, cur: "EUR" | "USD" | string = "EUR", digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const sym = cur === "EUR" ? "€" : cur === "USD" ? "$" : `${cur} `;
  return `${sym}${v.toFixed(digits)}`;
}

export function pct(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function monthsBetween(a: string, b: string): number {
  const [ya, ma] = a.split("-").map(Number);
  const [yb, mb] = b.split("-").map(Number);
  return (yb - ya) * 12 + (mb - ma);
}

export function ymToDate(ym: string): Date {
  const [y, m, d] = ym.split("-").map(Number);
  return new Date(Date.UTC(y, (m || 1) - 1, d || 1));
}
