/** Ketma-ket kunlar chirog'i: kunlar ko'paygan sari alanga kattalashadi */
export function Lamp({ n, s = 34 }: { n: number; s?: number }) {
  const g = Math.min(1, n / 40);
  const h = 9 + g * 5;
  return (
    <svg width={s} height={s} viewBox="0 0 40 40" aria-hidden="true">
      <defs>
        <radialGradient id="lg">
          <stop offset="0" stop-color="#ffcf6b" stop-opacity={n ? 0.6 + g * 0.3 : 0} />
          <stop offset="1" stop-color="#ffcf6b" stop-opacity="0" />
        </radialGradient>
        <linearGradient id="lb" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stop-color="#e2a363" />
          <stop offset="1" stop-color="#a8622f" />
        </linearGradient>
      </defs>
      <circle cx="9.5" cy="16" r="15" fill="url(#lg)" />
      <path d="M4 24c5 3 11 3.6 17 3.4 7-.3 11.4-3 12.800-6.800-2.600-3-7-3.800-12-3.600-4 .2-7 1.200-10 2.600L4.200 21z" fill="url(#lb)" />
      <path d="M32.600 21.600c4.200-.4 4.600-5 2-6.400" fill="none" stroke="#b9733c" stroke-width="2.200" stroke-linecap="round" />
      <path d="M14 27h12l1.600 4H12.400z" fill="#96552a" />
      <ellipse cx="21" cy="18.600" rx="4.200" ry="1.200" fill="#6d3b1a" />
      {n > 0 && (
        <g class="flame">
          <path d={`M7.500 21c-3.600-2.400-2.600-5.400-.2-${h}c2.600 ${h - 6} 4.600 ${h - 3} .2 ${h}z`} fill="#ff9d2e" />
          <path d={`M7.400 20.600c-1.800-1.400-1.300-3 0-${h * 0.62}c1.600 ${h * 0.35} 2.300 ${h * 0.45} 0 ${h * 0.62}z`} fill="#fff1c0" />
        </g>
      )}
    </svg>
  );
}
