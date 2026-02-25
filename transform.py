import duckdb

DB_FILE = 'marketing_pipeline.duckdb'

con = duckdb.connect(DB_FILE)

# -----------------------------------------------
# MODEL 1: stg_campaigns
# Clean, standardized staging table
# -----------------------------------------------

con.execute("DROP TABLE IF EXISTS stg_campaigns")

con.execute("""
    CREATE TABLE stg_campaigns AS
    SELECT
        id,
        CAST(c_date AS DATE)        AS campaign_date,
        campaign_name,
        category,
        campaign_id,
        impressions,
        mark_spent                  AS spend,
        clicks,
        leads,
        orders,
        revenue
    FROM raw_campaigns
    WHERE impressions > 0
      AND mark_spent > 0
""")

print("✓ stg_campaigns created")
print(con.execute("SELECT COUNT(*) FROM stg_campaigns").fetchone()[0], "rows")

# -----------------------------------------------
# MODEL 2: fct_daily_performance
# One row per campaign per day + calculated KPIs
# -----------------------------------------------

con.execute("DROP TABLE IF EXISTS fct_daily_performance")

con.execute("""
    CREATE TABLE fct_daily_performance AS
    SELECT
        campaign_date,
        campaign_name,
        category,
        spend,
        impressions,
        clicks,
        leads,
        orders,
        revenue,

        -- KPI calculations
        ROUND(clicks * 100.0 / impressions, 2)   AS ctr,
        ROUND(orders * 100.0 / clicks, 2)         AS conversion_rate,
        ROUND(revenue / NULLIF(spend, 0), 2)      AS roas,
        ROUND(spend / NULLIF(orders, 0), 2)        AS cost_per_order

    FROM stg_campaigns
""")

print("✓ fct_daily_performance created")
print(con.execute("SELECT COUNT(*) FROM fct_daily_performance").fetchone()[0], "rows")

print(con.execute("""
    SELECT campaign_date, campaign_name, spend, ctr, conversion_rate, roas
    FROM fct_daily_performance
    LIMIT 5
""").df())

# -----------------------------------------------
# MODEL 3: dim_campaigns
# Aggregated campaign summary + window functions
# -----------------------------------------------

con.execute("DROP TABLE IF EXISTS dim_campaigns")

con.execute("""
    CREATE TABLE dim_campaigns AS
    WITH campaign_totals AS (
        SELECT
            campaign_name,
            category,
            SUM(spend)         AS total_spend,
            SUM(impressions)   AS total_impressions,
            SUM(clicks)        AS total_clicks,
            SUM(orders)        AS total_orders,
            SUM(revenue)       AS total_revenue,
            MIN(campaign_date) AS first_seen,
            MAX(campaign_date) AS last_seen,
            COUNT(*)           AS active_days
        FROM stg_campaigns
        GROUP BY campaign_name, category
    )
    SELECT
        campaign_name,
        category,
        total_spend,
        total_impressions,
        total_clicks,
        total_orders,
        total_revenue,
        active_days,
        first_seen,
        last_seen,

        -- Overall KPIs
        ROUND(total_clicks * 100.0 / total_impressions, 2)  AS avg_ctr,
        ROUND(total_revenue / NULLIF(total_spend, 0), 2)     AS overall_roas,

        -- Window functions: rank campaigns within their category
        RANK() OVER (
            PARTITION BY category
            ORDER BY total_revenue DESC
        ) AS revenue_rank_in_category,

        -- Window functions: each campaign's spend as % of total spend
        ROUND(total_spend * 100.0 / SUM(total_spend) OVER (), 2) AS pct_of_total_spend,

        -- Window functions: running total of revenue ordered by spend
        SUM(total_revenue) OVER (
            ORDER BY total_spend
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS running_revenue

    FROM campaign_totals
    ORDER BY total_revenue DESC
""")

print("✓ dim_campaigns created")
print(con.execute("SELECT COUNT(*) FROM dim_campaigns").fetchone()[0], "campaigns")

print(con.execute("""
    SELECT 
        campaign_name, 
        category,
        total_spend,
        overall_roas,
        revenue_rank_in_category,
        pct_of_total_spend
    FROM dim_campaigns
    ORDER BY overall_roas DESC
""").df())

con.close()
print("\n✓ All transformations complete!")