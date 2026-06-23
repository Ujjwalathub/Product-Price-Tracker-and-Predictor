import { COMMODITY_BASE_PRICE } from "@/lib/commodities";

export interface DataPoint {
  time: string; // YYYY-MM-DD
  value: number;
}

export interface CommodityData {
  historical: DataPoint[];
  predictions: DataPoint[];
  lastUpdated: number;
}

interface ForecastResponse {
  asset: string;
  historical: Array<{ date: string; price: number }>;
  predictions: Array<{ date: string; price: number }>;
}

const BASE_URL = import.meta.env.VITE_API_BASE_URL as string | undefined;
const MAX_RETRIES = 3;
const RETRY_DELAYS = [1000, 2000, 4000];

function delay(ms: number) {
  return new Promise((r) => setTimeout(r, ms));
}

function transform(data: ForecastResponse): CommodityData {
  return {
    historical: data.historical.map((d) => ({ time: d.date, value: +d.price.toFixed(2) })),
    predictions: data.predictions.map((d) => ({ time: d.date, value: +d.price.toFixed(2) })),
    lastUpdated: Date.now(),
  };
}

// Deterministic-ish mock generator for offline mode
function generateMock(asset: string): CommodityData {
  const base = COMMODITY_BASE_PRICE[asset] ?? 100;
  const historical: DataPoint[] = [];
  const predictions: DataPoint[] = [];
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  let price = base;
  let seed = asset.split("").reduce((a, c) => a + c.charCodeAt(0), 0);
  const rand = () => {
    seed = (seed * 9301 + 49297) % 233280;
    return seed / 233280;
  };

  const HIST_DAYS = 365;
  for (let i = HIST_DAYS; i >= 1; i--) {
    const d = new Date(today);
    d.setDate(d.getDate() - i);
    const drift = (rand() - 0.48) * base * 0.015;
    price = Math.max(base * 0.4, price + drift);
    historical.push({ time: d.toISOString().slice(0, 10), value: +price.toFixed(2) });
  }

  let pPrice = price;
  for (let i = 1; i <= 30; i++) {
    const d = new Date(today);
    d.setDate(d.getDate() + i);
    const drift = (rand() - 0.45) * base * 0.012;
    pPrice = Math.max(base * 0.4, pPrice + drift);
    predictions.push({ time: d.toISOString().slice(0, 10), value: +pPrice.toFixed(2) });
  }

  return { historical, predictions, lastUpdated: Date.now() };
}

async function fetchOnce(asset: string): Promise<CommodityData> {
  if (!BASE_URL) {
    // simulate latency
    await delay(250 + Math.random() * 400);
    return generateMock(asset);
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 30_000);
  try {
    const res = await fetch(`${BASE_URL}/api/forecast/${asset}`, { signal: controller.signal });
    if (!res.ok) {
      if (res.status === 404) throw new Error("Data not available for this commodity");
      if (res.status >= 500) throw new Error("Server error occurred. Please try again later");
      throw new Error(`Request failed with status ${res.status}`);
    }
    const data = (await res.json()) as ForecastResponse;
    if (!data || !Array.isArray(data.historical) || !Array.isArray(data.predictions)) {
      throw new Error("Invalid data format received");
    }
    return transform(data);
  } catch (err) {
    if ((err as Error).name === "AbortError") {
      throw new Error("Connection timeout. Please check your internet connection");
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function fetchForecast(asset: string): Promise<CommodityData> {
  let lastErr: unknown;
  for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
    try {
      return await fetchOnce(asset);
    } catch (err) {
      lastErr = err;
      const msg = (err as Error).message || "";
      // Don't retry on 4xx-style messages
      if (msg.includes("not available")) throw err;
      if (attempt < MAX_RETRIES) await delay(RETRY_DELAYS[attempt]);
    }
  }
  throw lastErr instanceof Error ? lastErr : new Error("Failed to fetch data");
}
