import app from "./app";
import { env } from "./config/env";

app.listen(Number(env.port), () => {
  console.log(`Backend API running at http://localhost:${env.port}`);
});