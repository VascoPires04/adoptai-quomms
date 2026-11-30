import '../../shared/fonts'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../calculator.css'
import '../../shared/nav.css'
import { Calculator } from './Calculator'

createRoot(document.getElementById('root')!).render(<StrictMode><Calculator /></StrictMode>)
