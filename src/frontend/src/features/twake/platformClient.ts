import { createSdk, type Sdk } from '@linagora/twake-sdk'
import { fetchApi } from '@/api/fetchApi'

/** What POST stack-token/ answers. */
export type StackToken = { access_token: string; platform_url: string }

export const isStackToken = (
  token: Partial<StackToken> | undefined
): token is StackToken =>
  typeof token?.access_token === 'string' &&
  typeof token.platform_url === 'string'

export const fetchStackToken = () =>
  fetchApi<StackToken>('stack-token/', { method: 'POST' })

/**
 * The client of the Twake platform: the Twake SDK, on the stack token of the
 * Meet API, asked again when the platform refuses it (null: the SDK logs out).
 * The token is never logged, stored or put in a URL.
 *
 * Used by: intentService (the client of cozy-interapp), useTwakeBarClient.
 */
export const platformClient = (first: StackToken): Sdk =>
  createSdk({
    platformURL: first.platform_url,
    getAccessToken: async (reason) => {
      if (reason === 'init') return { accessToken: first.access_token }
      try {
        const token = await fetchStackToken()
        return isStackToken(token) ? { accessToken: token.access_token } : null
      } catch {
        return null
      }
    },
  })
