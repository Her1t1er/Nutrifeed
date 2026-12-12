import type { FoodKey } from '../../types';

/** Simple vector illustrations of each food, drawn in a 64×64 box (no background). */
export function FoodArt({ food }: { food: FoodKey }) {
  switch (food) {
    case 'ubugari':
      return (
        <g>
          <ellipse cx="32" cy="44" rx="22" ry="7" fill="#e7dcc0" />
          <path d="M12 43c0-13 9-23 20-23s20 10 20 23c-6 4-34 4-40 0z" fill="#f7f0dc" stroke="#d8c8a0" strokeWidth="1.5" />
          <path d="M22 30c3-3 7-4 10-4" stroke="#fff" strokeWidth="3" strokeLinecap="round" fill="none" opacity=".8" />
        </g>
      );
    case 'isombe':
      return (
        <g>
          <path d="M8 34h48c0 12-10 20-24 20S8 46 8 34z" fill="#a8673a" />
          <ellipse cx="32" cy="34" rx="24" ry="7" fill="#355e22" />
          <circle cx="22" cy="33" r="3" fill="#4d7d30" /><circle cx="33" cy="31" r="3.5" fill="#28491a" />
          <circle cx="42" cy="34" r="3" fill="#4d7d30" /><circle cx="29" cy="36" r="2" fill="#5f8f3a" />
          <circle cx="38" cy="37" r="1.6" fill="#c9a14a" /><circle cx="25" cy="37" r="1.4" fill="#c9a14a" />
        </g>
      );
    case 'ibishyimbo':
      return (
        <g>
          <path d="M8 34h48c0 12-10 20-24 20S8 46 8 34z" fill="#8a5a3b" />
          <ellipse cx="32" cy="34" rx="24" ry="7" fill="#6b2e22" />
          {[[18, 33], [25, 31], [32, 33], [39, 31], [45, 34], [22, 36], [29, 36.5], [36, 36], [42, 37]].map(([x, y], i) => (
            <ellipse key={i} cx={x} cy={y} rx="3.4" ry="2.2" fill={i % 2 ? '#a3432f' : '#8c3526'} transform={`rotate(${(i * 37) % 60 - 30} ${x} ${y})`} />
          ))}
        </g>
      );
    case 'ibijumba':
      return (
        <g>
          <path d="M10 38c2-10 18-14 28-8 6 4 3 12-6 14-10 2-23 3-22-6z" fill="#9c4a2c" />
          <path d="M28 24c8-6 22-4 25 4 2 7-8 10-15 8-6-1-14-6-10-12z" fill="#b25a33" />
          <ellipse cx="44" cy="30" rx="7" ry="5" fill="#f39a3d" />
          <ellipse cx="44" cy="30" rx="4" ry="2.6" fill="#f7b260" />
        </g>
      );
    case 'dodo':
      return (
        <g>
          <path d="M32 50C18 46 12 34 18 20c10 4 16 16 14 30z" fill="#3f8a2e" />
          <path d="M32 50c14-4 20-16 14-30-10 4-16 16-14 30z" fill="#56a83a" />
          <path d="M32 50c-2-12 0-24 0-34" stroke="#2c6620" strokeWidth="2" fill="none" />
          <path d="M22 28l8 8M42 28l-8 8" stroke="#2c6620" strokeWidth="1.4" />
        </g>
      );
    case 'avoka':
      return (
        <g>
          <path d="M32 10c10 0 16 14 16 26 0 10-7 18-16 18s-16-8-16-18c0-12 6-26 16-26z" fill="#2f5d1f" />
          <path d="M32 14c8 0 12 12 12 22 0 8-5 14-12 14s-12-6-12-14c0-10 4-22 12-22z" fill="#d7e38a" />
          <circle cx="32" cy="38" r="7" fill="#8a5a2b" />
          <circle cx="30" cy="36" r="2" fill="#a9763f" />
        </g>
      );
    case 'igitoki':
      return (
        <g>
          <path d="M12 40c8 8 32 8 40-6l2 3c-8 16-36 16-44 6z" fill="#7aa640" />
          <path d="M14 34c8 8 30 8 38-6l2 3c-8 16-34 16-42 6z" fill="#93bd52" />
          <rect x="16" y="44" width="10" height="8" rx="3" fill="#f3e6b3" stroke="#d8c58a" />
          <rect x="30" y="46" width="10" height="8" rx="3" fill="#f3e6b3" stroke="#d8c58a" />
        </g>
      );
    case 'umuceri':
      return (
        <g>
          <path d="M10 44c0-12 10-20 22-20s22 8 22 20c-8 4-36 4-44 0z" fill="#fbfaf4" stroke="#ddd8c6" strokeWidth="1.5" />
          {[[20, 36], [27, 32], [34, 30], [41, 34], [24, 41], [31, 38], [38, 40], [45, 41], [17, 42]].map(([x, y], i) => (
            <ellipse key={i} cx={x} cy={y} rx="2.2" ry="0.9" fill="#e4dfcb" transform={`rotate(${(i * 41) % 90 - 45} ${x} ${y})`} />
          ))}
        </g>
      );
    case 'amata':
      return (
        <g>
          <path d="M18 18h26l-3 34H21z" fill="#ffffff" stroke="#b9c4cc" strokeWidth="2" />
          <path d="M19.5 26h23l-2.3 25H21.8z" fill="#f3f6f8" />
          <path d="M44 24h4a5 5 0 0 1 0 10h-5" fill="none" stroke="#b9c4cc" strokeWidth="2.5" />
        </g>
      );
    case 'igi':
      return (
        <g>
          <ellipse cx="32" cy="34" rx="18" ry="20" fill="#fffdf6" stroke="#e1d9c2" strokeWidth="1.5" />
          <circle cx="32" cy="37" r="8" fill="#f6b928" />
          <circle cx="30" cy="35" r="2.5" fill="#fbd36b" />
        </g>
      );
    case 'sambaza':
      return (
        <g>
          {[[14, 26, 8], [22, 38, -6], [30, 28, 4], [18, 48, 10]].map(([x, y, r], i) => (
            <g key={i} transform={`rotate(${r} ${x + 14} ${y})`}>
              <path d={`M${x} ${y}c6-6 18-6 24 0-6 6-18 6-24 0z`} fill="#c9ced3" stroke="#8e979e" strokeWidth="1" />
              <path d={`M${x + 24} ${y}l6-4v8z`} fill="#aab2b8" />
              <circle cx={x + 5} cy={y - 0.5} r="1.1" fill="#3a3f43" />
            </g>
          ))}
        </g>
      );
    case 'karoti':
      return (
        <g>
          <path d="M24 22l20 4-18 28c-4 2-8-1-8-5z" fill="#f28c28" />
          <path d="M26 30l6 1M24 38l5 1M22 45l4 1" stroke="#c96a12" strokeWidth="1.5" />
          <path d="M34 24c-2-8 2-12 6-14M38 25c2-6 8-8 12-7M36 24c4-4 10-4 12 0" stroke="#4c9a2a" strokeWidth="3" strokeLinecap="round" fill="none" />
        </g>
      );
    case 'ibirayi':
      return (
        <g>
          <ellipse cx="24" cy="38" rx="13" ry="10" fill="#c9a26a" />
          <ellipse cx="41" cy="32" rx="12" ry="9" fill="#d6b27a" />
          <circle cx="20" cy="36" r="1.2" fill="#9b7642" /><circle cx="28" cy="41" r="1.2" fill="#9b7642" />
          <circle cx="40" cy="30" r="1.2" fill="#9b7642" /><circle cx="46" cy="34" r="1.2" fill="#9b7642" />
        </g>
      );
    default:
      return <circle cx="32" cy="32" r="16" fill="#cfd8d2" />;
  }
}
