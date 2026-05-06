SELECT
  s.simulated_month AS month,

  ROUND(
    SUM(
      i.unit_amount * i.quantity / i.interval_count
    ) / 100,
    2
  ) AS mrr_amount

FROM `cobalt-verve-406703.stripe_mrr.stripe_subscriptions_raw` s

JOIN `cobalt-verve-406703.stripe_mrr.stripe_subscription_items_raw` i
  ON s.subscription_id = i.subscription_id

WHERE s.status IN ('active', 'past_due')
  AND s.simulated_month IS NOT NULL

GROUP BY s.simulated_month

ORDER BY s.simulated_month;