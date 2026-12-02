// Lab Quantum: lookup of precomputed rows (M11 quantum sieving, M10 quantum enumeration).
// Amendment 9 (briefs 2026-12-02): the toy Grover mode is out of the UI. The API route
// `quantum` (api/tools.py QuantumTool) and its tests stay; the toy UI is in git history (7184c0e).
// `server: false`: the lookup needs no backend, so the Lab hides the Offline badge.
import { useLookup } from './QuantumLookup'

export function Quantum() {
  const { side, main } = useLookup()
  return { side, main, server: false }
}
