<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { previousPath } from '@/router'
import { SquarePen, SquareArrowRight, SquareArrowLeft, Upload } from '@lucide/vue'
import { useBooksStore } from '@/stores/books'
import type { components } from '@/types/api'
import Navbar from '@/components/Navbar.vue'
//import ToastContainer from '@/components/ToastContainer.vue'
import { client } from '@/api/client'
import { toastRef } from '@/lib/toast'

type WordSchema = components['schemas']['WordSchema']
type PracDir = components['schemas']['PracDir']
type ImportCsvResp = components['schemas']['ImportCsvResp']

//const alerts = ref([])
//const toastRef = ref<InstanceType<typeof ToastContainer> | null>(null)
const modalRef = ref<HTMLDialogElement | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)
const importModalRef = ref<HTMLDialogElement | null>(null)
const selectedWord = ref<WordSchema | null>(null)
const isNew = ref<boolean>(false)
const editWord = ref<string>('')
const editDef = ref<string>('')
const editSample = ref<string>('')
const booksStore = useBooksStore()
const route = useRoute()
const router = useRouter()
const importResults = ref<ImportCsvResp | null>(null)

const bix = computed(() => booksStore.id2ixBook(booksStore.activeBookId))

const currentBook = computed(() => {
  if (bix.value === null) return null
  return booksStore.books[bix.value]
})

const numMasteredWd = computed(() => {
  if (bix.value === null) return 0
  let cnt = 0
  for (const prac of booksStore.pracs) {
    if (prac.direction == 'wd' && prac.status == 'review' && prac.due_dates && prac.due_dates >= 10) {
      cnt += 1
    }
  }
  return cnt ?? 0
})

const numMasteredDw = computed(() => {
  if (bix.value === null) return 0
  let cnt = 0
  for (const prac of booksStore.pracs) {
    if (prac.direction == 'dw' && prac.status == 'review' && prac.due_dates && prac.due_dates >= 10) {
      cnt += 1
    }
  }
  return cnt ?? 0
})

const numReviewWd = computed(() => {
  if (bix.value === null) return 0
  let cnt = 0
  for (const prac of booksStore.pracs) {
    if (prac.direction == 'wd' && prac.status == 'review') {
      cnt += 1
    }
  }
  return cnt ?? 0
})

const numReviewDw = computed(() => {
  if (bix.value === null) return 0
  let cnt = 0
  for (const prac of booksStore.pracs) {
    if (prac.direction == 'dw' && prac.status == 'review') {
      cnt += 1
    }
  }
  return cnt ?? 0
})


const numLearningWd = computed(() => {
  if (bix.value === null) return 0
  let cnt = 0
  for (const prac of booksStore.pracs) {
    if (prac.direction == 'wd' && (prac.status == 'learning' || prac.status == 'waiting')) {
      cnt += 1
    }
  }
  return cnt ?? 0
})

const numLearningDw = computed(() => {
  if (bix.value === null) return 0
  let cnt = 0
  for (const prac of booksStore.pracs) {
    if (prac.direction == 'dw' && (prac.status == 'learning' || prac.status == 'waiting')) {
      cnt += 1
    }
  }
  return cnt ?? 0
})

const openModal = (word: WordSchema | null) => {
  selectedWord.value = word
  if (word != null) {
    isNew.value = false
    editWord.value = word.word ?? ''
    editDef.value = word.definition ?? ''
    editSample.value = word.sample ?? ''
  } else {
    isNew.value = true
    editWord.value = ''
    editDef.value = ''
    editSample.value = ''
  }
  modalRef.value?.showModal()
}

const closeModal = () => {
  modalRef.value?.close()
}


const updateWord = async () => {
  if (selectedWord.value){
    const resp = await booksStore.editWord(editWord.value, editDef.value, editSample.value, selectedWord.value.book_id, selectedWord.value.id)
    if (resp.status == 200) {
      toastRef.value?.showAlert(`Updated word: ${editWord.value} (id: ${selectedWord.value.id})`, 'success')
    } else {
      toastRef.value?.showAlert(`Failed updating word: ${selectedWord.value.word}. ${resp.message} (${resp.status})`, 'error')
    }
  } else {
    const resp = await booksStore.addWord(editWord.value, editDef.value, editSample.value, booksStore.activeBookId)
    if (resp.status == 200) {
      toastRef.value?.showAlert(`Added word: ${editWord.value}`, 'success')
    } else {
      toastRef.value?.showAlert(`Failed to add word: ${editWord.value}. ${resp.message} (${resp.status})`, 'error')
    }
  }
  closeModal()
  await booksStore.fetchWords()
}

