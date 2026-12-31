import { useI18n } from 'vue-i18n'

/** 22 000 -> "22 tys." */
export const useNumbers = () => {
  const { locale } = useI18n()
  const compact = (count) => count.toLocaleString(locale.value, { notation: 'compact', maximumSignificantDigits: 2 })
  return { compact }
}
