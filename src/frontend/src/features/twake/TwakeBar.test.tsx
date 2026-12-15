// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { createSdk } from '@linagora/twake-sdk'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '@/api/ApiError'
import { fetchApi } from '@/api/fetchApi'
import { logout } from '@/features/auth/utils/logout'
import { TwakeBar } from './TwakeBar'

/*
 * The Twake bar on a Meet that is not framed: <twake-bar> gets the client of
 * the platform, made from the stack token of the Meet API. The script of the
 * element is a stub: jsdom loads no script.
 */

const session = vi.hoisted(() => ({
  isLoggedIn: true as boolean | undefined,
}))

vi.mock('@/api/fetchApi', () => ({ fetchApi: vi.fn() }))
vi.mock('@linagora/twake-sdk', () => ({ createSdk: vi.fn() }))
vi.mock('@/features/auth/api/useUser', () => ({
  useUser: () => ({ isLoggedIn: session.isLoggedIn }),
}))
vi.mock('@/features/auth/utils/logout', () => ({ logout: vi.fn() }))
vi.mock('react-i18next', () => ({
  useTranslation: () => ({ i18n: { language: 'fr-FR' } }),
}))

const TOKEN = {
  access_token: 'stack-token-secret',
  platform_url: 'https://alice.twake.example',
}
const SCRIPT = 'script[src="/assets/twake-standalone/twake-standalone.js"]'

const sdk = { status: 'ready' }

const renderBar = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <TwakeBar />
    </QueryClientProvider>
  )

const bar = () => document.querySelector<TwakeBarElement>('twake-bar')

// The stack token was asked and its answer handled
const settled = async () => {
  await waitFor(() => expect(fetchApi).toHaveBeenCalled())
  await new Promise((resolve) => setTimeout(resolve))
}

describe('TwakeBar', () => {
  beforeEach(() => {
    session.isLoggedIn = true
    vi.mocked(fetchApi).mockResolvedValue(TOKEN)
    vi.mocked(createSdk).mockReturnValue(sdk as never)
  })

  afterEach(() => {
    cleanup()
    vi.clearAllMocks()
    vi.restoreAllMocks()
    document.head.querySelector(SCRIPT)?.remove()
  })

  // First: an element stays defined for the tests that follow
  it('loads the script of the bar, then shows it', async () => {
    renderBar()

    const script = await waitFor(() => {
      const found = document.head.querySelector<HTMLScriptElement>(SCRIPT)
      expect(found).not.toBe(null)
      return found
    })
    expect(bar()).toBe(null)

    customElements.define('twake-bar', class extends HTMLElement {})
    script?.onload?.(new Event('load'))

    await waitFor(() => expect(bar()).not.toBe(null))
  })

  it('gives the bar the client of the stack token', async () => {
    renderBar()

    await waitFor(() => expect(bar()?.sdk).toBe(sdk))
    expect(vi.mocked(fetchApi).mock.calls).toEqual([
      ['stack-token/', { method: 'POST' }],
    ])
    expect(vi.mocked(createSdk).mock.calls[0][0].platformURL).toBe(
      TOKEN.platform_url
    )
    expect(bar()?.getAttribute('app-slug')).toBe('visio')
    expect(bar()?.getAttribute('locale')).toBe('fr')
    expect(document.head.querySelector(SCRIPT)).toBe(null)
  })

  it('logs out of Meet when the user logs out from the bar', async () => {
    renderBar()
    await waitFor(() => expect(bar()).not.toBe(null))

    bar()?.dispatchEvent(new Event('logout'))

    expect(logout).toHaveBeenCalledTimes(1)
  })

  it.each([
    ['is not on a Twake instance', new ApiError(409, {})],
    ['has an id token the stack refuses', new ApiError(401, {})],
    ['got no token', {}],
  ])('shows no bar when the session %s', async (_case, answer) => {
    if (answer instanceof ApiError) {
      vi.mocked(fetchApi).mockRejectedValue(answer)
    } else {
      vi.mocked(fetchApi).mockResolvedValue(answer)
    }
    renderBar()

    await settled()

    expect(bar()).toBe(null)
    expect(createSdk).not.toHaveBeenCalled()
  })

  it.each([
    ['signed out', false],
    ['not known yet', undefined],
  ])('asks no stack token while the user is %s', async (_case, isLoggedIn) => {
    session.isLoggedIn = isLoggedIn
    renderBar()

    await new Promise((resolve) => setTimeout(resolve))

    expect(fetchApi).not.toHaveBeenCalled()
    expect(bar()).toBe(null)
  })

  it('does nothing when Meet is framed', async () => {
    vi.spyOn(window, 'top', 'get').mockReturnValue({} as Window)
    renderBar()

    await new Promise((resolve) => setTimeout(resolve))

    expect(fetchApi).not.toHaveBeenCalled()
    expect(bar()).toBe(null)
  })
})
