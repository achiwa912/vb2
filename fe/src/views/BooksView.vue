<script setup lang="ts">
import { ref, computed, onMounted, useTemplateRef } from 'vue'
import { previousPath } from '@/router'
import { useUserStore } from '@/stores/user'
import { useBooksStore } from '@/stores/books'
import type { components } from '@/types/api'
import { SquarePen, Download, Languages, Upload, Search, Plus } from '@lucide/vue'
import Navbar from '@/components/Navbar.vue'
//import ToastContainer from '@/components/ToastContainer.vue'
import LangSelect from '@/components/LangSelect.vue'
import { useRouter } from 'vue-router'
import { formatDate } from '@/utils/utils'
import { client } from '@/api/client'
import { toastRef } from '@/lib/toast'

type BookSchema = components['schemas']['BookSchema']
type ImportCsvResp = components['schemas']['ImportCsvResp']
type LangSchema = components['schemas']['LangSchema']

const userStore = useUserStore()
const booksStore = useBooksStore()
const router = useRouter()
const modalRef = ref<HTMLDialogElement | null>(null)
//const toastRef = ref<InstanceType<typeof ToastContainer> | null>(null)
const selectedBook = ref<BookSchema | null>(null)
const selectedLangWord = ref<LangSchema | null>(null)
const selectedLangDef = ref<LangSchema | null>(null)
const isNew = ref<boolean>(false)
const bookName = ref<string>('')
const fileInputRef = ref<HTMLInputElement | null>(null)
const fileInputRef2 = ref<HTMLInputElement | null>(null)
const importModalRef = ref<HTMLDialogElement | null>(null)
const importResults = ref<ImportCsvResp | null>(null)
const langSelectRef = useTemplateRef('langSelect')

const searchQuery = ref('')
type SortKey = 'recent' | 'name' | 'edited'
const sortKey = ref<SortKey>('recent')

function wordsView(bid: number) {
  booksStore.activeBookId = bid
  router.push('/words')
}

const openModal = (book: BookSchema | null) => {
  console.log(book)
  if (book != null) {
    selectedBook.value = book
    isNew.value = false
    bookName.value = book.name
    selectedLangWord.value = book.langrate_word
    selectedLangDef.value = book.langrate_def
  } else {
    selectedBook.value = null
    isNew.value = true
    bookName.value = ''
    selectedLangWord.value = null
    selectedLangDef.value = null
  }
  modalRef.value?.showModal()
}

const closeModal = () => {
  modalRef.value?.close()
}

const updateBook = async () => {
  console.log(`updateBook called!: ${bookName.value}`)
  if (selectedBook.value) {
    const resp = await booksStore.editBook(bookName.value, selectedBook.value.id, selectedLangWord.value, selectedLangDef.value)
    if (resp.status == 200) {
      toastRef.value?.showAlert(`Updated book: ${bookName.value}`, 'success')
    } else {
      toastRef.value?.showAlert(`Failed updating book: ${bookName.value}. ${resp.message} (${resp.status})`, 'error')
    }
  } else {
    const resp = await booksStore.addBook(bookName.value, selectedLangWord.value, selectedLangDef.value)
    if (resp.status == 200) {
      toastRef.value?.showAlert(`Added book: ${bookName.value}`, 'success')
    } else {
      toastRef.value?.showAlert(`Failed adding book: ${bookName.value}. ${resp.message} (${resp.status})`, 'error')
    }
  }
  closeModal()
  await booksStore.fetchBooks()
}

const deleteBook = async () => {
  const resp = await booksStore.deleteBook(selectedBook.value)
  if (resp.status == 200) {
    toastRef.value?.showAlert(`Deleted book: ${bookName.value}`, 'success')
  } else {
    toastRef.value?.showAlert(`Failed to delete book: ${bookName.value}. ${resp.message} (${resp.status})`, 'error')
  }
  closeModal()
  await booksStore.fetchBooks()
}

