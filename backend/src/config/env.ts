import dotenv from "dotenv";

dotenv.config();

export const env = {
  port: process.env.PORT || "4000",
  gcpProjectId: process.env.GCP_PROJECT_ID || "",
  bigQueryDataset: process.env.BIGQUERY_DATASET || "stripe_mrr",
};

if (!env.gcpProjectId) {
  throw new Error("Missing GCP_PROJECT_ID in .env");
}