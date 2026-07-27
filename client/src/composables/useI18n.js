import { ref, computed } from 'vue'
import en from '../locales/en'
import ja from '../locales/ja'

const translations = {
  en,
  ja
}

// Load saved locale from localStorage, default to 'en'
const savedLocale = localStorage.getItem('app-locale') || 'en'
const currentLocale = ref(savedLocale)

// Currency is automatically set based on locale (en -> USD, ja -> JPY)
const currentCurrency = computed(() => {
  return currentLocale.value === 'ja' ? 'JPY' : 'USD'
})

export function useI18n() {
  // Walk a dotted key path (e.g. "orders.itemsCount") through a translation
  // object, returning undefined instead of throwing when a segment is missing.
  const resolveKey = (dict, key) => {
    const keys = key.split('.')
    let value = dict
    for (const k of keys) {
      if (value && typeof value === 'object') {
        value = value[k]
      } else {
        return undefined
      }
    }
    return value
  }

  const t = (key, params = {}) => {
    // Minimal singular/plural support: when called with an exact count of 1
    // and a "<key>One" variant exists (e.g. "orders.itemsCountOne"), prefer
    // it so English reads "1 item" instead of "1 items". Only English needs
    // this - Japanese counters don't change with quantity, so ja.js simply
    // has no "One" keys and this lookup silently falls through to the base key.
    let lookupKey = key
    if (params.count === 1) {
      const singularKey = `${key}One`
      if (resolveKey(translations[currentLocale.value], singularKey) !== undefined) {
        lookupKey = singularKey
      }
    }

    let value = resolveKey(translations[currentLocale.value], lookupKey)

    if (value === undefined) {
      // If translation not found, try English as fallback (also honoring
      // the singular preference so the fallback doesn't regress pluralization)
      if (currentLocale.value !== 'en') {
        let fallbackKey = key
        if (params.count === 1 && resolveKey(translations.en, `${key}One`) !== undefined) {
          fallbackKey = `${key}One`
        }
        value = resolveKey(translations.en, fallbackKey)
      }
      if (typeof value !== 'string') {
        // If still not found, return the key itself
        return key
      }
    }

    if (typeof value === 'string') {
      return replacePlaceholders(value, params)
    }

    return key
  }

  const replacePlaceholders = (text, params) => {
    return text.replace(/\{(\w+)\}/g, (match, key) => {
      return params[key] !== undefined ? params[key] : match
    })
  }

  const setLocale = (locale) => {
    if (translations[locale]) {
      currentLocale.value = locale
      localStorage.setItem('app-locale', locale)
    }
  }

  const availableLocales = computed(() => Object.keys(translations))

  const localeName = computed(() => {
    const names = {
      en: 'English',
      ja: '日本語'
    }
    return names[currentLocale.value] || currentLocale.value
  })

  // Translate product names
  const translateProductName = (productName) => {
    if (currentLocale.value === 'ja' && translations.ja.productNames[productName]) {
      return translations.ja.productNames[productName]
    }
    return productName
  }

  // Translate customer names
  const translateCustomerName = (customerName) => {
    if (currentLocale.value === 'ja' && translations.ja.customerNames[customerName]) {
      return translations.ja.customerNames[customerName]
    }
    return customerName
  }

  // Translate warehouse names
  const translateWarehouse = (warehouseName) => {
    if (currentLocale.value === 'ja') {
      // Handle city names
      const cityMap = {
        'San Francisco': 'サンフランシスコ',
        'London': 'ロンドン',
        'Tokyo': '東京'
      }

      if (cityMap[warehouseName]) {
        return cityMap[warehouseName]
      }

      // Handle "Warehouse X-##" pattern
      if (warehouseName.startsWith('Warehouse ')) {
        return warehouseName.replace('Warehouse ', '倉庫')
      }

      return warehouseName
    }
    return warehouseName
  }

  return {
    t,
    setLocale,
    currentLocale: computed(() => currentLocale.value),
    currentCurrency,
    availableLocales,
    localeName,
    translateProductName,
    translateCustomerName,
    translateWarehouse
  }
}