async function exportAll() {
  let data, error, response
  booksStore.isLoading++;
  try {
    ({ data, error, response } = await client.GET('/api/export'))
  } finally {
    booksStore.isLoading--
  }
  if (error) {
    if ('message' in error) {
      toastRef.value?.showAlert(`Export failed: ${error.message} (${response.status})`, 'error')
    } else {
      toastRef.value?.showAlert(`Export failed: unknown error (${response.status})`, 'error')
    }
    return
  }
  const jsonData = JSON.stringify(data, null, 2);
  const blob = new Blob([jsonData], { type: 'application/json'})
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'vb_export.json'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

function triggerImport() {
  fileInputRef.value?.click()
}

function triggerImportCsv() {
  fileInputRef2.value?.click()
}

async function importCsv(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  const formData = new FormData()
  if (!file) return
  formData.append('file', file)
  target.value = ''

  // if (!currentBook.value) return

  booksStore.isLoading++;
  let data, error, response
  try {
    ({ data, error, response } = await client.POST(`/api/importcsv/{id}`, {
      params: { path: { id: 9999999 } },
      body: formData as unknown as { file: string },
    }))
  } finally {
    booksStore.isLoading--
  }
  if (error) {
    if ('message' in error) {
      toastRef.value?.showAlert(`Import failed: ${error.message} (${response.status})`, 'error')
    } else {
      toastRef.value?.showAlert(`Import failed: unknown error (${response.status})`, 'error')
    }
  } else {
    toastRef.value?.showAlert(`Successfuly imported`, 'success')
    importResults.value = data as unknown as ImportCsvResp
    await booksStore.fetchBooks()
    openImportModal()
  }
}

const openImportModal = () => {
  importModalRef.value?.showModal()
}

const closeImportModal = () => {
  importModalRef.value?.close()
}

async function importAll(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (!file) return
  let data = null
  try {
    const rawText = await file.text()
    data = JSON.parse(rawText)
  } catch (err) {
    toastRef.value?.showAlert(`Import failed: ${err}`, 'error')
    // target.value = ''
    return
  } finally {
    target.value = ''
  }
  let error, response
  booksStore.isLoading++;
  try {
    ({ error, response } = await client.POST('/api/import', {
      body: data,
    }))
  } finally {
    booksStore.isLoading--
  }
  if (error) {
    if ('message' in error) {
      toastRef.value?.showAlert(`Import failed: ${error.message} (${response.status})`, 'error')
    } else {
      toastRef.value?.showAlert(`Import failed: unknown error (${response.status})`, 'error')
    }
  } else {
    toastRef.value?.showAlert(`Successfuly imported`, 'success')
  }
  await booksStore.fetchBooks()
}

function latestPracticeTs(book: BookSchema): number {
  const times: number[] = []
  if (book.wd_last_practiced) times.push(new Date(book.wd_last_practiced).getTime())
  if (book.dw_last_practiced) times.push(new Date(book.dw_last_practiced).getTime())
  return times.length ? Math.max(...times) : 0
}

function latestPracticeLabel(book: BookSchema): string {
  const ts = latestPracticeTs(book)
  if (!ts) return '-'
  return formatDate(new Date(ts).toISOString())
}

const recentBooks = computed(() => {
  return [...booksStore.books]
    .filter(b => latestPracticeTs(b) > 0)
    .sort((a, b) => latestPracticeTs(b) - latestPracticeTs(a))
    .slice(0, 4)
})

const visibleBooks = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  let list = booksStore.books
  if (q) list = list.filter(b => b.name.toLowerCase().includes(q))
  const sorted = [...list]
  if (sortKey.value == 'recent') {
    sorted.sort((a, b) => latestPracticeTs(b) - latestPracticeTs(a))
  } else if (sortKey.value == 'name') {
    sorted.sort((a, b) => a.name.localeCompare(b.name))
  } else if (sortKey.value == 'edited') {
    sorted.sort((a, b) => new Date(b.last_edited ?? 0).getTime() - new Date(a.last_edited ?? 0).getTime())
  }
  return sorted
})



const isSearching = computed(() => searchQuery.value.trim().length > 0)


const isEmpty = computed(() => booksStore.books.length === 0)

onMounted(async () => {
  await booksStore.syncPendAll()  // Cleanup snapshot logs and update cache
  await booksStore.createHasPend()
  booksStore.words = []
  booksStore.pracs = []
  booksStore.activeBookId = null
  if (!['/words', '/prac'].includes(previousPath)) {
    //booksStore.books = []
    await booksStore.fetchBooks()
  }
})


//====== keyboard shortcuts ================================

function openBook(num: number) {
  const books = visibleBooks.value
  if (books.length < num) return
  const bid = books[num-1]?.id
  if (!bid) return
  wordsView(bid)
}

import { useKeyboardShortcuts } from '@/lib/keyshorts'

type Action = 'help' | `open${1|2|3|4|5|6|7|8|9}`

const shortcuts = [
  { keys: ['1-9'],          label: 'Open n-th book in list' },
  { keys: ['?'],            label: 'Help' },
]

function resolveAction(event: KeyboardEvent): Action | null {
  if (event.key >= '1' && event.key <= '9') {
    return `open${event.key}` as Action
  }
  switch (event.key) {
    case '?':
      return 'help'
    default:
      return null
  }
}

const handlers: Partial<Record<Action, () => void>> = {}

