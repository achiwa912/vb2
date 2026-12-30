<script setup lang="ts" >
import { ref, onMounted, onUnmounted } from 'vue'
import { useUserStore } from '@/stores/user'
import type { components } from '@/types/api'

type LangSchema = components['schemas']['LangSchema']

const langListModalRef = ref<HTMLDialogElement | null>(null)
const userStore = useUserStore()
const selectedLang = ref<string>('')
const otherLang = ref<string>('')
//const selectedRate = ref<number>(1.1)
const availableVoices = ref<SpeechSynthesisVoice[]>([])
const tmpLangs = ref<LangSchema[]>([])
const tmpVoices = ref<Record<string, string>>({}) // eg, { "ja-JP": "Kyoko" }

const saveLangs = async () => {
  userStore.langs = (tmpLangs.value).map((l) => ({ ...l }))
  userStore.voices = { ...tmpVoices.value }
  if (await userStore.saveLangs()) {
    closeLangListModal()
  }
}

const langVoices = (lang: string) => {
  return availableVoices.value.filter((v) => {
    return v.lang === lang
  })
}

const openLangListModal = () => {
  tmpLangs.value = (userStore.langs).map((l) => ({ ...l }))
  tmpVoices.value = { ...userStore.voices }
  langListModalRef.value?.showModal()
}

const closeLangListModal = () => {
  langListModalRef.value?.close()
}

const addLang = () => {
  if (tmpLangs.value.length>=10) { // max 10 languages
    return
  }

  const langCode = selectedLang.value === 'other' ? otherLang.value : selectedLang.value
  const existingLangs = tmpLangs.value.map(item => item.lang)
  if (existingLangs.find(item => item === langCode)) return
  const entry: LangSchema = {
    lang: langCode,
    rate: 1.1,  // normal by default
  }
  tmpLangs.value.push(entry)
}

const delLang = (idx: number) => {
  tmpLangs.value.splice(idx, 1)
}

const loadVoices = () => {
  if (!('speechSynthesis' in window)) return
  const list = window.speechSynthesis.getVoices()
  if (list.length > 0) {
    availableVoices.value = list
  }
}

onMounted(async () => {
  await userStore.loadLangs()
  if ('speechSynthesis' in window) {
    loadVoices()
    window.speechSynthesis.addEventListener('voiceschanged', loadVoices)
  }
})

onUnmounted(() => {
  if ('speechSynthesis' in window) {
    window.speechSynthesis.removeEventListener('voicechanged', loadVoices)
  }
})

defineExpose({
  openLangListModal,
  closeLangListModal,
})
</script>

<template>
  <!-- LangListModal -->
  <dialog ref="langListModalRef" class="modal modal-bottom sm:modal-middle backdrop:backdrop-blur-sm transition-all duration-300">
    <div class="modal-box p-6 max-h-[85dvh] max-w-xl rounded-2xl border border-base-200/60 shadow-xl bg-base-100/96 backdrop-blur-md flex flex-col">
      <div class="flex items-center justify-between mb-4">
	<h3 class="text-xl font-bold tracking-tight text-base-content">Languages</h3>
	<button type="button" class="btn btn-sm btn-circle btn-ghost text-base-content/50 hover:text-base-content" @click="closeLangListModal" aria-label="Close modal">✕</button>
      </div>

      <!-- scrollable content -->
      <div class="flex-1 overflow-y-auto">
	<!-- language list here -->
	<div v-for="(lang, idx) in tmpLangs" :key="idx">
	  <div class="card card-border bg-base-100 mt-2
                      border border-base-300 rounded-2xl
                      px-3 sm:px-5 py-2
                      hover:bg-base-200 transition-all duration-300">
	    <!-- First row: number, language, delete -->
	    <div class="flex items-center justify-between gap-2">
              <span class="text-sm text-base-content/60 w-5">
		{{ idx + 1 }}
              </span>
              <span class="font-medium flex-1 min-w-0 truncate">
		{{ userStore.langStr(lang.lang) }}
              </span>
              <button
		type="button"
		@click="delLang(idx)"
		class="btn btn-circle btn-xs btn-primary btn-outline"
              >
		✕
              </button>
	    </div>
	    
	    <!-- Second row: voice and speed -->
	    <div class="grid grid-cols-[1fr_auto] gap-2 mt-2">
              <select
		v-model="tmpVoices[lang.lang]"
		class="select select-sm w-full min-w-0"
              >
		<option
		  v-for="voice in langVoices(lang.lang)"
		  :key="voice.voiceURI"
		  :value="voice.name"
		>
		  {{ voice.name }}
		</option>
              </select>
              <select
		v-model="lang.rate"
		class="select select-sm w-24"
              >
		<option :value="1.0">Slow</option>
		<option :value="1.1">Normal</option>
		<option :value="1.2">Fast</option>
		<option :value="1.4">Faster</option>
              </select>
	    </div>
	  </div>
	</div>	

	<!-- picker here -->
	<div class="flex items-center justify-between mx-2 my-4 gap-2">
	  <select v-model="selectedLang" class="select">
	    <option disabled selected>Choose a language</option>
	    <option value="en-US">English (US)</option>
	    <option value="ja-JP">Japanese</option>
	    <option value="fr-FR">French</option>
	    <option value="es-ES">Spanish</option>
	    <option value="de-DE">German</option>
	    <option value="zh-CN">Chinese (Mandarin)</option>
	    <option value="other">Other</option>
	  </select>
	  <input :disabled="selectedLang !== 'other'" v-model="otherLang" type="text" placeholder="e.g. ko-KR" class="input" />
	  <button type="button" @click="addLang" class="btn btn-accent rounded-xl px-4">+ Add</button>
	</div>
	
      </div>

      <div class="pt-2 mt-2 border-t border-base-200 flex items-center justify-end gap-3">
        <div class="flex items-center gap-2">
          <button type="button" class="btn btn-ghost rounded-xl" @click="closeLangListModal">Cancel</button>
          <button type="button" class="btn btn-primary rounded-xl px-6" @click="saveLangs">Save</button>
        </div>
      </div>
	
    </div>
  </dialog>
</template>
