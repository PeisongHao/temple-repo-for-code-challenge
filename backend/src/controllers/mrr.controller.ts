import { Request, Response, NextFunction } from "express";
import { mrrService } from "../services/mrr.service";

export class MrrController {
  async getMonthlyMrr(
    req: Request,
    res: Response,
    next: NextFunction
  ): Promise<void> {
    try {
      const data = await mrrService.getMonthlyMrr();

      res.json({
        success: true,
        data,
      });
    } catch (error) {
      next(error);
    }
  }
}

export const mrrController = new MrrController();