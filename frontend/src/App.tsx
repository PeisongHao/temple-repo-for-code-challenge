import { useEffect, useMemo, useState } from "react";
import "antd/dist/reset.css";

import { fetchMonthlyMrr } from "./api/mrrApi";
import type { MonthlyMrr } from "./types/mrr";
import MrrChart from "./components/MrrChart";
import MrrTable from "./components/MrrTable";
import StatCard from "./components/StatCard";
import "./index.css";

function App() {
  const [data, setData] = useState<MonthlyMrr[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>("");

  useEffect(() => {
    async function loadData() {
      try {
        setLoading(true);
        const result = await fetchMonthlyMrr();
        setData(result);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unknown error");
      } finally {
        setLoading(false);
      }
    }

    loadData();
  }, []);

  const stats = useMemo(() => {
    if (data.length === 0) {
      return {
        latestMrr: 0,
        firstMrr: 0,
        growthAmount: 0,
        growthRate: 0,
      };
    }

    const sorted = [...data].sort((a, b) => a.month - b.month);
    const first = sorted[0].mrr_amount;
    const latest = sorted[sorted.length - 1].mrr_amount;
    const growthAmount = latest - first;
    const growthRate = first === 0 ? 0 : (growthAmount / first) * 100;

    return {
      latestMrr: latest,
      firstMrr: first,
      growthAmount,
      growthRate,
    };
  }, [data]);

  if (loading) {
    return (
      <main className="page">
        <div className="loading-card">Loading MRR dashboard...</div>
      </main>
    );
  }

  if (error) {
    return (
      <main className="page">
        <div className="error-card">
          <h2>Failed to load dashboard</h2>
          <p>{error}</p>
          <p>Please make sure the backend is running on port 4000.</p>
        </div>
      </main>
    );
  }

  return (
    <main className="page">
      <section className="hero">
        <div>
          <p className="eyebrow">AI-Native MRR Dashboard</p>
          <h1>Stripe Monthly Recurring Revenue</h1>
          <p className="hero-subtitle">
            MRR trend calculated from Stripe subscriptions loaded into BigQuery.
          </p>
        </div>
      </section>

      <section className="stats-grid">
        <StatCard
          title="Latest MRR"
          value={`$${stats.latestMrr.toLocaleString()}`}
          subtitle="Most recent simulated month"
        />

        <StatCard
          title="First Month MRR"
          value={`$${stats.firstMrr.toLocaleString()}`}
          subtitle="Starting baseline"
        />

        <StatCard
          title="MRR Growth"
          value={`$${stats.growthAmount.toLocaleString()}`}
          subtitle={`${stats.growthRate.toFixed(1)}% change`}
        />
      </section>

      <section className="content-grid">
        <MrrChart data={data} />
        <MrrTable data={data} />
      </section>
    </main>
  );
}

export default App;