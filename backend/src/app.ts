import express, { Request, Response, NextFunction } from "express";
import cors from "cors";
import mrrRoutes from "./routes/mrr.routes";

const app = express();

app.use(cors());
app.use(express.json());

app.get("/", (req: Request, res: Response) => {
  res.json({
    message: "Stripe MRR Dashboard API is running",
  });
});

app.get("/api/health", (req: Request, res: Response) => {
  res.json({
    status: "ok",
    service: "stripe-mrr-backend",
  });
});

app.use("/api/mrr", mrrRoutes);

// Global error handler
app.use((err: Error, req: Request, res: Response, next: NextFunction) => {
  console.error("Unhandled error:", err);

  res.status(500).json({
    success: false,
    message: err.message || "Internal server error",
  });
});

export default app;