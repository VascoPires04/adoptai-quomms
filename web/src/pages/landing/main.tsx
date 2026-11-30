import '../../shared/fonts'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../../shared/nav.css'
import '../landing.css'
import { Landing } from './Landing'

createRoot(document.getElementById('root')!).render(<StrictMode><Landing /></StrictMode>)
