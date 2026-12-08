import React from 'react';

// Simple line icons drawn on a 24x24 grid
const PATHS = {
  hook: <><path d="M14 2v8" /><path d="M14 10v4a4 4 0 0 1-8 0v-2" /><path d="m4 14 2-2 2 2" /></>,
  key: <><circle cx="8" cy="15" r="4" /><path d="m11 12 9-9" /><path d="m17 6 3 3" /><path d="m14 9 2 2" /></>,
  eye: <><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /><path d="M3 3l18 18" /></>,
  globe: <><circle cx="12" cy="12" r="9" /><path d="M3 12h18" /><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18z" /></>,
  qr: <><rect x="3" y="3" width="7" height="7" /><rect x="14" y="3" width="7" height="7" /><rect x="3" y="14" width="7" height="7" /><path d="M14 14h3v3h-3zM20 14v.01M14 20h.01M17 17h4v4" /></>,
  lock: <><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></>,
  mask: <><path d="M3 7c3-2 15-2 18 0 0 7-3 11-9 11S3 14 3 7z" /><path d="M8 11h2M14 11h2" /></>,
  id: <><rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="9" cy="11" r="2" /><path d="M6 16c1-2 5-2 6 0M15 10h3M15 13h3" /></>,
  wave: <><path d="M2 12h2M6 8v8M10 5v14M14 8v8M18 10v4M22 12h0" /></>,
  card: <><rect x="2" y="5" width="20" height="14" rx="2" /><path d="M2 10h20M6 15h4" /></>,
  shield: <><path d="M12 2 20 6v6c0 5-3.5 8.5-8 10C7.5 20.5 4 17 4 12V6z" /><path d="m8.5 12 2.5 2.5 4.5-5" /></>,
  warn: <><path d="M12 3 2 20h20z" /><path d="M12 10v4M12 17v.01" /></>,
  search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></>,
  foot: <><path d="M8 3c2 0 3 2 3 5s-1 5-3 5-3-2-3-5 1-5 3-5zM6 16h4v3a2 2 0 0 1-4 0z" /><path d="M16 7c2 0 3 2 3 5s-1 5-3 5-3-2-3-5 1-5 3-5z" /></>,
  download: <><path d="M12 3v12M7 10l5 5 5-5" /><path d="M4 20h16" /></>,
  wifi: <><path d="M2 9a15 15 0 0 1 20 0M5 13a10 10 0 0 1 14 0M8.5 16.5a5 5 0 0 1 7 0" /><path d="M12 20h.01" /></>,
  bug: <><rect x="7" y="7" width="10" height="13" rx="5" /><path d="M12 7V4M9 4l1.5 2M15 4l-1.5 2M3 12h4M17 12h4M4 18l3-2M20 18l-3-2M4 6l3 2M20 6l-3 2" /></>,
  check: <path d="m5 12 5 5 9-10" />,
  x: <path d="M6 6l12 12M18 6 6 18" />,
};

export const Icon = ({name, size = 48, color = '#15161b', stroke = 2}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color}
       strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round">
    {PATHS[name] || PATHS.shield}
  </svg>
);

export const Logo = ({size = 34}) => (
  <svg width={size} height={size} viewBox="0 0 30 30">
    <path d="M15 2 27 7v8c0 7-5 11-12 13C8 26 3 22 3 15V7z" fill="#ffcf2e" stroke="#15161b" strokeWidth="2.5" />
    <path d="m10 15 4 4 7-8" fill="none" stroke="#15161b" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);
