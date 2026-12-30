{# Schemas are <prefix>_<layer> in every environment. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
  {{ var('prefix') }}{{ '_' ~ custom_schema_name if custom_schema_name else '' }}
{%- endmacro %}
