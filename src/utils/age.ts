/** Whole months between a birth date and a reference date. */
export function ageInMonths(birthDate: string, at: Date = new Date()): number {
  const b = new Date(birthDate);
  let months = (at.getFullYear() - b.getFullYear()) * 12 + (at.getMonth() - b.getMonth());
  if (at.getDate() < b.getDate()) months -= 1;
  return Math.max(0, months);
}

export function splitAge(months: number): { years: number; months: number } {
  return { years: Math.floor(months / 12), months: months % 12 };
}
