# E-commerce KPI Dashboard

A Python pipeline that cleans 541,909 real sales lines, loads them into a PostgreSQL star schema and feeds a 4-page Power BI dashboard.

![Results preview](images/apercu.png)

*Preview generated in Python (`src/apercu.py`). This is not a Power BI screenshot.*

## Problem

An online store cannot clearly see how much it really sells, to whom, and whether its customers come back. Excel is no longer enough for this volume.

## Results

Period: December 1, 2010 to December 9, 2011.

- **£9.77M in net sales** from 19,773 orders, with an average basket of £518
- **The end of the year drives the business:** £1.43M in November 2011, against £0.48M in April
- **The United Kingdom makes 85% of sales**
- **24% of customers (the "Champions") generate 67% of revenue** from identified customers
- **756 "At risk" customers** brought in £844k and have not bought recently, so they are the first group to win back
- **65% of customers** placed at least two orders

## Architecture

```mermaid
flowchart LR
    A[Raw CSV<br/>541,909 lines] --> B[Python ETL<br/>pandas]
    B --> C[(PostgreSQL<br/>star schema)]
    B --> D[Clean CSV files]
    D --> E[Power BI<br/>20 DAX measures]
```

The model has one sales table (`fact_ventes`) and four dimensions: date, product, customer and country. The report pages cover the overview, customers, cohorts and a simulated conversion funnel.

## Technologies

Python (pandas, SQLAlchemy), PostgreSQL, SQL, Power BI (DAX, Power Query), Docker, pytest

## Installation and usage

```bash
git clone https://github.com/ousmajalloh405-eng/dashboard-kpis-ecommerce.git
cd dashboard-kpis-ecommerce
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # then choose a password
python -m src.etl_pipeline        # clean the data (downloaded if missing)
docker compose up -d              # start PostgreSQL
python -m src.db_setup            # load the database
python -m pytest                  # 17 tests, 3 of them need the database
```

Open the dashboard with `dashboards/ecommerce.pbip`. See the [Power BI guide (in French)](docs/GUIDE_POWER_BI.md).

## Project structure

```
src/          ETL, database loading and preview
sql/          schema and analysis queries
dashboards/   Power BI report (.pbip), DAX measures and theme
tests/        automated tests
docs/         Power BI guide
scripts/      daily refresh script
```

## Cleaning rules

| Rule | Lines removed |
|---|---|
| Exact duplicates | 5,268 |
| Zero or negative price (stock adjustments, debts) | 2,512 |
| Non-product codes (shipping, bank fees, discounts) | 2,921 |
| **Lines kept** | **531,208** |

Cancellations are kept with a negative amount. Removing them would inflate revenue by £476k.

## Limitations

- **Simulated conversion.** The dataset has no website visits. The script generates them to show the method, on a separate and clearly labelled page.
- **Limited year-over-year comparison.** Only the first 9 days of December exist in both years (+9.8%).
- **15% of net revenue** has no customer ID. It counts in sales but not in the customer analysis.
- **The first cohort needs caution:** December 2010 customers may have bought before the data starts.
- **Daily refresh:** `scripts/run_daily.sh` is provided but not deployed.
- **Power BI report:** its structure is validated against Microsoft's schemas. The display and DAX measures still need a check in Power BI Desktop.

## Sources

- Data: [Online Retail, UCI](https://archive.ics.uci.edu/dataset/352/online+retail), CSV copy hosted by Databricks
- Brief: project 6 of [pimp-your-portfolio](https://github.com/gpenessot/pimp-your-portfolio), by Gaël Penessot

## Author

Ousmane Diallo: [LinkedIn](https://www.linkedin.com/in/ousmane-diallo-b8a2b83b9/) | [GitHub](https://github.com/ousmajalloh405-eng)