for (let i = 1; i <= 9; i++) {
  handlers[`open${i}` as Action] = () => openBook(i)
}

const { helpOpen, showHelp } = useKeyboardShortcuts(resolveAction, handlers, { isModalOpen: () => !!modalRef.value?.open, })

handlers.help = () => showHelp()

</script>

<template>
  <Navbar>
    <li><div @click="langSelectRef?.openLangListModal()"><Languages />Languages</div></li>
    <input ref="fileInputRef2" type="file" accept=".csv, .tsv, text/csv, text/tab-separated-values" class="hidden-input" @change="importCsv" />
    <li><div @click="triggerImportCsv"><Upload />Import CSV</div></li>
    <input ref="fileInputRef" type="file" accept=".json,application/json" class="hidden-input" @change="importAll" />
    <li><div @click="exportAll"><Download />Export All</div></li>
    <li><div @click="triggerImport"><Upload />Import All</div></li>
    <div class="divider my-1"></div>
  </Navbar>

  <div class="px-4 md:px-8 py-6 max-w-6xl mx-auto">

    <!-- Header -->
    <header class="flex flex-wrap gap-3 items-center justify-between mb-6">
      <div class="flex items-baseline gap-3">
        <h1 class="text-3xl font-semibold">Books</h1>
        <span v-if="!isEmpty" class="text-sm opacity-60">
          {{ booksStore.books.length }}
          {{ booksStore.books.length === 1 ? 'book' : 'books' }}
        </span>
      </div>
      <button
        v-if="!isEmpty"
        @click="openModal(null)"
        class="btn btn-secondary btn-outline btn-sm rounded-3xl"
      >
        <Plus class="size-4" /> Add book
      </button>
    </header>

    <!-- Empty state -->
    <div v-if="isEmpty" class="flex flex-col items-center text-center py-20 gap-3">
      <div class="text-6xl opacity-30">&#x1F4DA;</div>
      <h2 class="text-xl font-medium">No books yet</h2>
      <p class="opacity-70 max-w-sm">
        Create your first word book to start practicing vocabulary.
      </p>
      <div class="flex flex-wrap gap-2 mt-2 justify-center">
        <button @click="openModal(null)" class="btn btn-primary btn-sm rounded-2xl">
          <Plus class="size-4" /> Create book
        </button>
        <button @click="triggerImport" class="btn btn-ghost btn-sm rounded-2xl">
          <Upload class="size-4" /> Import backup
        </button>
      </div>
      <div class="flex justify-center text-base-content/60 mt-2 items-center">
	<div>New member?  How about interactive</div>
	<div @click="router.push('/demo')" class="btn btn-primary mx-1 rounded-xl">Demo</div>
	  <div>?</div>
      </div>
    </div>

    <!-- Non-empty -->
    <template v-else>

      <!-- Continue practicing -->
      <section v-if="recentBooks.length" class="mb-10">
	<div class="flex items-baseline justify-between mb-4">
	  <div>
	    <h2 class="text-xl font-semibold">Continue practicing</h2>
	    <p class="text-sm opacity-60 mt-0.5">Pick up where you left off</p>
	  </div>
	</div>

	<div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
	  <button
	    v-for="book in recentBooks"
	    :key="book.id"
	    @click="wordsView(book.id)"
	    class="group text-left rounded-2xl p-5 bg-primary/50 border border-primary/20
		   hover:bg-primary/15 hover:border-primary/30 hover:shadow-lg
		   transition-all duration-200 cursor-pointer"
	  >
	    <div class="flex items-start gap-3">
              <div
		class="shrink-0 size-10 rounded-xl bg-primary/80 flex items-center justify-center
                       text-primary"
              >
		<span class="text-lg">📖</span>
              </div>

              <div class="min-w-0">
		<div class="font-semibold truncate group-hover:text-primary transition-colors">
		  {{ book.name }}
		</div>
		<div class="text-xs opacity-60 mt-1">
		  Last practiced {{ latestPracticeLabel(book) }}
		</div>
              </div>
	    </div>

	  </button>
	</div>
      </section>

      <!-- Search + sort -->
      <section class="mb-4 flex flex-wrap gap-2 items-center">
        <label class="input input-sm input-bordered flex items-center gap-2 rounded-xl flex-1 min-w-[200px]">
          <Search class="size-4 opacity-60" />
          <input
            v-model="searchQuery"
            type="text"
            class="grow bg-transparent outline-none"
            placeholder="Search books..."
          />
        </label>
        <select v-model="sortKey" class="select select-sm select-bordered rounded-xl">
          <option value="recent">Last practiced</option>
          <option value="name">Name (A&rarr;Z)</option>
          <option value="edited">Last edited</option>
        </select>
      </section>

      <!-- All books -->
      <section>
        <h2 class="text-xs uppercase tracking-wider font-medium opacity-60 mb-3">
          {{ isSearching ? `Results (${visibleBooks.length})` : 'All books' }}
        </h2>

        <div v-if="visibleBooks.length === 0" class="text-center py-10 opacity-60 text-sm">
          No books match \u201c{{ searchQuery }}\u201d.
          <button @click="searchQuery = ''" class="link link-primary ml-1">Clear search</button>
        </div>

        <div
          v-else
          class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3"
        >
          <div
            v-for="book in visibleBooks"
            :key="book.id"
            @click="wordsView(book.id)"
            class="group card bg-base-100 border border-base-300 hover:border-base-content/20 hover:shadow-md transition-all rounded-2xl p-4 cursor-pointer flex flex-col"
          >
            <div class="flex items-start justify-between gap-2">
              <h3 class="font-medium leading-tight line-clamp-2 pr-1">
                {{ book.name }}
              </h3>
              <button
                @click.stop="openModal(book)"
                class="btn btn-ghost btn-xs btn-circle opacity-0 group-hover:opacity-100 focus:opacity-100 transition-opacity shrink-0"
                aria-label="Edit book"
              >
                <SquarePen class="size-3.5" />
              </button>
            </div>

            <div class="mt-3 text-xs space-y-0.5 opacity-70">
              <div>W&rarr;D: {{ formatDate(book.wd_last_practiced) || '-' }}</div>
              <div>D&rarr;W: {{ formatDate(book.dw_last_practiced) || '-' }}</div>
            </div>

            <div class="mt-auto pt-3 text-[10px] uppercase tracking-wider opacity-40">
              edited {{ formatDate(book.last_edited) || '-' }}
            </div>
          </div>
        </div>
      </section>
    </template>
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
  
  <!-- add/edit book modal -->
  <dialog ref="modalRef" class="modal modal-bottom sm:modal-middle backdrop:backdrop-blur-sm transition-all duration-300">
    <div class="modal-box p-6 max-w-lg rounded-2xl border border-base-200/60 shadow-xl bg-base-100/96 backdrop-blur-md">
      <div class="flex items-center justify-between mb-4">
	<h3 class="text-xl font-bold tracking-tight text-base-content">
          {{ isNew ? 'Create New Book' : 'Edit Book' }}
	</h3>
	<button type="button" class="btn btn-sm btn-circle btn-ghost text-base-content/50 hover:text-base-content" @click="closeModal" aria-label="Close modal">✕</button>
      </div>

      <!-- Form starts here and wraps input fields + actions -->
      <form @submit.prevent="updateBook" class="space-y-4">
	<div class="form-control w-full">
          <label class="label py-1">
            <span class="label-text font-medium text-xs uppercase tracking-wider text-base-content/70">Book Name</span>
          </label>
          <input v-model="bookName" type="text" placeholder="eg. book1" class="input input-bordered w-full rounded-xl focus:input-primary transition-all duration-200" required />
	  <label class="label py-1 mt-2">
	    <span class="label-text font-medium text-xs uppercase tracking-wider text-base-content/70">Language - word&sample</span>
	  </label>
	  <select v-model="selectedLangWord" class="select w-full">
	    <option v-for="lang in userStore.langs" :key="lang.lang" :value="lang">{{ userStore.langStr(lang.lang) }}</option>
	  </select>
	  <label class="label py-1 mt-2">
	    <span class="label-text font-medium text-xs uppercase tracking-wider text-base-content/70">Language - definition</span>
	  </label>
	  <select v-model="selectedLangDef" class="select w-full">
	    <option v-for="lang in userStore.langs" :key="lang.lang" :value="lang">{{ userStore.langStr(lang.lang) }}</option>
	  </select>
	</div>

	<!-- Action Buttons inside the form -->
	<div class="pt-4 mt-6 border-t border-base-200 flex items-center justify-between gap-3">
          <div>
            <button v-if="!isNew" type="button" class="btn btn-error btn-ghost text-error hover:bg-error/10 rounded-xl transition-colors" @click="deleteBook">Delete</button>
          </div>
          <div class="flex items-center gap-2">
            <button type="button" class="btn btn-ghost rounded-xl" @click="closeModal">Cancel</button>
            <button type="submit" class="btn btn-primary rounded-xl px-6">
              {{ isNew ? 'Create' : 'Save Changes' }}
            </button>
          </div>
	</div>
      </form>
    </div>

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

  <LangSelect ref="langSelect" />
  
</template>

<style scoped>
.hidden-input {
  display: none
}
</style>

