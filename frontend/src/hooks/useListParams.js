import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

// Status filter + page number kept in the URL (?status=…&page=…), so Back and
// refresh keep the user's place.
export function useListParams(defaultStatus = '') {
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? defaultStatus
  const page = Math.max(1, Number(params.get('page')) || 1)

  const set = useCallback(
    (next) =>
      setParams((prev) => {
        const p = new URLSearchParams(prev)
        for (const [k, v] of Object.entries(next)) {
          if (v === null || v === undefined) p.delete(k)
          else p.set(k, String(v))
        }
        if (p.get('page') === '1') p.delete('page')
        return p
      }),
    [setParams],
  )

  const setStatus = useCallback((s) => set({ status: s, page: null }), [set])
  const setPage = useCallback((n) => set({ page: n }), [set])

  return { status, page, setStatus, setPage }
}
