// Small previews on the Lab home cards: the shape of what each tool returns.
import type { ReactNode } from 'react'

const A = '#9BB27C', G = '#C9A15B', S = '#7FA7B0', M = '#98A39E', L = '#3A4752'
const Box = ({ children }: { children: ReactNode }) => <svg viewBox="0 0 160 60" aria-hidden="true">{children}</svg>

export const PREVIEW: Record<string, ReactNode> = {
  // costs of every attack, the cheapest one marked
  estimator: <Box><g strokeWidth="2"><line x1="40" x2="70" y1="12" y2="12" stroke={A} /><line x1="40" x2="95" y1="24" y2="24" stroke={L} />
    <line x1="40" x2="120" y1="36" y2="36" stroke={L} /><line x1="40" x2="140" y1="48" y2="48" stroke={L} /></g>
    <circle cx="70" cy="12" r="3" fill={A} /><line x1="70" x2="70" y1="4" y2="56" stroke={A} strokeDasharray="2 3" /></Box>,
  // block size growing tour by tour until the secret comes out
  g6k: <Box><path d="M15,50 L35,50 L35,42 L55,42 L55,34 L75,34 L75,27 L95,27 L95,21 L115,21" fill="none" stroke={S} strokeWidth="1.6" />
    <line x1="15" x2="150" y1="17" y2="17" stroke={G} strokeDasharray="3 3" /><circle cx="115" cy="21" r="4" fill={A} /></Box>,
  // Grover: probability gathered on the partners
  quantum: <Box><g fill={L}><rect x="30" y="44" width="9" height="8" /><rect x="44" y="47" width="9" height="5" /><rect x="72" y="47" width="9" height="5" />
    <rect x="86" y="44" width="9" height="8" /><rect x="128" y="46" width="9" height="6" /></g>
    <g fill={A}><rect x="58" y="14" width="9" height="38" /><rect x="100" y="18" width="9" height="34" /><rect x="114" y="16" width="9" height="36" /></g>
    <line x1="26" x2="142" y1="52" y2="52" stroke={L} /></Box>,
  // messages between the two sides, bar = bytes
  handshake: <Box><line x1="30" x2="30" y1="6" y2="56" stroke={L} /><line x1="130" x2="130" y1="6" y2="56" stroke={L} />
    <g stroke={S} strokeWidth="1.4"><line x1="30" x2="126" y1="16" y2="16" /><line x1="130" x2="34" y1="32" y2="32" /><line x1="30" x2="126" y1="48" y2="48" /></g>
    <g fill={G}><rect x="50" y="19" width="60" height="3" /><rect x="52" y="35" width="56" height="3" /><rect x="70" y="51" width="20" height="3" /></g></Box>,
  // packets with headers, then delay and airtime
  link: <Box><rect x="14" y="14" width="6" height="14" fill={M} /><rect x="20" y="14" width="26" height="14" fill={S} />
    <rect x="50" y="14" width="6" height="14" fill={M} /><rect x="56" y="14" width="26" height="14" fill={S} />
    <rect x="86" y="14" width="6" height="14" fill={M} /><rect x="92" y="14" width="14" height="14" fill={S} />
    <rect x="14" y="38" width="34" height="8" fill={L} /><rect x="48" y="38" width="80" height="8" fill={G} /></Box>,
  // migration, then secrecy lifetime, against the horizon
  mosca: <Box><line x1="14" x2="150" y1="44" y2="44" stroke={L} /><rect x="18" y="26" width="34" height="10" fill={G} />
    <rect x="52" y="26" width="70" height="10" fill={S} /><line x1="104" x2="104" y1="12" y2="50" stroke={A} strokeWidth="1.6" />
    <rect x="104" y="38" width="18" height="4" fill={A} opacity=".6" /></Box>,
}
