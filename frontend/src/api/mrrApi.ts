import axios from "axios";
import type { MonthlyMrr, MrrApiResponse } from "../types/mrr";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:4000";

export async function fetchMonthlyMrr(): Promise<MonthlyMrr[]> {
  const response = await axios.get<MrrApiResponse>(`${API_BASE_URL}/api/mrr`);

  if (!response.data.success) {
    throw new Error("Failed to fetch MRR data");
  }
  return response.data.data;
}