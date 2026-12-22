import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { css } from '@/styled-system/css'
import { logout } from '@/features/auth/utils/logout'
import { getEnv } from '@/utils/getEnv'
import { isFramed, useTwakeBarClient } from './useTwakeBarClient'

// The container app of Meet on the platform: the stack token is its token
const APP_SLUG = 'visio'

const PlatformBar = () => {
  const sdk = useTwakeBarClient()
  const { i18n } = useTranslation()
  const element = useRef<TwakeBarElement>(null)

  useEffect(() => {
    const bar = element.current
    if (!bar || !sdk) return
    const handleLogout = () => void logout()
    bar.sdk = sdk
    bar.addEventListener('logout', handleLogout)
    return () => {
      bar.removeEventListener('logout', handleLogout)
      bar.sdk = null
    }
  }, [sdk])

  if (!sdk) return null
  return (
    // Above the page, menus of the bar included
    <div
      className={css({
        flexShrink: 0,
        position: 'sticky',
        top: 0,
        zIndex: 10,
      })}
    >
      <twake-bar
        ref={element}
        app-slug={APP_SLUG}
        app-name={getEnv('VITE_APP_TITLE') ?? ''}
        app-icon="/assets/twake/visio-icon.svg"
        app-text-icon="/assets/twake/visio-text.svg"
        locale={i18n.language.split('-')[0]}
        theme="light"
      />
    </div>
  )
}

/**
 * The top bar of the Twake platform (`<twake-bar>` of
 * @linagora/twake-standalone, in its own shadow tree), for a user signed in
 * on a Twake instance. Nothing when Meet is framed: the Twake shell has its
 * own bar, an intent or the SDK have none.
 *
 * Used by: Layout.
 */
export const TwakeBar = () => (isFramed() ? null : <PlatformBar />)