const deleteWord = async () => {
  const resp = await booksStore.deleteWord(selectedWord.value)
  if (resp.status == 200) {
    toastRef.value?.showAlert(`Deleted word: ${selectedWord.value?.word} (id: ${selectedWord.value?.id})`, 'success')
  } else {
    toastRef.value?.showAlert(`Failed to delete word: ${selectedWord.value?.word}. ${resp.message} (${resp.status})`, 'error')
  }
  closeModal()
  await booksStore.fetchWords()
}

function practice(dir: PracDir | null) {
  booksStore.pracDir = dir
  if (!dir) return
  if (route.path == '/demo') {
    router.push('/demo/prac')
  } else {
    router.push('/prac')
  }
}

//====== keyboard shortcuts ================================

import { useKeyboardShortcuts } from '@/lib/keyshorts'

type Action = 'pracWd' | 'pracDw' | 'escape' | 'help'

const shortcuts = [
  { keys: ['w'],            label: 'Word to definition' },
  { keys: ['d'],            label: 'Definition to word' },
  { keys: ['Esc'],          label: 'Back to books' },
  { keys: ['?'],            label: 'Help' },
]

function resolveAction(event: KeyboardEvent): Action | null {
  switch (event.key) {
    case 'w':
      return 'pracWd'
    case 'd':
      return 'pracDw'
    case 'Escape':
      return 'escape'
    case '?':
      return 'help'
    default:
      return null
  }
}

const handlers: Partial<Record<Action, () => void>> = {
  'pracWd': () => practice('wd'),
  'pracDw': () => practice('dw'),
  'escape': () => {
    if (route.path !== '/demo') {
      router.push('/')
    }
  },
}

const { helpOpen, showHelp } = useKeyboardShortcuts(resolveAction, handlers, { isModalOpen: () => !!modalRef.value?.open, })

handlers.help = () => showHelp()


// ====== import CSV =======================================

function triggerImport() {
  fileInputRef.value?.click()
}

async function importCsv(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  const formData = new FormData()
  if (!file) return
  formData.append('file', file)
  target.value = ''

  if (!currentBook.value) return
  
  const { data, error, response } = await client.POST(`/api/importcsv/{id}`, {
    params: { path: { id: currentBook.value.id } },
    body: formData as unknown as { file: string },
  })
  if (error) {
    if ('message' in error) {
      toastRef.value?.showAlert(`Import failed: ${error.message} (${response.status})`, 'error')
      toastRef.value?.showAlert(`Import failed: unknown error (${response.status})`, 'error')
    }
  } else {
    toastRef.value?.showAlert(`Successfuly imported`, 'success')
    importResults.value = data as unknown as ImportCsvResp
    await booksStore.fetchWords()
    openImportModal()
  }
}

const openImportModal = () => {
  importModalRef.value?.showModal()
}

const closeImportModal = () => {
  importModalRef.value?.close()
}


onMounted(async () => {
  if (route.path.startsWith('/demo')) {
    return
  }
  await booksStore.syncPending()  // update snapshot with logs
  await booksStore.createHasPend()
  await booksStore.loadCacheBook()  // create pracs from cache (could be dirty)
  if (previousPath == '/' && await booksStore.syncBook() == 'ok') {
    await booksStore.saveBook() // pinia to cache
    booksStore.flushPend(booksStore.activeBookId)
  }
  booksStore.updateSnapshot() // pinia to snapshot
})

onBeforeRouteLeave(async (to) => {
  if (booksStore.loggingOut) return
  const rtnSave = await booksStore.saveBook()
  if (to.path == '/') {
    const rtnSync = await booksStore.syncBook()
    if (rtnSync == 'ok') {
      booksStore.updateSnapshot()
      booksStore.flushPend(booksStore.activeBookId)
    }
    if (!rtnSave && rtnSync == 'stop') {
      toastRef.value?.showAlert("Failed to write to cache and to sync with server.  Don't navigate to books view until network is available.  Don't close the tab or browser.", 'error')
      return false
    }
  }
})

