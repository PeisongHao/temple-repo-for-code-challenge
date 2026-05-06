import { bigquery } from "../config/bigquery";
import { env } from "../config/env";
import { MonthlyMrr } from "../models/mrr.model";

export class MrrService {
  async getMonthlyMrr(): Promise<MonthlyMrr[]> {
    const query = `
      SELECT
        s.simulated_month AS month,

        ROUND(
          SUM(
            i.unit_amount * i.quantity / i.interval_count
          ) / 100,
          2
        ) AS mrr_amount

      FROM \`${env.gcpProjectId}.${env.bigQueryDataset}.stripe_subscriptions_raw\` s

      JOIN \`${env.gcpProjectId}.${env.bigQueryDataset}.stripe_subscription_items_raw\` i
        ON s.subscription_id = i.subscription_id

      WHERE s.status IN ('active', 'past_due')
        AND s.simulated_month IS NOT NULL

      GROUP BY s.simulated_month

      ORDER BY s.simulated_month;
    `;

    const [rows] = await bigquery.query({ query });

    return rows.map((row: any) => ({
      month: Number(row.month),
      mrr_amount: Number(row.mrr_amount),
    }));
  }
}

export const mrrService = new MrrService();