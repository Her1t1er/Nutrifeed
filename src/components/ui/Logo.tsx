import { Link } from 'react-router-dom';

export function LogoMark({ size = 36 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <rect width="64" height="64" rx="18" fill="#2f7d4f" />
      <path d="M18 42c0-12 8-21 22-23-1 14-9 23-22 23z" fill="#fff" />
      <path d="M19 41c5-6 10-10 17-14" stroke="#2f7d4f" strokeWidth="2.4" strokeLinecap="round" fill="none" />
      <circle cx="44" cy="43" r="7" fill="#f28c28" />
    </svg>
  );
}

export function Logo({ to = '/', light = false }: { to?: string; light?: boolean }) {
  return (
    <Link to={to} className={`logo ${light ? 'logo-light' : ''}`} aria-label="NutriFeed home">
      <LogoMark />
      <span className="logo-text">Nutri<span>Feed</span></span>
    </Link>
  );
}
