import { baseCode, ORIGINAL } from './languageLabel'

export type LiveLine = {
  text: string
  // Spoken language of the line ("fr-FR"), when the ASR has detected it.
  language?: string
  // Translations keyed by target language code ("en", "pt-BR").
  translations?: Record<string, string>
}

export type ShownText = {
  text: string
  // True when the text is a translation, false when it is the spoken text.
  translated: boolean
}

/** Translation of a line for a base language, tolerant of region tags on the
 *  stored keys ("en-US" answers "en"). */
export const translationFor = (
  translations: Record<string, string> | undefined,
  lang: string
): string | undefined => {
  if (!translations) return undefined
  if (translations[lang] != null) return translations[lang]
  const hit = Object.entries(translations).find(([k]) => baseCode(k) === lang)
  return hit?.[1]
}

/**
 * What a live line shows in the chosen display language, or `undefined` while
 * it has nothing to show in that language.
 *
 * A line spoken in the chosen language shows its own text, never a rewording.
 * Any other line waits for its translation: falling back to the spoken text
 * would put the newest lines in one language and the older ones in another.
 */
export const lineTextIn = (
  line: LiveLine,
  displayLanguage: string
): ShownText | undefined => {
  const spoken = line.text.trim()
  const sameLanguage =
    !!line.language && baseCode(line.language) === displayLanguage
  if (displayLanguage === ORIGINAL || sameLanguage) {
    return spoken ? { text: spoken, translated: false } : undefined
  }
  const translated = translationFor(line.translations, displayLanguage)?.trim()
  return translated ? { text: translated, translated: true } : undefined
}
