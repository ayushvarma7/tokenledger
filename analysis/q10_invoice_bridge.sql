-- Why is the provider invoice higher than metered cost?
select billing_month, round(sum(invoice_usd), 2) as invoice_usd, round(sum(metered_usd), 2) as metered_usd,
       round(sum(copied_days_usd), 2) as copied_days_usd, round(sum(held_or_unreadable_usd), 2) as held_or_unreadable_usd,
       round(sum(price_usd), 2) as old_price_usd, round(sum(unexplained_volume_usd), 4) as unexplained_usd
from ${published}.recon_invoice group by 1 order by 1
