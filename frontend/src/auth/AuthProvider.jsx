import { useCallback, useEffect, useMemo, useState } from 'react'
import { ApiError, authApi, setCsrfToken } from '../api.js'
import { AuthContext } from './AuthContext.js'

// Holds the logged-in user. The server session is the source of truth:
// on load we ask /me; a 401/403 just means "not logged in".
export default function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    authApi
      .me()
      .then((me) => !cancelled && setUser(me))
      .catch((err) => {
        if (!(err instanceof ApiError && [401, 403].includes(err.status))) console.error(err)
      })
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (username, password) => {
    const data = await authApi.login(username, password)
    setCsrfToken(data.csrfToken) // Django rotates the CSRF token on login
    setUser(data.user)
    return data.user
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      setCsrfToken(null)
      setUser(null)
    }
  }, [])

  const value = useMemo(() => ({ user, loading, login, logout }), [user, loading, login, logout])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
