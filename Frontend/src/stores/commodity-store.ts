import { create } from "zustand";
import { fetchForecast, type CommodityData } from "@/services/api";
import { COMMODITIES } from "@/lib/commodities";

interface CommodityStore {
  commodities: Record<string, CommodityData | null>;
  loading: Record<string, boolean>;
  errors: Record<string, string | null>;
  cacheTimestamps: Record<string, number>;
  isRefreshing: boolean;
  CACHE_DURATION: number;

  fetchCommodity: (id: string) => Promise<void>;
  fetchAllCommodities: () => Promise<void>;
  retryFetch: (id: string) => Promise<void>;
  refreshAll: () => Promise<void>;
  isCacheValid: (id: string) => boolean;
}

export const useCommodityStore = create<CommodityStore>((set, get) => ({
  commodities: {},
  loading: {},
  errors: {},
  cacheTimestamps: {},
  isRefreshing: false,
  CACHE_DURATION: 5 * 60 * 1000,

  isCacheValid: (id) => {
    const ts = get().cacheTimestamps[id];
    return !!ts && Date.now() - ts < get().CACHE_DURATION;
  },

  fetchCommodity: async (id) => {
    if (get().isCacheValid(id) && get().commodities[id]) return;
    set((s) => ({
      loading: { ...s.loading, [id]: true },
      errors: { ...s.errors, [id]: null },
    }));
    try {
      const data = await fetchForecast(id);
      set((s) => ({
        commodities: { ...s.commodities, [id]: data },
        loading: { ...s.loading, [id]: false },
        cacheTimestamps: { ...s.cacheTimestamps, [id]: Date.now() },
      }));
    } catch (err) {
      const message = err instanceof Error ? err.message : "Unknown error";
      set((s) => ({
        loading: { ...s.loading, [id]: false },
        errors: { ...s.errors, [id]: message },
      }));
    }
  },

  fetchAllCommodities: async () => {
    await Promise.all(COMMODITIES.map((c) => get().fetchCommodity(c.id)));
  },

  retryFetch: async (id) => {
    set((s) => ({ cacheTimestamps: { ...s.cacheTimestamps, [id]: 0 } }));
    await get().fetchCommodity(id);
  },

  refreshAll: async () => {
    set({ isRefreshing: true, cacheTimestamps: {} });
    await get().fetchAllCommodities();
    set({ isRefreshing: false });
  },
}));
