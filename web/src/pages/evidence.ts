// Evidence page: the landing lattice, fixed behind the whole page; the content scrolls over it.
import { startLattice } from '../shared/lattice'

const cv = document.getElementById('cv') as HTMLCanvasElement
startLattice(cv, { cx: innerWidth < 640 ? 0.5 : 0.7, cy: 0.5, scale: innerWidth < 640 ? 0.85 : 1 })
