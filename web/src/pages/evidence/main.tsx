import '../../shared/fonts'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../evidence.css'
import '../../shared/nav.css'
import { Evidence } from './Evidence'

createRoot(document.getElementById('root')!).render(<StrictMode><Evidence /></StrictMode>)
