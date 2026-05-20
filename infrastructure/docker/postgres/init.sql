-- Healthcare Intelligence Platform DB init
-- PostGIS extension for geospatial queries
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
-- MLflow needs its own schema
CREATE SCHEMA IF NOT EXISTS mlflow;
