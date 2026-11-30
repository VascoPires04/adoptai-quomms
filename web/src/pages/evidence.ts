// Evidence page: the landing lattice in the hero, shifted right so the text has room.
import { startLattice } from '../shared/lattice'

const cv = document.getElementById('cv') as HTMLCanvasElement
startLattice(cv, { cx: innerWidth < 640 ? 0.5 : 0.68, cy: 0.5, scale: innerWidth < 640 ? 0.8 : 0.95 })
