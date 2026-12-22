import { useId } from 'react';
import { TopographicContours } from './TopographicContours';
import './urban-map-artwork.css';

export function UrbanMapCardArtwork() {
  return <>
    <UrbanMapArtwork surface="neutral" />
    <div className="urban-map-card-contours" aria-hidden="true"><TopographicContours /></div>
  </>;
}

export function UrbanMapArtwork({ surface = 'tinted', hero = false }: { surface?: 'tinted' | 'neutral'; hero?: boolean } = {}) {
  const district = useId();

  return <div className="urban-map-art" data-surface={surface} aria-hidden="true">
    <svg className="urban-streets" fill="none" stroke="currentColor" strokeWidth="1">
      {/* Street endpoints meet at the tile boundaries. User-space units keep blocks
          the same size as the rail grows taller or narrower. */}
      <defs>
        <pattern id={district} patternUnits="userSpaceOnUse" width="420" height="460"
          patternTransform="rotate(-19 210 230)">
          <g strokeLinejoin="round" strokeLinecap="round">
            <path d="M0 68H94L160 95H239L302 68H420
              M0 167H72L137 142H236L298 172H358L420 167
              M0 265Q64 265 95 250L146 219Q169 205 195 205H232Q260 205 279 227L314 265H420
              M0 362H83L147 333H210L270 362H420"/>
            <path d="M94 0V68L72 167 95 250 83 362 94 460
              M193 0 160 95 137 142 155 214 147 333 193 460
              M258 0 239 95 236 142 232 205 210 333 258 460
              M340 0 302 68 298 172 314 265 270 362 340 460"/>
            <path className="urban-minor-streets" d="M19 68 31 123 81 128
              M110 92 150 110 M249 48 319 38 M353 68 358 172
              M97 278 151 287 M223 258 301 284 M29 362 46 406 89 397
              M166 386 227 379 M310 416 374 391 420 391"/>
          </g>
        </pattern>
      </defs>
      <rect width="100%" height="100%" stroke="none" fill={`url(#${district})`}/>
    </svg>
    <TopographicContours />
    {hero && <svg className="contour-hero-route" viewBox="0 0 560 655" preserveAspectRatio="none"
      fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
      <path d="M32 565C100 526 148 583 213 549S260 490 311 463S357 385 380 310S430 213 471 196Q505 181 527 162" strokeDasharray="6 6"/>
      <circle cx="32" cy="565" r="4"/><circle cx="527" cy="162" r="4"/>
    </svg>}
    <svg className="urban-corner-route" viewBox="0 0 160 95" fill="none" stroke="currentColor">
      <path d="M8 83C23 83 34 77 44 65L63 42Q74 28 96 31C122 35 134 25 152 10"
        strokeWidth="1.5" strokeDasharray="6 6" strokeLinecap="round"/>
      <g fill="currentColor" stroke="none"><circle cx="8" cy="83" r="3.4"/><circle cx="152" cy="10" r="3.4"/></g>
    </svg>
  </div>;
}
