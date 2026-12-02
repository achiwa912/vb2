import { openDB, type DBSchema, type IDBPDatabase } from 'idb'
import type { CacheRecord } from '@/stores/books'

type Key = [userId: number, bookId: number]

interface VB2DB extends DBSchema {
  cache: {
    key: Key
    value: CacheRecord & { pending?: 1 }
    indexes: { pending: number }
  }
}

let dbPromise: Promise<IDBPDatabase<VB2DB>> | null = null
const toRemoveCache: string[] = []

function removeCache() {
  for (const key of toRemoveCache) {
    try {
      localStorage.removeItem(key)
    } catch (err) {
      console.log(`removeCache - old cache remove error ${key}`, err)
    }
  }
  toRemoveCache.length = 0
}

function getDB() {
  if (!dbPromise) {
    dbPromise = openDB<VB2DB>('vb2', 1, {
      async upgrade(db, oldVersion) {
	if (oldVersion < 1) {
	  const store = db.createObjectStore('cache')
	  store.createIndex('pending', 'pending')
	  toRemoveCache.length = 0
	  for (const key of Object.keys(localStorage)) {
	    if (!key.startsWith('vb2:') || !key.includes(':cache:booksCache:')) continue
	    const keyparts = key.split(':')
	    const uid = Number(keyparts[1])
	    const bid = Number(keyparts[5])
	    if (!Number.isInteger(uid) || !Number.isInteger(bid)) continue
	    try {
	      const raw = localStorage.getItem(key)
	      if (!raw) continue
	      const cr: CacheRecord = JSON.parse(raw)
	      const value = cr.hasPend ? { ...cr, pending: 1 as const } : cr
	      await store.put(value, [uid, bid])
	      toRemoveCache.push(key)
	    } catch (err) {
	      console.log(`getDB - book id ${bid} cache migration error`, err)
	    }
	  }
	}
      },
      blocking() {
	dbPromise?.then(db => db.close())
	dbPromise = null
      },
      terminated() {
	dbPromise = null
      },
    }).then(db => {
      removeCache()
      return db
    }).catch(err => {
      dbPromise = null
      throw err
    })
  }
  return dbPromise
}

export async function getRecord(userId: number | null, bookId: number | null) {
  if (userId === null || bookId === null) return undefined
  return (await getDB()).get('cache', [userId, bookId])
}

export async function putRecord(
  userId: number,
  bookId: number,
  record: CacheRecord,
) {
  // passing record will break indexedDB unwrapping Vue proxy
  const plain: CacheRecord = JSON.parse(JSON.stringify(record))
  const value = record.hasPend ? { ...plain, pending: 1 as const } : plain
  await (await getDB()).put('cache', value, [userId, bookId])
}

export async function deleteRecord(userId: number, bookId: number) {
  await (await getDB()).delete('cache', [userId, bookId])
}

export async function listPendingBookIds(userId: number) {
  const keys = await (await getDB()).getAllKeysFromIndex('cache', 'pending')
  return keys.filter(([u]) => u === userId).map(([, bookId]) => bookId)
}

export async function clearUser(userId: number) {
  // [] is bigger than any string character
  const range = IDBKeyRange.bound([userId], [userId, []]) 
  await (await getDB()).delete('cache', range)
}

