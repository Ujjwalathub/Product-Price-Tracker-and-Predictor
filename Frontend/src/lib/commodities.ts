export interface Commodity {
  id: string;
  name: string;
  symbol: string;
  unit: string;
  color: string;
  predictionColor: string;
}

export const COMMODITIES: Commodity[] = [
  { id: "gold", name: "Gold", symbol: "XAU", unit: "USD/oz", color: "#d4af37", predictionColor: "#f0c75e" },
  { id: "silver", name: "Silver", symbol: "XAG", unit: "USD/oz", color: "#9ca3af", predictionColor: "#cbd5e1" },
  { id: "oil", name: "Brent Crude Oil", symbol: "BRENT", unit: "USD/bbl", color: "#1e3a8a", predictionColor: "#60a5fa" },
  { id: "natgas", name: "Natural Gas", symbol: "NG", unit: "USD/MMBtu", color: "#0e7490", predictionColor: "#22d3ee" },
  { id: "petrol", name: "Petrol", symbol: "RBOB", unit: "USD/gal", color: "#b91c1c", predictionColor: "#fb7185" },
];

export const COMMODITY_BASE_PRICE: Record<string, number> = {
  gold: 2350,
  silver: 29,
  oil: 82,
  natgas: 2.7,
  petrol: 3.45,
};
