# PostgreSQL/PostGIS Database Hygiene Tool

A comprehensive Python script for cleaning and maintaining PostgreSQL databases with PostGIS support.

## Features

- **VACUUM Operations**: Regular and FULL vacuum with analyze
- **Reindexing**: Rebuild indexes to reduce bloat and improve performance
- **Statistics Updates**: Update table statistics for better query planning
- **Dead Tuples Analysis**: Identify and clean up dead tuples
- **Table Bloat Reports**: Monitor table and index sizes
- **PostGIS Support**: Special maintenance for spatial tables and GIST indexes
- **Comprehensive Reporting**: Before/after statistics to track improvements

## Prerequisites

- Python 3.6 or higher
- PostgreSQL database access
- (Optional) PostGIS extension installed in your database

## Installation

1. Install the required Python dependencies:

```bash
pip install -r requirements.txt
```

Or install directly:

```bash
pip install psycopg2-binary
```

## Usage

### Basic Commands

#### Show Statistics Only

Get current database statistics without making changes:

```bash
python db_hygiene.py \
  --host localhost \
  --database mydb \
  --user postgres \
  --password yourpassword \
  --stats
```

#### Run VACUUM ANALYZE

Clean up dead tuples and update statistics:

```bash
python db_hygiene.py \
  --host localhost \
  --database mydb \
  --user postgres \
  --password yourpassword \
  --vacuum
```

#### Run FULL VACUUM

**WARNING**: This locks tables and can take a long time. Use during maintenance windows only.

```bash
python db_hygiene.py \
  --host localhost \
  --database mydb \
  --user postgres \
  --password yourpassword \
  --vacuum \
  --full
```

#### Reindex All Tables

Rebuild all indexes to reduce bloat:

```bash
python db_hygiene.py \
  --host localhost \
  --database mydb \
  --user postgres \
  --password yourpassword \
  --reindex
```

#### PostGIS Maintenance

Run maintenance specific to PostGIS spatial tables:

```bash
python db_hygiene.py \
  --host localhost \
  --database mydb \
  --user postgres \
  --password yourpassword \
  --postgis
```

#### Full Hygiene Routine

Run all maintenance operations in sequence:

```bash
python db_hygiene.py \
  --host localhost \
  --database mydb \
  --user postgres \
  --password yourpassword \
  --full-hygiene
```

### Advanced Options

#### Specify a Schema

Work on a specific schema instead of 'public':

```bash
python db_hygiene.py \
  --host localhost \
  --database mydb \
  --user postgres \
  --password yourpassword \
  --schema myschema \
  --full-hygiene
```

#### Custom Port

Connect to PostgreSQL on a non-standard port:

```bash
python db_hygiene.py \
  --host localhost \
  --port 5433 \
  --database mydb \
  --user postgres \
  --password yourpassword \
  --stats
```

## What Each Operation Does

### VACUUM

- Reclaims storage occupied by dead tuples
- Makes space available for reuse
- Updates statistics for the query planner
- **VACUUM FULL**: Rewrites entire table, locks it, but reclaims maximum space

### ANALYZE

- Collects statistics about table contents
- Helps query planner make better decisions
- Updates row count estimates
- Always runs with VACUUM in this tool

### REINDEX

- Rebuilds indexes from scratch
- Removes index bloat
- Can fix corrupted indexes
- Improves index scan performance

### PostGIS Maintenance

- Updates spatial reference system (SRID) information
- Vacuums and reindexes spatial tables
- Optimizes GIST indexes used for spatial queries

## Output Example

```
==================================================================================================
STARTING FULL DATABASE HYGIENE ROUTINE
==================================================================================================

2025-10-30 12:00:00 - INFO - Current database size: 2048 MB
2025-10-30 12:00:01 - INFO - PostGIS Version: 3.3 USE_GEOS=1 USE_PROJ=1 USE_STATS=1

--- BEFORE CLEANUP ---
==================================================================================================
DEAD TUPLES STATISTICS
==================================================================================================
Table                          Live         Dead         %Dead    Last Vacuum
--------------------------------------------------------------------------------------------------
users                          150000       15000        10.0     2025-10-29 10:00:00
locations                      500000       25000        5.0      2025-10-28 15:30:00
==================================================================================================

--- VACUUM ANALYZE ---
2025-10-30 12:00:05 - INFO - Running VACUUM ANALYZE on public.users...
2025-10-30 12:00:15 - INFO - Completed VACUUM ANALYZE on public.users
...

--- AFTER CLEANUP ---
==================================================================================================
DEAD TUPLES STATISTICS
==================================================================================================
Table                          Live         Dead         %Dead    Last Vacuum
--------------------------------------------------------------------------------------------------
users                          150000       0            0.0      2025-10-30 12:00:15
locations                      500000       0            0.0      2025-10-30 12:00:25
==================================================================================================

2025-10-30 12:05:00 - INFO - Current database size: 1950 MB

==================================================================================================
HYGIENE ROUTINE COMPLETED
==================================================================================================
Duration: 0:05:00
Initial size: 2048 MB
Final size: 1950 MB
==================================================================================================
```

## Best Practices

1. **Regular Maintenance**: Run VACUUM ANALYZE weekly or after large data changes
2. **Off-Peak Hours**: Schedule maintenance during low-traffic periods
3. **Monitor First**: Run with `--stats` first to understand your database state
4. **VACUUM FULL Caution**: Only use `--full` during planned maintenance windows
5. **Test First**: Test on a development database before running on production
6. **Backups**: Always ensure you have recent backups before maintenance

## Scheduling with Cron

Add to your crontab for weekly Sunday 2 AM maintenance:

```cron
0 2 * * 0 /usr/bin/python3 /path/to/db_hygiene.py --host localhost --database mydb --user postgres --password secret --full-hygiene >> /var/log/db_hygiene.log 2>&1
```

## Environment Variables

For security, consider using environment variables for credentials:

```bash
export DB_HOST=localhost
export DB_NAME=mydb
export DB_USER=postgres
export DB_PASS=yourpassword

python db_hygiene.py \
  --host $DB_HOST \
  --database $DB_NAME \
  --user $DB_USER \
  --password $DB_PASS \
  --full-hygiene
```

## Troubleshooting

### Permission Errors

Ensure your database user has appropriate permissions:

```sql
GRANT ALL PRIVILEGES ON DATABASE mydb TO postgres;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO postgres;
```

### Connection Errors

- Verify PostgreSQL is running: `systemctl status postgresql`
- Check pg_hba.conf for connection permissions
- Verify firewall rules allow connection to PostgreSQL port

### Lock Timeouts

If operations are taking too long or timing out:
- Use regular VACUUM instead of VACUUM FULL
- Run maintenance during off-peak hours
- Consider vacuuming tables individually instead of all at once

## Safety Notes

- **VACUUM FULL**: Locks tables exclusively - use with caution
- **REINDEX**: Can be resource-intensive on large databases
- **Schema Changes**: Don't run during schema migrations
- **Always backup**: Have recent backups before major maintenance

## License

This tool is provided as-is for database maintenance purposes.
