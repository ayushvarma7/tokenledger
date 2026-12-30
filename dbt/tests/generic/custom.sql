{% test unique_offset(model) %}
select kafka_partition, kafka_offset from {{ model }} group by 1, 2 having count(*) > 1
{% endtest %}

{% test no_price_overlap(model) %}
select a.model from {{ model }} a join {{ model }} b
  on a.model = b.model and a.effective_from < b.effective_from and a.effective_to > b.effective_from
{% endtest %}
