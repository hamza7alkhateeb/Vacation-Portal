import { useCallback, useEffect, useState } from 'react'

// Runs `fn` (returning a promise) on mount and whenever `deps` change.
// Keeps the previous data while reloading so tables don't flicker.
export function useAsync(fn, deps) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const [nonce, setNonce] = useState(0)

  useEffect(() => {
    let cancelled = false
    setState((s) => ({ ...s, loading: true, error: null }))
    fn()
      .then((data) => !cancelled && setState({ data, error: null, loading: false }))
      .catch((error) => !cancelled && setState({ data: null, error, loading: false }))
    return () => {
      cancelled = true
    }
    // `fn` is recreated every render; `deps` says when to re-run.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce])

  const reload = useCallback(() => setNonce((n) => n + 1), [])
  const setData = useCallback((data) => setState((s) => ({ ...s, data })), [])

  return { ...state, reload, setData }
}
