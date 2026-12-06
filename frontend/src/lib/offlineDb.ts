import { api } from "./api";
import type { Customer, Item, Order, PriceListEntry, Unit } from "./types";

const DB_NAME = "snackflow-offline-db";
const DB_VERSION = 1;
const STORE_CATALOG = "catalog";
const STORE_PENDING = "pending_orders";

export interface PendingOfflineOrder {
  client_uuid: string;
  customer_id: number;
  customer_name: string;
  order_date: string;
  notes?: string;
  total_amount: string;
  created_at: string;
  lines: {
    item_id: number;
    item_name: string;
    qty: string;
    unit: string;
    unit_price: string;
  }[];
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_CATALOG)) {
        db.createObjectStore(STORE_CATALOG, { keyPath: "key" });
      }
      if (!db.objectStoreNames.contains(STORE_PENDING)) {
        db.createObjectStore(STORE_PENDING, { keyPath: "client_uuid" });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function cacheCatalog(data: {
  customers?: Customer[];
  items?: Item[];
  priceList?: PriceListEntry[];
  units?: Unit[];
  orders?: Order[];
}): Promise<void> {
  if (typeof indexedDB === "undefined") return;
  const db = await openDb();
  const tx = db.transaction(STORE_CATALOG, "readwrite");
  const store = tx.objectStore(STORE_CATALOG);
  for (const [key, value] of Object.entries(data)) {
    if (value !== undefined) {
      store.put({ key, value, updated_at: Date.now() });
    }
  }
  await new Promise<void>((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function readCachedCatalog<T>(key: string): Promise<T | null> {
  if (typeof indexedDB === "undefined") return null;
  const db = await openDb();
  const tx = db.transaction(STORE_CATALOG, "readonly");
  const req = tx.objectStore(STORE_CATALOG).get(key);
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result ? (req.result.value as T) : null);
    req.onerror = () => reject(req.error);
  });
}

export async function queueOfflineOrder(order: PendingOfflineOrder): Promise<void> {
  const db = await openDb();
  const tx = db.transaction(STORE_PENDING, "readwrite");
  tx.objectStore(STORE_PENDING).put(order);
  await new Promise<void>((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function getPendingOfflineOrders(): Promise<PendingOfflineOrder[]> {
  if (typeof indexedDB === "undefined") return [];
  const db = await openDb();
  const tx = db.transaction(STORE_PENDING, "readonly");
  const req = tx.objectStore(STORE_PENDING).getAll();
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve((req.result || []) as PendingOfflineOrder[]);
    req.onerror = () => reject(req.error);
  });
}

export async function removePendingOfflineOrder(clientUuid: string): Promise<void> {
  const db = await openDb();
  const tx = db.transaction(STORE_PENDING, "readwrite");
  tx.objectStore(STORE_PENDING).delete(clientUuid);
  await new Promise<void>((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function syncPendingOfflineOrders(): Promise<number> {
  if (typeof navigator !== "undefined" && !navigator.onLine) return 0;
  const pending = await getPendingOfflineOrders();
  let synced = 0;
  for (const ord of pending) {
    try {
      await api.createOrder({
        customer_id: ord.customer_id,
        client_uuid: ord.client_uuid,
        order_date: ord.order_date,
        notes: ord.notes,
        lines: ord.lines.map((l) => ({
          item_id: l.item_id,
          qty: l.qty,
          unit: l.unit,
        })),
      });
      await removePendingOfflineOrder(ord.client_uuid);
      synced += 1;
    } catch {
      // Stop on network failure; retry next sync cycle using same client_uuid.
      break;
    }
  }
  return synced;
}
