# AI-Native MRR Dashboard

A simple Monthly Recurring Revenue dashboard built with **Stripe**, **BigQuery**, **Node.js/Express/TypeScript**, and **React/TypeScript**.

This project generates Stripe test subscription data, loads the subscription data into BigQuery, calculates monthly MRR with SQL, and displays the MRR trend in a React dashboard.

## Screenshot

![MRR Dashboard](./screenshots/dashboard.png)

## Root Environment Variables

Create a `.env` file in the project root:

```env
STRIPE_SECRET_KEY=sk_test_xxxxxxxxxxxxxxxxx
STRIPE_PRICE_IDS=price_xxx_starter,price_xxx_growth,price_xxx_pro

GCP_PROJECT_ID=cobalt-verve-406703
BIGQUERY_DATASET=stripe_mrr
```

| Variable | Description |
|---|---|
| `STRIPE_SECRET_KEY` | Stripe test mode secret key. Used by the Python scripts to create and read Stripe test data. |
| `STRIPE_PRICE_IDS` | Comma-separated Stripe recurring Price IDs. The data generator randomly assigns these prices to subscriptions. |
| `GCP_PROJECT_ID` | Google Cloud project ID. |
| `BIGQUERY_DATASET` | BigQuery dataset name used to store Stripe subscription data. |

## Python Scripts

Install Python dependencies:

```bash
pip install stripe python-dotenv python-dateutil google-cloud-bigquery
```

### Generate Stripe Test Data

```bash
python scripts/generate_stripe_data.py
```

This script creates Stripe test customers and subscriptions using Stripe Test Clocks.

It generates:

- 6 simulated months
- 50–100 customers per month
- active subscriptions
- canceled subscriptions
- past_due subscriptions

### Load Stripe Data into BigQuery

```bash
python scripts/extract_stripe_to_bigquery.py
```

This script reads Stripe subscriptions from Test Clocks and loads the data into BigQuery.

It creates two BigQuery tables:

```text
stripe_subscriptions_raw
stripe_subscription_items_raw
```

## Backend Setup

Go to the backend folder:

```bash
cd backend
```

Create `backend/.env`:

```env
PORT=4000
GCP_PROJECT_ID=cobalt-verve-406703
BIGQUERY_DATASET=stripe_mrr
```

| Variable | Description |
|---|---|
| `PORT` | Backend server port. Default is `4000`. |
| `GCP_PROJECT_ID` | Google Cloud project ID. |
| `BIGQUERY_DATASET` | BigQuery dataset name. |

Install dependencies:

```bash
npm install
```

Start the backend:

```bash
npm run dev
```

Backend API:

```text
http://localhost:4000/api/mrr
```

## Frontend Setup

Go to the frontend folder:

```bash
cd frontend
```

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:4000
```

| Variable | Description |
|---|---|
| `VITE_API_BASE_URL` | Backend API base URL used by the React frontend. |

Install dependencies:

```bash
npm install
```

Start the frontend:

```bash
npm run dev
```

Open the app:

```text
http://localhost:5173
```

## MRR Logic

MRR is calculated from Stripe subscription items.

Rules:

- Include `active` subscriptions
- Include `past_due` subscriptions
- Exclude `canceled` subscriptions
- Use recurring subscription price, not invoice payment amount