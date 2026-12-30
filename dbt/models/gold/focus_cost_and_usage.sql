-- Charges in FOCUS 1.5 column names so they can sit beside cloud bills. Aligned, not certified.
select cast(posting_month as timestamp) as BillingPeriodStart,
       cast(add_months(posting_month, 1) as timestamp) as BillingPeriodEnd,
       cast(usage_date as timestamp) as ChargePeriodStart,
       cast(usage_date + interval 1 day as timestamp) as ChargePeriodEnd,
       'Usage' as ChargeCategory, charge_class as ChargeClass,
       concat(model_version, ' ', lower(token_direction), ' tokens',
              case when entry = 'Credit' then ', credit for a closed month' else '' end) as ChargeDescription,
       'AI and Machine Learning' as ServiceCategory, 'LLM API' as ServiceName,
       c.team as SubAccountId, t.cost_center as x_CostCenter, workload as x_Workload,
       concat(model_version, '-', lower(token_direction)) as SkuId,
       concat(model_version, '-', lower(token_direction), '-', list_unit_price_per_1m) as SkuPriceId,
       to_json(named_struct('ModelDeveloper', 'OpenAI', 'ModelId', model_version,
           'TokenDirection', token_direction, 'TokenCacheAction', 'Uncached')) as SkuPriceDetails,
       tokens as ConsumedQuantity, 'Tokens' as ConsumedUnit,
       cast(tokens / 1000000 as decimal(18, 6)) as PricingQuantity, '1M Tokens' as PricingUnit,
       list_unit_price_per_1m as ListUnitPrice, cost_usd as ListCost,
       cost_usd as BilledCost, cost_usd as EffectiveCost, 'USD' as BillingCurrency
from {{ ref('fct_charge') }} c left join {{ ref('dim_team') }} t on t.team = c.team
