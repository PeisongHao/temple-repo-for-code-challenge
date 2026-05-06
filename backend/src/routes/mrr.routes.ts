import { Router } from "express";
import { mrrController } from "../controllers/mrr.controller";

const router = Router();

router.get("/", mrrController.getMonthlyMrr.bind(mrrController));

export default router;