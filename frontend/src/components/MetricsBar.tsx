import type { MetricsSummary } from "../types";

interface MetricsBarProps {
  metrics: MetricsSummary | null;
}

export function MetricsBar({ metrics }: MetricsBarProps) {
  if (!metrics) return null;

  // H8: Show "—" when no AI orders exist, and show sample size (n=...) when available
  const accuracyDisplay =
    metrics.extraction_accuracy_pct !== null && metrics.voice_orders > 0
      ? `${metrics.extraction_accuracy_pct}% (n=${metrics.voice_orders})`
      : "—";

  const cards = [
    {
      label: "Orders Recorded",
      value: String(metrics.total_orders),
      sub: `${metrics.voice_orders} AI-assisted`,
    },
    {
      label: "Confirmed Without Edits",
      value: accuracyDisplay,
      sub: `${metrics.edited_orders} owner edits`,
    },
    {
      label: "Avg Parse Latency",
      value: metrics.avg_parse_latency_ms ? `${metrics.avg_parse_latency_ms} ms` : "—",
      sub: "Gemini structured output",
    },
    {
      label: "Avg Time to Confirm",
      value: metrics.avg_time_to_confirm_ms
        ? `${(metrics.avg_time_to_confirm_ms / 1000).toFixed(1)} s`
        : "—",
      sub: `${metrics.low_stock_count} low-stock alerts`,
    },
  ];

  return (
    <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {cards.map((c) => (
        <div key={c.label} className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            {c.label}
          </p>
          <p className="mt-1 text-xl font-bold text-slate-900">{c.value}</p>
          <p className="text-[11px] text-slate-500">{c.sub}</p>
        </div>
      ))}
    </section>
  );
}
