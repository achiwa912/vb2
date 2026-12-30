import { ref } from 'vue'
import { defineStore } from 'pinia'
import { client } from '@/api/client'
import type { components } from '@/types/api'
import { toastRef } from '@/lib/toast'

type GglAuthResp = components['schemas']['GglAuthResp']
type LangSchema = components['schemas']['LangSchema']

export const useUserStore = defineStore('user', () => {
  const user_id = ref<number | null>(null)
  const email = ref<string | null>(null)
  const name = ref<string | null>(null)
  const langs = ref<LangSchema[]>([])
  const voices = ref<Record<string, string>>({}) // eg, { "ja-JP": "Kyoko" }

  const langStrDict: Record<string, string> = {
    // English
    "en-US": "English (US)",
    "en-GB": "English (UK)",
    "en-AU": "English (Australia)",

    // East Asia
    "zh-CN": "Chinese (Simplified)",
    "zh-TW": "Chinese (Traditional)",
    "ja-JP": "Japanese",
    "ko-KR": "Korean",

    // South Asia
    "hi-IN": "Hindi",
    "bn-IN": "Bengali",
    "ur-PK": "Urdu",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",

    // Southeast Asia
    "id-ID": "Indonesian",
    "vi-VN": "Vietnamese",
    "th-TH": "Thai",
    "ms-MY": "Malay",
    "fil-PH": "Filipino",

    // Europe
    "es-ES": "Spanish (Spain)",
    "es-MX": "Spanish (Mexico)",
    "fr-FR": "French",
    "de-DE": "German",
    "it-IT": "Italian",
    "pt-BR": "Portuguese (Brazil)",
    "pt-PT": "Portuguese (Portugal)",
    "ru-RU": "Russian",
    "uk-UA": "Ukrainian",
    "pl-PL": "Polish",
    "nl-NL": "Dutch",
    "sv-SE": "Swedish",
    "da-DK": "Danish",
    "fi-FI": "Finnish",
    "el-GR": "Greek",
    "tr-TR": "Turkish",

    // Middle East
    "ar-SA": "Arabic",
    "he-IL": "Hebrew",
    "fa-IR": "Persian",
  }

  const langStr = (lang: string) => {
    let retStr = langStrDict[lang]
    if (!retStr) retStr = lang
    return retStr
  }

  const getRate = (lang: string | undefined) => {
    return langs.value.find((l) => l.lang === lang)?.rate
  }
  
  // return true if close modal required
  async function saveLangs() {
    let data, error, response
    let isFailed = false
    try {
      ({ data, error, response } = await client.PUT('/api/langs', {
	body: { langs: langs.value },
      }))
    } catch (err) {
      isFailed = true
      error = err
    }
    if (isFailed || !response?.ok || !data) {
      toastRef.value?.showAlert(`Failed to save languages to server: ${response?.status} ${error}`, 'error')
      return false
    }
    langs.value = data.langs ?? []

    localStorage.setItem(`vb2:${user_id.value}:langs`, JSON.stringify(langs.value))
    localStorage.setItem(`vb2:${user_id.value}:voices`, JSON.stringify(voices.value))
    toastRef.value?.showAlert('Successfully saved languages', 'success')
    return true
  }
  
  async function loadLangs() {
    let data, error, response
    let saved
    const uid = user_id.value
    try {
      ({ data, error, response } = await client.GET('/api/langs'))
    } catch (err) {
      error = err
    }
    if (uid !== user_id.value) return  // user changed or logged out?
    if (response?.ok) {
      langs.value = data?.langs ?? [] // flatten
      localStorage.setItem(`vb2:${user_id.value}:langs`, JSON.stringify(langs.value))
    } else {
      console.log('userStore.loadLangs - failed reading langs from server', error)
      if (response?.status == 401) return
      saved =  localStorage.getItem(`vb2:${user_id.value}:langs`)
      if (saved) {
	langs.value = JSON.parse(saved)
      } else {
	langs.value = []
      }
    }
    saved = localStorage.getItem(`vb2:${user_id.value}:voices`)
    if (saved) {
      voices.value = JSON.parse(saved)
    } else {
      voices.value = {}
    }
  }

  async function setUser(user: GglAuthResp) {
    user_id.value = user.user_id
    email.value = user.email
    name.value = user.name
    localStorage.setItem('vb2:user', JSON.stringify(user))
    await loadLangs()
  }

  function unsetUser() {
    langs.value = []
    voices.value = {}
    user_id.value = null
    email.value = null
    name.value = null
    localStorage.removeItem('vb2:user')
  }
  
  async function loadUser() {
    const saved = localStorage.getItem('vb2:user')
    if (saved) {
      const user = JSON.parse(saved)
      user_id.value = user.user_id
      email.value = user.email
      name.value = user.name
      await loadLangs()
    }
  }
  
  return { user_id, email, name, langs, voices, langStrDict, langStr, getRate, setUser, unsetUser, loadUser, loadLangs, saveLangs }
})
