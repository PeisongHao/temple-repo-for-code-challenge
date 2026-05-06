import { BigQuery } from "@google-cloud/bigquery";
import { env } from "./env";

export const bigquery = new BigQuery({
  projectId: env.gcpProjectId,
});