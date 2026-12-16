const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
/** Rwandan mobile numbers: 07X XXX XXXX, optionally with +250 / 250 prefix. */
const RW_PHONE = /^(?:\+?250|0)7[2389]\d{7}$/;

export function isValidContact(v: string): boolean {
  const s = v.trim();
  if (s.includes('@')) return EMAIL.test(s);
  return RW_PHONE.test(s.replace(/[\s-]/g, ''));
}

export const isValidEmail = (v: string) => EMAIL.test(v.trim());

export type Errors<T> = Partial<Record<keyof T, string>>;

export const hasErrors = (e: Record<string, string | undefined>) => Object.values(e).some(Boolean);
