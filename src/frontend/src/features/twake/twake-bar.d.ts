import type { DetailedHTMLProps, HTMLAttributes } from 'react'
import type { Sdk } from '@linagora/twake-sdk'

// <twake-bar> of @linagora/twake-standalone, which ships no types
declare global {
  interface TwakeBarElement extends HTMLElement {
    // write only
    sdk: Sdk | null
  }
}

declare module 'react' {
  namespace JSX {
    interface IntrinsicElements {
      'twake-bar': DetailedHTMLProps<
        HTMLAttributes<TwakeBarElement>,
        TwakeBarElement
      > & {
        'app-slug': string
        'app-name': string
        'app-icon': string
        'app-text-icon'?: string
        locale?: string
        theme?: 'light' | 'dark'
      }
    }
  }
}
