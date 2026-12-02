// Client for the dashboard API (api/main.py). Same origin: in development Vite proxies /api.
import { useCallback, useEffect, useRef, useState } from 'react'

export type Label = 'measured' | 'sourced' | 'estimated' | 'assumed' | 'unknown'
export type JobStatus = 'queued' | 'running' | 'done' | 'failed' | 'cancelled' | 'timeout'

export interface Job<R = any> {
  id: string
  tool: string
  params: Record<string, unknown>
  status: JobStatus
  created: number
  started: number | null
  finished: number | null
  elapsed_s: number | null
  max_seconds: number
  expected_seconds: number | null
  exit_code: number | null
  result: R | null
  error: string | null
  queue_position?: number | null
}

export interface ToolsInfo {
  tools: { name: string; title: string; label: Label; command_hint: string }[]
  access_code_required: boolean
  max_running: number
  cpus: number
}

const CODE_KEY = 'quomms.accessCode'

export function getCode(): string {
  try { return localStorage.getItem(CODE_KEY) ?? '' } catch { return '' }
}
export function setCode(v: string) {
  try { localStorage.setItem(CODE_KEY, v) } catch { /* storage unavailable: keep in memory only */ }
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

function detail(body: any, status: number): string {
  const d = body?.detail
  if (Array.isArray(d)) return d.map((e: any) => `${(e.loc ?? []).slice(1).join('.') || 'params'}: ${e.msg}`).join('; ')
  return typeof d === 'string' ? d : `HTTP ${status}`
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) }
  if (init.body) headers['Content-Type'] = 'application/json'
  const code = getCode()
  if (code) headers['X-Access-Code'] = code
  const r = await fetch(path, { ...init, headers })
  const body = await r.json().catch(() => null)
  if (!r.ok) throw new ApiError(r.status, detail(body, r.status))
  return body as T
}

/** Fetch once on mount. */
export function useApi<T>(path: string) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    let live = true
    api<T>(path).then((d) => live && setData(d)).catch((e) => live && setError(e.message))
    return () => { live = false }
  }, [path])
  return { data, error }
}

const TERMINAL: JobStatus[] = ['done', 'failed', 'cancelled', 'timeout']
export const isTerminal = (s?: JobStatus) => !!s && TERMINAL.includes(s)

/**
 * One job per tool card: submit, poll status and log, cancel. The current job id is kept
 * in localStorage so a reload picks the run up again.
 */
export function useJob<R = any>(tool: string) {
  const key = `quomms.job.${tool}`
  const [job, setJob] = useState<Job<R> | null>(null)
  const [log, setLog] = useState('')
  const [error, setError] = useState<string | null>(null)
  const offset = useRef(0)
  const idRef = useRef<string | null>(null)

  const poll = useCallback(async (id: string) => {
    try {
      const j = await api<Job<R>>(`/api/jobs/${id}`)
      if (idRef.current !== id) return
      setJob(j)
      for (let i = 0; i < 20; i++) {
        const l = await api<{ next_offset: number; text: string }>(`/api/jobs/${id}/log?offset=${offset.current}`)
        if (idRef.current !== id || !l.text) break
        offset.current = l.next_offset
        setLog((s) => s + l.text)
      }
      return j
    } catch (e: any) {
      if (e instanceof ApiError && e.status === 404) {
        try { localStorage.removeItem(key) } catch { /* ignore */ }
        if (idRef.current === id) { idRef.current = null; setJob(null) }
      } else setError(e.message)
    }
  }, [key])

  useEffect(() => {
    let saved: string | null = null
    try { saved = localStorage.getItem(key) } catch { /* ignore */ }
    if (saved) { idRef.current = saved; poll(saved) }
  }, [key, poll])

  useEffect(() => {
    if (!job || isTerminal(job.status)) return
    const t = setInterval(() => idRef.current && poll(idRef.current), 1000)
    return () => clearInterval(t)
  }, [job, poll])

  const submit = useCallback(async (params: Record<string, unknown>) => {
    setError(null)
    try {
      const j = await api<Job<R>>('/api/jobs', { method: 'POST', body: JSON.stringify({ tool, params }) })
      idRef.current = j.id
      offset.current = 0
      setLog('')
      setJob(j)
      try { localStorage.setItem(key, j.id) } catch { /* ignore */ }
    } catch (e: any) { setError(e.message) }
  }, [tool, key])

  const cancel = useCallback(async () => {
    if (!idRef.current) return
    try { setJob(await api<Job<R>>(`/api/jobs/${idRef.current}`, { method: 'DELETE' })) } catch (e: any) { setError(e.message) }
  }, [])

  const clear = useCallback(() => {
    idRef.current = null; offset.current = 0; setJob(null); setLog(''); setError(null)
    try { localStorage.removeItem(key) } catch { /* ignore */ }
  }, [key])

  return { job, log, error, submit, cancel, clear, busy: !!job && !isTerminal(job.status) }
}
