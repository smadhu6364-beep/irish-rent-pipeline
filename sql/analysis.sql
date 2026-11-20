-- ANALYSE: questions answered with SQL on the star schema.
-- Run with DuckDB:  duckdb data/rent.duckdb < sql/analysis.sql
-- All queries use the headline figure: all bedrooms, all property types.

-- A reusable view: county-level average rent per year.
CREATE OR REPLACE VIEW v_county_year AS
SELECT a.county, y.year, f.rent
FROM fact_rent f
JOIN dim_area a      USING (area_id)
JOIN dim_year y      USING (year_id)
JOIN dim_bedrooms b  USING (bedrooms_id)
JOIN dim_property p  USING (property_id)
WHERE a.area_level = 'county' AND b.bedrooms = 'All bedrooms' AND p.property_type = 'All property types';

-- Q1. Which counties had the fastest rent growth since 2015? (window: FIRST_VALUE, RANK)
CREATE OR REPLACE VIEW q1_growth_since_2015 AS
WITH base AS (
  SELECT county, year, rent,
         FIRST_VALUE(rent) OVER (PARTITION BY county ORDER BY year) AS rent_2015
  FROM v_county_year WHERE year >= 2015
)
SELECT county,
       ROUND(rent_2015) AS rent_2015,
       ROUND(rent) AS rent_latest,
       ROUND(100 * (rent / rent_2015 - 1), 1) AS growth_pct,
       RANK() OVER (ORDER BY rent / rent_2015 DESC) AS growth_rank
FROM base
WHERE year = (SELECT MAX(year) FROM v_county_year)
ORDER BY growth_rank;

-- Q2. Year-on-year change for every county (window: LAG).
CREATE OR REPLACE VIEW q2_yoy AS
SELECT county, year, ROUND(rent) AS rent,
       ROUND(100 * (rent / LAG(rent) OVER (PARTITION BY county ORDER BY year) - 1), 1) AS yoy_pct
FROM v_county_year
ORDER BY county, year;

-- Q3. Dublin against the rest of the country: how big is the Dublin premium each year?
CREATE OR REPLACE VIEW q3_dublin_premium AS
SELECT year,
       ROUND(MAX(rent) FILTER (WHERE county = 'Dublin')) AS dublin,
       ROUND(AVG(rent) FILTER (WHERE county <> 'Dublin')) AS other_counties_avg,
       ROUND(MAX(rent) FILTER (WHERE county = 'Dublin') / AVG(rent) FILTER (WHERE county <> 'Dublin'), 2) AS premium_x
FROM v_county_year
GROUP BY year
ORDER BY year;

-- Q4. Most and least expensive Dublin postal districts. The RTB stopped publishing
-- postal-district figures after 2021, so use the latest year that districts have.
CREATE OR REPLACE VIEW q4_dublin_districts AS
SELECT a.area, y.year, ROUND(f.rent) AS rent,
       RANK() OVER (ORDER BY f.rent DESC) AS dearest_rank
FROM fact_rent f
JOIN dim_area a USING (area_id) JOIN dim_year y USING (year_id)
JOIN dim_bedrooms b USING (bedrooms_id) JOIN dim_property p USING (property_id)
WHERE a.area_level = 'postal district' AND b.bedrooms = 'All bedrooms' AND p.property_type = 'All property types'
  AND y.year = (SELECT MAX(y2.year) FROM fact_rent f2 JOIN dim_area a2 USING (area_id) JOIN dim_year y2 USING (year_id)
                WHERE a2.area_level = 'postal district')
ORDER BY dearest_rank;

-- Q5. One-bed against two-bed: how much more does the extra room cost, by county, latest year?
CREATE OR REPLACE VIEW q5_bedroom_gap AS
SELECT a.county,
       ROUND(MAX(f.rent) FILTER (WHERE b.bedrooms = 'One bed')) AS one_bed,
       ROUND(MAX(f.rent) FILTER (WHERE b.bedrooms = 'Two bed')) AS two_bed,
       ROUND(MAX(f.rent) FILTER (WHERE b.bedrooms = 'Two bed') - MAX(f.rent) FILTER (WHERE b.bedrooms = 'One bed')) AS extra_room
FROM fact_rent f
JOIN dim_area a USING (area_id) JOIN dim_year y USING (year_id)
JOIN dim_bedrooms b USING (bedrooms_id) JOIN dim_property p USING (property_id)
WHERE a.area_level = 'county' AND p.property_type = 'All property types' AND y.year = (SELECT MAX(year) FROM dim_year)
GROUP BY a.county
HAVING one_bed IS NOT NULL AND two_bed IS NOT NULL
ORDER BY extra_room DESC;
