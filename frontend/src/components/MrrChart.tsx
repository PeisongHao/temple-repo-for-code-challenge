import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { MonthlyMrr } from "../types/mrr";

interface MrrChartProps {
  data: MonthlyMrr[];
}

export default function MrrChart({ data }: MrrChartProps) {
  const chartData = data.map((item) => ({
    ...item,
    monthLabel: `Month ${item.month}`,
  }));

  return (
    <div className="panel">
      <div className="panel-header">
        <h2>Monthly Recurring Revenue Trend</h2>
        <p>MRR calculated from active and past_due subscriptions.</p>
      </div>

      <div className="chart-container">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="monthLabel" />
            <YAxis
              tickFormatter={(value) => `$${Number(value).toLocaleString()}`}
            />
            <Tooltip
              formatter={(value) => [
                `$${Number(value).toLocaleString()}`,
                "MRR",
              ]}
              labelFormatter={(label) => label}
            />
            <Line
              type="monotone"
              dataKey="mrr_amount"
              strokeWidth={3}
              dot={{ r: 5 }}
              activeDot={{ r: 7 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}