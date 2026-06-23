import { createFileRoute } from "@tanstack/react-router";
import { Dashboard } from "@/components/dashboard";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Commodity Price Predictor" },
      {
        name: "description",
        content:
          "Live historical prices and ML-based forecasts for Gold, Silver, Brent Crude, Natural Gas, and Petrol.",
      },
      { property: "og:title", content: "Commodity Price Predictor" },
      {
        property: "og:description",
        content:
          "Live historical prices and ML-based forecasts for Gold, Silver, Brent Crude, Natural Gas, and Petrol.",
      },
    ],
  }),
  component: Dashboard,
});
