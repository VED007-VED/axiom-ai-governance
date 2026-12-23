interface BrandLogoProps {
  size?: number;
  showText?: boolean;
  subtitle?: string;
}

export function BrandLogo({ size = 38, showText = true, subtitle = 'Explainable AI Governance' }: BrandLogoProps) {
  return (
    <div className="brand-lockup">
      <svg
        width={size}
        height={size}
        viewBox="0 0 64 64"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-label="Axiom Logo"
        className="brand-mark"
      >
        <defs>
          <linearGradient id="axiomHex" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#0ea5e9" />
            <stop offset="52%" stopColor="#2563eb" />
            <stop offset="100%" stopColor="#4f46e5" />
          </linearGradient>
          <linearGradient id="axiomAccent" x1="20" y1="32" x2="46" y2="24" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#34d399" />
            <stop offset="100%" stopColor="#a7f3d0" />
          </linearGradient>
        </defs>
        <polygon points="32,3 57,17.5 57,46.5 32,61 7,46.5 7,17.5" fill="url(#axiomHex)" />
        <polygon
          points="32,11 49,21 49,43 32,53 15,43 15,21"
          stroke="rgba(255,255,255,0.42)"
          strokeWidth="2"
          fill="rgba(15, 23, 42, 0.16)"
        />
        <circle cx="32" cy="11" r="2.2" fill="#7dd3fc" />
        <circle cx="49" cy="21" r="2.2" fill="#7dd3fc" />
        <circle cx="15" cy="43" r="2.2" fill="#34d399" />
        <path
          d="M22.5 33L29.5 40L42.5 24.5"
          stroke="url(#axiomAccent)"
          strokeWidth="4.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      {showText && (
        <div className="brand-text">
          <div className="brand-name">
            AXIOM <span className="brand-badge">v1.0</span>
          </div>
          <div className="brand-subtitle">{subtitle}</div>
        </div>
      )}
    </div>
  );
}