</script>

<template>
  <Navbar>
    <div v-if="!route.path.startsWith('/demo')">
      <input ref="fileInputRef" type="file" accept=".csv, .tsv, text/csv, text/tab-separated-values" class="hidden-input" @change="importCsv" />
      <li><div @click="triggerImport"><Upload />Import CSV</div></li>
      <div class="divider my-1"></div>
    </div>
  </Navbar>

  <div class="p-6">
    <div class="flex items-center">
      <h1 class="text-3xl font-semibold">{{ currentBook?.name }}</h1>
      <button v-if="!route.path.startsWith('/demo')" @click="openModal(null)" class="btn btn-secondary btn-outline btn-sm rounded-3xl ml-4">Add word</button>
    </div>

     <!-- info stats -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-2 mx-1 mt-4">

      <div @click="practice('wd')" class="card card-lg bg-base-100 border border-base-300 rounded-3xl shadow-sm select-none flex flex-col justify-between hover:border-base-content/24 hover:shadow-xl transition-all duration-200 bg-success/80 text-success-content cursor-pointer">
	<div class="card-body py-3 sm:py-4">

	  <div class="flex gap-1 mb-2"><SquareArrowRight />Word to definition</div>
	  
	  <div class="flex items-center gap-3 mb-1">
	    <span class="whitespace-nowrap font-medium text-sm">
              {{ numMasteredWd ?? 0 }} mastered
	    </span>
	    <progress 
              class="progress progress-accent flex-1 h-2" 
              :value="numMasteredWd ?? 0" 
              :max="booksStore.words.length || 1">
	    </progress>
	  </div>
	  
	  <div class="grid grid-cols-3 gap-4">
            <div>{{ numReviewWd ?? 0 }} review</div>
            <div>{{ numLearningWd ?? 0}} learn</div>
            <div>{{ booksStore.words.length - numReviewWd - numLearningWd }} new</div>
	  </div>
	</div>
      </div>

      <div @click="practice('dw')" class="card card-lg bg-base-100 border border-base-300 rounded-3xl shadow-sm select-none flex flex-col justify-between hover:border-base-content/24 hover:shadow-xl transition-all duration-200 bg-info/80 text-info-content cursor-pointer">
	<div class="card-body py-3 sm:py-4">

	  <div class="flex gap-1 mb-2"><SquareArrowLeft />Definition to word</div>

	  <div class="flex items-center gap-3 mb-1">
	    <span class="whitespace-nowrap font-medium text-sm">
              {{ numMasteredDw ?? 0 }} mastered
	    </span>
	    <progress 
              class="progress progress-accent flex-1 h-2" 
              :value="numMasteredDw ?? 0" 
              :max="booksStore.words.length || 1">
	    </progress>
	  </div>
	  
	  <div class="grid grid-cols-3 gap-4">
            <div>{{ numReviewDw ?? 0 }} review</div>
            <div>{{ numLearningDw ?? 0}} learn</div>
            <div>{{ booksStore.words.length - numReviewDw - numLearningDw }} new</div>
	  </div>
	</div>
      </div>

    </div>
    
    <!-- cards -->
    <div v-for="([idx, word]) in booksStore.words.entries()" :key="idx">
      <div class="card card-lg card-border bg-base-100  mt-4 hover:bg-base-200 border border-base-300 rounded-3xl px-6 transition-all duration-300 hover:shadow-xl flex">

	<!-- Outer row: items-center vertically centers the index with the content on the right -->
	<div class="flex items-center gap-3 py-4">
	  <!-- Left: Vertically centered Index -->
	  <span class="font-semibold text-md text-base-content/70 mr-4">
	    {{ idx + 1 }}
	  </span>

	  <!-- Right: The 2 lines stacked together -->
	  <div class="card-body gap-1 p-0 flex-1">
	    <!-- Row 1: Title + Edit Button -->
	    <div class="flex items-center justify-between">
	      <h2 class="card-title text-xl m-0">{{ word.word }}</h2>

	      <!-- Edit Button -->
	      <button v-if="!route.path.startsWith('/demo')" @click="openModal(word)" class="btn btn-primary btn-sm rounded-2xl">
		<SquarePen class="size-4" />Edit
	      </button>
	    </div>

	    <!-- Row 2: Definition + Sample -->
	    <div class="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
	      <p class="text-base-content/80 leading-relaxed m-0">
		{{ word.definition }}
	      </p>

	      <p class="text-sm text-base-content/60 italic border-l-2 border-base-300 pl-3 m-0">
		{{ word.sample }}
	      </p>
	    </div>
	  </div>
	</div>

      </div>
    </div>

  </div>

  <!-- keyboard shortcut help -->
  <Transition name="help">
    <div v-if="helpOpen" class="fixed left-1/2 bottom-8 z-40 w-[min(720px,calc(100vw-32px))] -translate-x-1/2 bg-base-100 text-base-content border border-base-300 rounded-2xl px-[18px] py-3 shadow-md backdrop-blur-md pointer-events-none leading-[0.8]" role="status" aria-live="polite">
      <div class="flex flex-wrap justify-center gap-x-[18px] gap-y-2">
	<div v-for="s in shortcuts" :key="s.label" class="flex items-center gap-1.5">
          <span class="inline-flex gap-0.5">
	    <kbd v-for="k in s.keys" :key="k" class="kbd min-w-[1.4em] rounded-[5px] border border-base-content/20 border-b-2 bg-base-content/10 px-1.5 py-0.5 text-center text-sm font-normal">{{ k }}</kbd>
	  </span>
          <span class="opacity-75">{{ s.label }}</span>
	</div>
      </div>
    </div>
  </Transition>

  
  <!-- word add/edit modal -->
  <dialog ref="modalRef" class="modal modal-bottom sm:modal-middle backdrop:backdrop-blur-sm transition-all duration-300">
    <div class="modal-box p-6 max-w-lg rounded-2xl border border-base-200/60 shadow-xl bg-base-100/95 backdrop-blur-md">
    
      <!-- Header with Close Button -->
      <div class="flex items-center justify-between pb-4 mb-6 border-b border-base-200">
	<div>
          <h3 class="text-xl font-bold tracking-tight text-base-content">
            {{ isNew ? 'Add New Word' : 'Edit Word' }}
          </h3>
          <p class="text-xs text-base-content/60 mt-0.5">
            {{ isNew ? 'Add a new entry to your dictionary.' : 'Make changes to your existing word.' }}
          </p>
	</div>
	<button 
          type="button" 
          class="btn btn-sm btn-circle btn-ghost text-base-content/50 hover:text-base-content" 
          @click="closeModal"
          aria-label="Close modal"
	>
          ✕
	</button>
      </div>

      <!-- Form Fields -->
      <form @submit.prevent="updateWord" class="space-y-4">
	<!-- Word Input -->
	<div class="form-control w-full">
          <label class="label py-1">
            <span class="label-text font-medium text-xs uppercase tracking-wider text-base-content/70">Word</span>
          </label>
          <input 
            v-model="editWord" 
            type="text" 
            placeholder="e.g. Serendipity" 
            class="input input-bordered w-full rounded-xl focus:input-primary transition-all duration-200" 
            required 
          />
	</div>

	<!-- Definition Input -->
	<div class="form-control w-full">
          <label class="label py-1">
            <span class="label-text font-medium text-xs uppercase tracking-wider text-base-content/70">Definition</span>
          </label>
          <textarea 
            v-model="editDef" 
            placeholder="e.g. The occurrence of events by chance in a happy way." 
            class="textarea textarea-bordered w-full h-20 rounded-xl focus:textarea-primary transition-all duration-200 resize-none" 
            required
          ></textarea>
	</div>
      
	<!-- Sample Sentence Input -->
	<div class="form-control w-full">
          <label class="label py-1">
            <span class="label-text font-medium text-xs uppercase tracking-wider text-base-content/70">Sample Sentence</span>
          </label>
          <input 
            v-model="editSample" 
            type="text" 
            placeholder="e.g. Finding that cozy cafe was pure serendipity." 
            class="input input-bordered w-full rounded-xl focus:input-primary transition-all duration-200" 
          />
	</div>
	
	<!-- Action Footer -->
	<div class="pt-4 mt-6 border-t border-base-200 flex items-center justify-between gap-3">
          <!-- Delete action on the left to prevent accidental clicks -->
          <div>
            <button 
              v-if="!isNew" 
              type="button" 
              class="btn btn-error btn-ghost text-error hover:bg-error/10 rounded-xl transition-colors" 
              @click="deleteWord"
            >
              Delete
            </button>
          </div>
	  
          <div class="flex items-center gap-2">
            <button type="button" class="btn btn-ghost rounded-xl" @click="closeModal">
              Cancel
            </button>
            <button type="submit" class="btn btn-primary rounded-xl px-6">
              {{ isNew ? 'Create' : 'Save Changes' }}
            </button>
          </div>
	</div>
      </form>
      
    </div>
    
    <!-- Backdrop click to close trigger -->
    <form method="dialog" class="modal-backdrop">
      <button @click="closeModal">close</button>
    </form>
  </dialog>

  <!-- import result modal -->
  <dialog ref="importModalRef" class="modal modal-bottom sm:modal-middle backdrop:backdrop-blur-sm" >
    <div class="modal-box max-w-lg rounded-3xl border border-base-200/60 bg-base-100/95 p-6 shadow-2xl backdrop-blur-md" >
      <!-- Header -->
      <div class="mb-6 flex items-center justify-between">
	<div> <div class="mb-1 text-xs font-semibold uppercase tracking-widest text-primary"> Import complete </div>
	  <h3 class="text-2xl font-bold tracking-tight"> CSV Import Result </h3>
	</div>
	<button type="button" class="btn btn-sm btn-circle btn-ghost text-base-content/50 hover:bg-base-200 hover:text-base-content" @click="closeImportModal" aria-label="Close modal" > ✕ </button>
      </div>

      <!-- Summary -->
      <div class="mb-6 grid grid-cols-3 gap-3">
	<div class="rounded-2xl border border-success/20 bg-success/5 p-4 text-center">
	  <div class="text-2xl font-bold text-success"> {{ importResults?.added }} </div>
	  <div class="mt-1 text-xs font-medium uppercase tracking-wide text-base-content/60"> Added </div>
	</div> <div class="rounded-2xl border border-warning/20 bg-warning/5 p-4 text-center">
	  <div class="text-2xl font-bold text-warning"> {{ importResults?.skipped }} </div>
	  <div class="mt-1 text-xs font-medium uppercase tracking-wide text-base-content/60"> Skipped </div>
	</div> <div class="rounded-2xl border border-error/20 bg-error/5 p-4 text-center">
	  <div class="text-2xl font-bold text-error"> {{ importResults?.failed }} </div>
	  <div class="mt-1 text-xs font-medium uppercase tracking-wide text-base-content/60"> Failed </div>
	</div>
      </div>

      <!-- Errors -->
      <div v-if="importResults?.errors?.length" class="mb-6 rounded-2xl border border-error/20 bg-error/5 p-4" >
	<div class="mb-3 flex items-center gap-2 text-sm font-semibold text-error">
	  <span class="text-base">!</span> Import errors </div>
	<div class="space-y-2">
	  <div v-for="error in importResults.errors" :key="error[0]" class="flex gap-3 rounded-xl bg-base-100/70 px-3 py-2 text-sm" >
	    <span class="shrink-0 font-mono text-xs text-base-content/50"> Line {{ error[0] }} </span>
	    <span class="text-base-content/80"> {{ error[1] }} </span>
	  </div>
	</div>
      </div>

      <!-- Footer -->
      <div class="flex justify-end border-t border-base-200 pt-5">
	<button type="button" class="btn btn-primary rounded-xl px-6" @click="closeImportModal" > Done </button>
      </div>
    </div>

    <!-- Backdrop click to close -->
    <form method="dialog" class="modal-backdrop">
      <button @click="closeImportModal">close</button>
    </form>
  </dialog>
  
</template>

<style scoped>
.hidden-input {
  display: none
}
</style>
