import { useEffect, useRef } from "react";
import {
  createChart,
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";
import { format, parseISO } from "date-fns";
import { RefreshCw, AlertCircle, Maximize2 } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { useCommodityStore } from "@/stores/commodity-store";
import type { Commodity } from "@/lib/commodities";

interface Props {
  commodity: Commodity;
}

function toTs(iso: string): UTCTimestamp {
  return Math.floor(parseISO(iso).getTime() / 1000) as UTCTimestamp;
}

export function CommodityChart({ commodity }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const histSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);
  const predSeriesRef = useRef<ISeriesApi<"Line"> | null>(null);

  const data = useCommodityStore((s) => s.commodities[commodity.id]);
  const loading = useCommodityStore((s) => s.loading[commodity.id]);
  const error = useCommodityStore((s) => s.errors[commodity.id]);
  const retryFetch = useCommodityStore((s) => s.retryFetch);
  const fetchCommodity = useCommodityStore((s) => s.fetchCommodity);

  // Keep latest data accessible from the chart-init effect (handles StrictMode remount)
  const dataRef = useRef(data);
  dataRef.current = data;

  useEffect(() => {
    fetchCommodity(commodity.id);
  }, [commodity.id, fetchCommodity]);

  // init chart
  useEffect(() => {
    if (!containerRef.current || chartRef.current) return;
    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height: 280,
      layout: {
        background: { color: "transparent" },
        textColor: "rgba(120, 130, 145, 1)",
        fontFamily: "inherit",
      },
      grid: {
        vertLines: { color: "rgba(120, 130, 145, 0.08)" },
        horzLines: { color: "rgba(120, 130, 145, 0.08)" },
      },
      rightPriceScale: { borderColor: "rgba(120, 130, 145, 0.15)" },
      timeScale: {
        borderColor: "rgba(120, 130, 145, 0.15)",
        timeVisible: false,
        secondsVisible: false,
      },
      crosshair: { mode: 1 },
      autoSize: false,
      handleScroll: true,
      handleScale: true,
    });

    histSeriesRef.current = chart.addSeries(LineSeries, {
      color: commodity.color,
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
      title: "History",
    });
    predSeriesRef.current = chart.addSeries(LineSeries, {
      color: commodity.predictionColor,
      lineWidth: 2,
      lineStyle: 2, // dashed
      priceLineVisible: false,
      lastValueVisible: true,
      title: "Forecast",
    });

    chartRef.current = chart;

    // Hydrate immediately if data already in store (covers StrictMode remount)
    const current = dataRef.current;
    if (current) {
      histSeriesRef.current.setData(
        current.historical.map((d) => ({ time: toTs(d.time), value: d.value })),
      );
      predSeriesRef.current.setData(
        current.predictions.map((d) => ({ time: toTs(d.time), value: d.value })),
      );
      chart.timeScale().fitContent();
    }

    const ro = new ResizeObserver(() => {
      if (chartRef.current && containerRef.current) {
        chartRef.current.applyOptions({ width: containerRef.current.clientWidth });
      }
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
      histSeriesRef.current = null;
      predSeriesRef.current = null;
    };
  }, [commodity.color, commodity.predictionColor]);

  // push data
  useEffect(() => {
    if (!data || !histSeriesRef.current || !predSeriesRef.current) return;
    histSeriesRef.current.setData(
      data.historical.map((d) => ({ time: toTs(d.time), value: d.value })),
    );
    predSeriesRef.current.setData(
      data.predictions.map((d) => ({ time: toTs(d.time), value: d.value })),
    );
    chartRef.current?.timeScale().fitContent();
  }, [data]);

  const handleResetZoom = () => {
    chartRef.current?.timeScale().fitContent();
  };

  const latest = data?.historical[data.historical.length - 1];
  const prevDay = data?.historical[data.historical.length - 2];
  const change = latest && prevDay ? latest.value - prevDay.value : 0;
  const changePct = latest && prevDay ? (change / prevDay.value) * 100 : 0;
  const positive = change >= 0;

  return (
    <Card className="overflow-hidden border-border/60 bg-card/60 backdrop-blur transition-colors hover:border-border">
      <CardHeader className="flex flex-row items-start justify-between gap-2 space-y-0 pb-2">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <CardTitle className="text-base font-semibold tracking-tight">
              {commodity.name}
            </CardTitle>
            <Badge variant="outline" className="font-mono text-[10px]">
              {commodity.symbol}
            </Badge>
          </div>
          <div className="text-xs text-muted-foreground">{commodity.unit}</div>
        </div>
        <div className="text-right">
          {latest ? (
            <>
              <div className="font-mono text-lg font-semibold tabular-nums">
                {latest.value.toLocaleString(undefined, { minimumFractionDigits: 2 })}
              </div>
              <div
                className={`font-mono text-xs tabular-nums ${
                  positive ? "text-emerald-500" : "text-rose-500"
                }`}
              >
                {positive ? "▲" : "▼"} {Math.abs(change).toFixed(2)} ({changePct.toFixed(2)}%)
              </div>
            </>
          ) : (
            <Skeleton className="h-6 w-20" />
          )}
        </div>
      </CardHeader>
      <CardContent className="pt-2">
        <div className="relative">
          <div ref={containerRef} className="h-[280px] w-full" />

          {loading && !data && (
            <div className="absolute inset-0 flex items-center justify-center bg-card/40 backdrop-blur-sm">
              <Skeleton className="h-full w-full" />
            </div>
          )}

          {error && !loading && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-card/80 p-4 text-center">
              <AlertCircle className="h-6 w-6 text-destructive" />
              <p className="max-w-xs text-sm text-muted-foreground">{error}</p>
              <Button
                size="sm"
                variant="outline"
                onClick={() => retryFetch(commodity.id)}
                className="gap-2"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Retry
              </Button>
            </div>
          )}
        </div>

        <div className="mt-3 flex items-center justify-between text-xs">
          <div className="flex items-center gap-4 text-muted-foreground">
            <span className="inline-flex items-center gap-1.5">
              <span
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: commodity.color }}
              />
              History
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span
                className="h-0.5 w-3"
                style={{ backgroundColor: commodity.predictionColor }}
              />
              Forecast
            </span>
          </div>
          <div className="flex items-center gap-2">
            {data && (
              <span className="text-muted-foreground">
                Updated {format(new Date(data.lastUpdated), "HH:mm")}
              </span>
            )}
            <Button
              size="icon"
              variant="ghost"
              className="h-6 w-6"
              onClick={handleResetZoom}
              aria-label="Reset zoom"
            >
              <Maximize2 className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
