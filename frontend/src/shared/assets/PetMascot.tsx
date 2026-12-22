import { useId } from 'react';

type PetMood = "listening" | "quoting";

export function PetMascot({ mood = "listening", size = 220, speaking = false }: { mood?: PetMood; size?: number; speaking?: boolean }) {
  const uid = useId().replace(/:/g, "");
  const id = (name: string) => `${uid}-${name}`;
  const happy = mood === "quoting";
  return (
    <div
      className={`pet-mascot ${mood}`}
      data-audio-speaking={speaking || undefined}
      style={{ width: size, height: size }}
      role="img"
      aria-label={
        happy ? "Thú cưng AI GSM-08 đang vui vẻ báo giá" : "Thú cưng AI GSM-08 đang lắng nghe"
      }
    >
      <svg viewBox="0 0 240 240" aria-hidden="true">
        <defs>
          <radialGradient id={id("fur")} cx="38%" cy="28%" r="78%">
            <stop offset="0" stopColor="#E0FAFA" />
            <stop offset="0.5" stopColor="#00D2D3" />
            <stop offset="1" stopColor="#00A8B5" />
          </radialGradient>
          <radialGradient id={id("face")} cx="45%" cy="32%" r="72%">
            <stop offset="0" stopColor="#FFFFFF" />
            <stop offset="1" stopColor="#E0FAFA" />
          </radialGradient>
          <linearGradient id={id("dark")} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#0B3346" />
            <stop offset="1" stopColor="#071928" />
          </linearGradient>
          <radialGradient id={id("glow")}>
            <stop offset="0" stopColor="#FFB800" stopOpacity="0.72" />
            <stop offset="1" stopColor="#00D2D3" stopOpacity="0" />
          </radialGradient>
        </defs>
        <circle className="pet-aura" cx="120" cy="128" r="104" fill={`url(#${id("glow")})`} />
        <ellipse className="pet-shadow" cx="120" cy="224" rx="60" ry="8" />
        <g className="pet-tail">
          <path d="M164 196c36-2 54-30 44-62-12 20-30 28-48 30Z" fill={`url(#${id("fur")})`} />
          <path d="M208 134c5 13 2 25-8 33-5-8-6-17-3-26Z" fill="#FFFFFF" />
        </g>
        <path d="M76 218c-7-40 14-70 44-70s51 30 44 70Z" fill={`url(#${id("fur")})`} />
        <path d="M99 218c-3-28 6-46 21-46s24 18 21 46Z" fill={`url(#${id("face")})`} />
        <ellipse cx="94" cy="218" rx="17" ry="9" fill={`url(#${id("face")})`} />
        {!happy && <ellipse cx="146" cy="218" rx="17" ry="9" fill={`url(#${id("face")})`} />}
        {happy && (
          <g className="pet-point-arm">
            <path
              d="M150 182c18-6 34-16 47-30"
              stroke={`url(#${id("fur")})`}
              strokeWidth="17"
              strokeLinecap="round"
              fill="none"
            />
            <circle cx="200" cy="149" r="11" fill={`url(#${id("face")})`} />
            <path d="M205 143l12-8" stroke="#FFFFFF" strokeWidth="6" strokeLinecap="round" />
          </g>
        )}
        <g className="pet-head">
          <path d="M66 94 50 30c-2-9 6-13 13-8l44 40Z" fill={`url(#${id("fur")})`} />
          <path d="M70 82 62 44l26 24Z" fill="#E0FAFA" />
          <path className="pet-ear-tip" d="M50 30c-2-9 6-13 13-8l6 6-15 13Z" fill="#FFB800" />
          <path d="M174 94 190 30c2-9-6-13-13-8l-44 40Z" fill={`url(#${id("fur")})`} />
          <path d="M170 82 178 44l-26 24Z" fill="#E0FAFA" />
          <path className="pet-ear-tip" d="M190 30c2-9-6-13-13-8l-6 6 15 13Z" fill="#FFB800" />
          <path
            d="M120 58c47 0 73 28 73 62 0 37-31 61-73 61s-73-24-73-61c0-34 26-62 73-62Z"
            fill={`url(#${id("fur")})`}
          />
          <path
            d="M120 100c27 0 47 14 47 36 0 23-20 39-47 39s-47-16-47-39c0-22 20-36 47-36Z"
            fill={`url(#${id("face")})`}
          />
          <path d="M62 128c10 12 24 16 36 12-14-2-26-10-36-24Z" fill="#FFFFFF" opacity="0.85" />
          <path d="M178 128c-10 12-24 16-36 12 14-2 26-10 36-24Z" fill="#FFFFFF" opacity="0.85" />
          {happy ? (
            <>
              <path
                d="M84 121q11-12 22 0"
                stroke="#071928"
                strokeWidth="6"
                strokeLinecap="round"
                fill="none"
              />
              <path
                d="M134 121q11-12 22 0"
                stroke="#071928"
                strokeWidth="6"
                strokeLinecap="round"
                fill="none"
              />
            </>
          ) : (
            <>
              <ellipse cx="95" cy="119" rx="10.5" ry="12.5" fill={`url(#${id("dark")})`} />
              <ellipse cx="145" cy="119" rx="10.5" ry="12.5" fill={`url(#${id("dark")})`} />
              <circle cx="99" cy="114" r="3.6" fill="#FFFFFF" />
              <circle cx="149" cy="114" r="3.6" fill="#FFFFFF" />
              <circle cx="92" cy="124" r="1.6" fill="#00D2D3" />
              <circle cx="142" cy="124" r="1.6" fill="#00D2D3" />
            </>
          )}
          <path
            className="pet-collar"
            d="M86 176c19 12 49 12 68 0"
            stroke="#FFB800"
            strokeWidth="8"
            strokeLinecap="round"
            fill="none"
          />
          <ellipse cx="80" cy="140" rx="9" ry="5" fill="#FF9DBA" opacity="0.55" />
          <ellipse cx="160" cy="140" rx="9" ry="5" fill="#FF9DBA" opacity="0.55" />
          <path d="M113 138h14c0 6-3 9-7 9s-7-3-7-9Z" fill={`url(#${id("dark")})`} />
          {speaking ? <ellipse className="pet-voice-mouth" cx="120" cy="156" rx="10" ry="8" fill="#071928" /> : happy ? (
            <>
              <path d="M104 151q16 20 32 0Z" fill="#071928" />
              <path d="M113 159q7 6 14 0" fill="#FF8FB1" />
            </>
          ) : (
            <path
              d="M111 153q4.5 5 9 0q4.5 5 9 0"
              stroke="#071928"
              strokeWidth="3"
              strokeLinecap="round"
              fill="none"
            />
          )}
          <path
            d="M53 114C53 64 84 40 120 40s67 24 67 74"
            stroke={`url(#${id("dark")})`}
            strokeWidth="9"
            strokeLinecap="round"
            fill="none"
          />
          <rect x="39" y="100" width="23" height="40" rx="11" fill={`url(#${id("dark")})`} />
          <rect
            className="pet-headset-light"
            x="44"
            y="108"
            width="6"
            height="24"
            rx="3"
            fill="#00D2D3"
          />
          <rect x="178" y="100" width="23" height="40" rx="11" fill={`url(#${id("dark")})`} />
          <rect
            className="pet-headset-light"
            x="190"
            y="108"
            width="6"
            height="24"
            rx="3"
            fill="#00D2D3"
          />
          <path
            d="M190 136c0 25-17 38-41 40"
            stroke="#071928"
            strokeWidth="5"
            strokeLinecap="round"
            fill="none"
          />
          <circle className="pet-mic-glow" cx="147" cy="176" r="7" fill="#FFB800" />
        </g>
        <g className="pet-sparkles">
          <path d="M30 70l3 8 8 3-8 3-3 8-3-8-8-3 8-3Z" fill="#FFB800" />
          <path d="M214 82l2 5 5 2-5 2-2 5-2-5-5-2 5-2Z" fill="#FFB800" />
        </g>
      </svg>
    </div>
  );
}
