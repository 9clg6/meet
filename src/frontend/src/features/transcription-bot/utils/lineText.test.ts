import { describe, expect, it } from 'vitest'
import { lineTextIn, translationFor } from './lineText'
import { ORIGINAL } from './languageLabel'

describe('translationFor', () => {
  it('matches a region-tagged key on its base code', () => {
    expect(translationFor({ 'en-US': 'Hello' }, 'en')).toBe('Hello')
  })

  it('has nothing without translations', () => {
    expect(translationFor(undefined, 'en')).toBeUndefined()
  })
})

describe('lineTextIn', () => {
  const french = {
    text: ' Bonjour à tous.',
    language: 'fr-FR',
    translations: { en: 'Hello everyone.' },
  }

  it('shows the spoken text in the original language', () => {
    expect(lineTextIn(french, ORIGINAL)).toEqual({
      text: 'Bonjour à tous.',
      translated: false,
    })
  })

  it('shows the translation in the chosen language', () => {
    expect(lineTextIn(french, 'en')).toEqual({
      text: 'Hello everyone.',
      translated: true,
    })
  })

  it('shows nothing while the translation has not arrived', () => {
    expect(
      lineTextIn({ text: 'Afin que vous', language: 'fr-FR' }, 'en')
    ).toBeUndefined()
    // The ASR has not detected the language of the first partials yet.
    expect(lineTextIn({ text: 'Afin que' }, 'en')).toBeUndefined()
  })

  it('never shows another translation in place of the chosen one', () => {
    expect(
      lineTextIn({ ...french, translations: { de: 'Hallo zusammen.' } }, 'en')
    ).toBeUndefined()
  })

  it('shows a line already spoken in the chosen language as said', () => {
    const english = {
      text: 'Good morning.',
      language: 'en-GB',
      translations: { en: 'Hello.' },
    }
    expect(lineTextIn(english, 'en')).toEqual({
      text: 'Good morning.',
      translated: false,
    })
    expect(lineTextIn({ text: 'Good morning.', language: 'en' }, 'en')).toEqual(
      { text: 'Good morning.', translated: false }
    )
  })

  it('shows nothing for a blank line', () => {
    expect(lineTextIn({ text: '  ' }, ORIGINAL)).toBeUndefined()
    expect(
      lineTextIn({ text: 'Bonjour', translations: { en: ' ' } }, 'en')
    ).toBeUndefined()
  })
})
