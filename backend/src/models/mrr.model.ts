export interface MonthlyMrr {
  month: number;
  mrr_amount: number;
}

export interface MrrApiResponse {
  success: boolean;
  data: MonthlyMrr[];
}