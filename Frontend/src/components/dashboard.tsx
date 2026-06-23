import { useEffect } from "react";
import { RefreshCw, Activity } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CommodityChart } from "@/components/commodity-chart";
import { COMMODITIES } from "@/lib/commodities";
import { useCommodityStore } from "@/stores/commodity-store";

export function Dashboard() {
  const fetchAll = useCommodityStore((s) => s.fetchAllCommodities);
  const refreshAll = useCommodityStore((s) => s.refreshAll);
  const isRefreshing = useCommodityStore((s) => s.isRefreshing);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-10 border-b border-border/60 bg-background/80 backdrop-blur-lg">
        <div className="mx-auto flex max-w-[1600px] items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight">
                Commodity Price Predictor
              </h1>
              <p className="text-xs text-muted-foreground">
                Historical prices + ML forecasts · 5 assets
              </p>
            </div>
          </div>
          <Button
            onClick={refreshAll}
            disabled={isRefreshing}
            variant="outline"
            size="sm"
            className="gap-2"
            aria-label="Refresh all commodity data"
          >
            <RefreshCw className={`h-4 w-4 ${isRefreshing ? "animate-spin" : ""}`} />
            {isRefreshing ? "Refreshing…" : "Refresh all"}
          </Button>
        </div>
      </header>

      <main className="mx-auto max-w-[1600px] px-6 py-6">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {COMMODITIES.map((c) => (
            <CommodityChart key={c.id} commodity={c} />
          ))}
        </div>
      </main>
    </div>
  );
}
