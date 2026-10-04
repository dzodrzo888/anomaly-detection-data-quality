# Anomaly Detection for Data Quality Monitoring

An anomaly detection project investigating machine learning approaches
for detecting data quality issues in distributed data systems.

The project compares traditional rule-based data quality checks with
machine learning-based anomaly detection methods using DuckDB and
Google BigQuery.

## Research Question

How effectively can machine learning algorithms detect data quality
anomalies compared with traditional rule-based approaches?

## Anomaly Types

The project focuses on five types of data quality anomalies:

- Missing values
- Duplicate records
- Schema violations
- Statistical/value outliers
- Data drift

## Methods

The following approaches will be compared:

### Rule-based methods
- Data completeness checks
- Uniqueness checks
- Validity checks
- Consistency checks

### Machine learning methods
- Isolation Forest
- Local Outlier Factor
- Autoencoder

## Technologies

- Python
- SQL
- DuckDB
- Google BigQuery
- scikit-learn
- PyTorch / TensorFlow
- Great Expectations

## Project Structure

```text
├── data/           # Datasets (not tracked by Git)
├── notebooks/      # Exploratory analysis and experiments
├── src/            # Main Python source code
├── sql/            # SQL queries for DuckDB and BigQuery
├── tests/          # Tests
├── configs/        # Configuration files
└── scripts/        # Utility scripts