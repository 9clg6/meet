import { useQuery } from '@tanstack/react-query'
import type { Sdk } from '@linagora/twake-sdk'
import { keys } from '@/api/queryKeys'
import { useUser } from '@/features/auth/api/useUser'
import { fetchStackToken, isStackToken, platformClient } from './platformClient'

// Copied next to the app by the build (vite.config.ts): the script finds its
// fonts from its own URL
const SCRIPT_URL = '/assets/twake-standalone/twake-standalone.js'

/** True when Meet is framed: by the Twake shell, a cozy intent or the SDK. */
export const isFramed = () => window !== window.top

// The script of @linagora/twake-standalone defines <twake-bar>. Added by a
// script of the page, so a `strict-dynamic` policy lets it run
const defineTwakeBar = async () => {
  if (!customElements.get('twake-bar')) {
    await new Promise<void>((resolve, reject) => {
      const script = document.createElement('script')
      script.src = SCRIPT_URL
      script.onload = () => resolve()
      script.onerror = () => reject(new Error('twake-standalone not loaded'))
      document.head.appendChild(script)
    })
  }
  await customElements.whenDefined('twake-bar')
}

// The client of the platform for the bar, or null: no stack token for this
// session (no Twake instance, exchange refused) or no script
const openPlatform = async (): Promise<Sdk | null> => {
  try {
    const token = await fetchStackToken()
    if (!isStackToken(token)) return null
    await defineTwakeBar()
    return platformClient(token)
  } catch {
    return null
  }
}

/**
 * The client the Twake bar reads the platform with, once the user is signed
 * in on a Meet that is not framed. Null means no bar: Meet keeps its header.
 *
 * Used by: TwakeBar, Header.
 */
export const useTwakeBarClient = (): Sdk | null => {
  const { isLoggedIn } = useUser()
  const { data } = useQuery({
    queryKey: [keys.twakeBar],
    queryFn: openPlatform,
    enabled: isLoggedIn === true && !isFramed(),
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
    // a client, not data: kept as it is
    structuralSharing: false,
  })
  return data ?? null
}
