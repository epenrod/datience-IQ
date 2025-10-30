#!/usr/bin/env python3
"""
PostgreSQL/PostGIS Database Hygiene and Cleanup Script

This script performs various maintenance tasks on PostgreSQL databases with PostGIS:
- VACUUM (full and analyze)
- REINDEX tables and indexes
- Update table statistics
- Clean up dead tuples
- PostGIS-specific maintenance
- Check database bloat
- Optimize spatial indexes
"""

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import argparse
import sys
from datetime import datetime
from typing import Optional, List, Tuple
import logging


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DatabaseHygiene:
    """Handle PostgreSQL/PostGIS database maintenance and cleanup operations."""

    def __init__(self, host: str, port: int, database: str, user: str, password: str):
        """Initialize database connection parameters."""
        self.conn_params = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password
        }
        self.conn = None
        self.cursor = None

    def connect(self):
        """Establish database connection."""
        try:
            self.conn = psycopg2.connect(**self.conn_params)
            self.conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            self.cursor = self.conn.cursor()
            logger.info(f"Connected to database: {self.conn_params['database']}")
            return True
        except psycopg2.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            return False

    def disconnect(self):
        """Close database connection."""
        if self.cursor:
            self.cursor.close()
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")

    def get_all_tables(self, schema: str = 'public') -> List[str]:
        """Get all tables in the specified schema."""
        try:
            query = """
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = %s
                ORDER BY tablename;
            """
            self.cursor.execute(query, (schema,))
            tables = [row[0] for row in self.cursor.fetchall()]
            logger.info(f"Found {len(tables)} tables in schema '{schema}'")
            return tables
        except psycopg2.Error as e:
            logger.error(f"Failed to get tables: {e}")
            return []

    def vacuum_analyze_table(self, table: str, schema: str = 'public', full: bool = False):
        """Run VACUUM ANALYZE on a specific table."""
        try:
            vacuum_type = "VACUUM FULL" if full else "VACUUM"
            query = f"{vacuum_type} ANALYZE {schema}.{table};"
            logger.info(f"Running {vacuum_type} ANALYZE on {schema}.{table}...")
            self.cursor.execute(query)
            logger.info(f"Completed {vacuum_type} ANALYZE on {schema}.{table}")
        except psycopg2.Error as e:
            logger.error(f"Failed to vacuum table {table}: {e}")

    def vacuum_all_tables(self, schema: str = 'public', full: bool = False):
        """Run VACUUM ANALYZE on all tables in the schema."""
        tables = self.get_all_tables(schema)
        if not tables:
            logger.warning("No tables found to vacuum")
            return

        logger.info(f"Starting vacuum operation on {len(tables)} tables...")
        for table in tables:
            self.vacuum_analyze_table(table, schema, full)

    def reindex_table(self, table: str, schema: str = 'public'):
        """Reindex a specific table."""
        try:
            query = f"REINDEX TABLE {schema}.{table};"
            logger.info(f"Reindexing {schema}.{table}...")
            self.cursor.execute(query)
            logger.info(f"Completed reindex on {schema}.{table}")
        except psycopg2.Error as e:
            logger.error(f"Failed to reindex table {table}: {e}")

    def reindex_all_tables(self, schema: str = 'public'):
        """Reindex all tables in the schema."""
        tables = self.get_all_tables(schema)
        if not tables:
            logger.warning("No tables found to reindex")
            return

        logger.info(f"Starting reindex operation on {len(tables)} tables...")
        for table in tables:
            self.reindex_table(table, schema)

    def analyze_table(self, table: str, schema: str = 'public'):
        """Run ANALYZE to update statistics for a table."""
        try:
            query = f"ANALYZE {schema}.{table};"
            logger.info(f"Analyzing {schema}.{table}...")
            self.cursor.execute(query)
            logger.info(f"Completed analyze on {schema}.{table}")
        except psycopg2.Error as e:
            logger.error(f"Failed to analyze table {table}: {e}")

    def get_dead_tuples_stats(self, schema: str = 'public') -> List[Tuple]:
        """Get statistics about dead tuples in tables."""
        try:
            query = """
                SELECT
                    schemaname,
                    relname AS table_name,
                    n_live_tup AS live_tuples,
                    n_dead_tup AS dead_tuples,
                    CASE WHEN n_live_tup > 0
                        THEN ROUND((n_dead_tup::numeric / n_live_tup::numeric) * 100, 2)
                        ELSE 0
                    END AS dead_tuple_percent,
                    last_vacuum,
                    last_autovacuum,
                    last_analyze,
                    last_autoanalyze
                FROM pg_stat_user_tables
                WHERE schemaname = %s
                ORDER BY n_dead_tup DESC;
            """
            self.cursor.execute(query, (schema,))
            stats = self.cursor.fetchall()

            logger.info("\n" + "="*100)
            logger.info("DEAD TUPLES STATISTICS")
            logger.info("="*100)
            logger.info(f"{'Table':<30} {'Live':<12} {'Dead':<12} {'%Dead':<8} {'Last Vacuum':<20}")
            logger.info("-"*100)

            for row in stats:
                table_name = row[1]
                live_tuples = row[2] or 0
                dead_tuples = row[3] or 0
                dead_percent = row[4] or 0
                last_vacuum = row[5] or row[6] or 'Never'

                logger.info(f"{table_name:<30} {live_tuples:<12} {dead_tuples:<12} {dead_percent:<8} {str(last_vacuum):<20}")

            logger.info("="*100 + "\n")
            return stats
        except psycopg2.Error as e:
            logger.error(f"Failed to get dead tuples stats: {e}")
            return []

    def get_table_bloat(self, schema: str = 'public'):
        """Estimate table bloat."""
        try:
            query = """
                SELECT
                    schemaname,
                    tablename,
                    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS total_size,
                    pg_size_pretty(pg_relation_size(schemaname||'.'||tablename)) AS table_size,
                    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename) - pg_relation_size(schemaname||'.'||tablename)) AS indexes_size
                FROM pg_tables
                WHERE schemaname = %s
                ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
            """
            self.cursor.execute(query, (schema,))
            bloat_info = self.cursor.fetchall()

            logger.info("\n" + "="*100)
            logger.info("TABLE SIZE INFORMATION")
            logger.info("="*100)
            logger.info(f"{'Table':<30} {'Total Size':<15} {'Table Size':<15} {'Indexes Size':<15}")
            logger.info("-"*100)

            for row in bloat_info:
                table_name = row[1]
                total_size = row[2]
                table_size = row[3]
                indexes_size = row[4]

                logger.info(f"{table_name:<30} {total_size:<15} {table_size:<15} {indexes_size:<15}")

            logger.info("="*100 + "\n")
        except psycopg2.Error as e:
            logger.error(f"Failed to get table bloat info: {e}")

    def check_postgis_version(self):
        """Check if PostGIS is installed and get version."""
        try:
            query = "SELECT PostGIS_full_version();"
            self.cursor.execute(query)
            version = self.cursor.fetchone()[0]
            logger.info(f"PostGIS Version: {version}")
            return True
        except psycopg2.Error as e:
            logger.warning(f"PostGIS not installed or not accessible: {e}")
            return False

    def get_spatial_tables(self, schema: str = 'public') -> List[str]:
        """Get all tables with geometry columns."""
        try:
            query = """
                SELECT DISTINCT f_table_name
                FROM geometry_columns
                WHERE f_table_schema = %s
                ORDER BY f_table_name;
            """
            self.cursor.execute(query, (schema,))
            tables = [row[0] for row in self.cursor.fetchall()]
            logger.info(f"Found {len(tables)} spatial tables in schema '{schema}'")
            return tables
        except psycopg2.Error as e:
            logger.error(f"Failed to get spatial tables: {e}")
            return []

    def update_spatial_statistics(self, table: str, schema: str = 'public'):
        """Update statistics for PostGIS tables."""
        try:
            # Get geometry columns for this table
            query = """
                SELECT f_geometry_column
                FROM geometry_columns
                WHERE f_table_schema = %s AND f_table_name = %s;
            """
            self.cursor.execute(query, (schema, table))
            geom_columns = [row[0] for row in self.cursor.fetchall()]

            if not geom_columns:
                logger.warning(f"No geometry columns found for {schema}.{table}")
                return

            for geom_col in geom_columns:
                # Update geometry column statistics
                query = f"SELECT UpdateGeometrySRID('{schema}', '{table}', '{geom_col}', ST_SRID({geom_col})) FROM {schema}.{table} LIMIT 1;"
                try:
                    self.cursor.execute(query)
                except psycopg2.Error:
                    pass  # May fail if already correct

                logger.info(f"Updated spatial statistics for {schema}.{table}.{geom_col}")
        except psycopg2.Error as e:
            logger.error(f"Failed to update spatial statistics for {table}: {e}")

    def vacuum_spatial_tables(self, schema: str = 'public', full: bool = False):
        """Run VACUUM on all spatial tables."""
        spatial_tables = self.get_spatial_tables(schema)
        if not spatial_tables:
            logger.warning("No spatial tables found")
            return

        logger.info(f"Vacuuming {len(spatial_tables)} spatial tables...")
        for table in spatial_tables:
            self.vacuum_analyze_table(table, schema, full)

    def reindex_spatial_tables(self, schema: str = 'public'):
        """Reindex all spatial tables and their GIST indexes."""
        spatial_tables = self.get_spatial_tables(schema)
        if not spatial_tables:
            logger.warning("No spatial tables found")
            return

        logger.info(f"Reindexing {len(spatial_tables)} spatial tables...")
        for table in spatial_tables:
            self.reindex_table(table, schema)

    def get_database_size(self):
        """Get current database size."""
        try:
            query = f"SELECT pg_size_pretty(pg_database_size('{self.conn_params['database']}'));"
            self.cursor.execute(query)
            size = self.cursor.fetchone()[0]
            logger.info(f"Current database size: {size}")
            return size
        except psycopg2.Error as e:
            logger.error(f"Failed to get database size: {e}")
            return None

    def run_full_hygiene(self, schema: str = 'public', full_vacuum: bool = False):
        """Run complete hygiene routine."""
        logger.info("\n" + "="*100)
        logger.info("STARTING FULL DATABASE HYGIENE ROUTINE")
        logger.info("="*100 + "\n")

        start_time = datetime.now()

        # Get initial database size
        initial_size = self.get_database_size()

        # Check PostGIS
        has_postgis = self.check_postgis_version()

        # Get statistics before cleanup
        logger.info("\n--- BEFORE CLEANUP ---")
        self.get_dead_tuples_stats(schema)
        self.get_table_bloat(schema)

        # Run VACUUM ANALYZE on all tables
        logger.info("\n--- VACUUM ANALYZE ---")
        self.vacuum_all_tables(schema, full=full_vacuum)

        # Reindex all tables
        logger.info("\n--- REINDEX ---")
        self.reindex_all_tables(schema)

        # PostGIS specific maintenance
        if has_postgis:
            logger.info("\n--- POSTGIS MAINTENANCE ---")
            self.vacuum_spatial_tables(schema, full=full_vacuum)
            self.reindex_spatial_tables(schema)

        # Get statistics after cleanup
        logger.info("\n--- AFTER CLEANUP ---")
        self.get_dead_tuples_stats(schema)
        self.get_table_bloat(schema)

        # Get final database size
        final_size = self.get_database_size()

        end_time = datetime.now()
        duration = end_time - start_time

        logger.info("\n" + "="*100)
        logger.info("HYGIENE ROUTINE COMPLETED")
        logger.info("="*100)
        logger.info(f"Duration: {duration}")
        logger.info(f"Initial size: {initial_size}")
        logger.info(f"Final size: {final_size}")
        logger.info("="*100 + "\n")


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='PostgreSQL/PostGIS Database Hygiene and Cleanup Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run full hygiene routine
  python db_hygiene.py --host localhost --database mydb --user postgres --password secret --full-hygiene

  # Just vacuum and analyze
  python db_hygiene.py --host localhost --database mydb --user postgres --password secret --vacuum

  # Run full vacuum (WARNING: locks tables)
  python db_hygiene.py --host localhost --database mydb --user postgres --password secret --vacuum --full

  # Just reindex
  python db_hygiene.py --host localhost --database mydb --user postgres --password secret --reindex

  # Get statistics only
  python db_hygiene.py --host localhost --database mydb --user postgres --password secret --stats
        """
    )

    # Connection parameters
    parser.add_argument('--host', required=True, help='Database host')
    parser.add_argument('--port', type=int, default=5432, help='Database port (default: 5432)')
    parser.add_argument('--database', required=True, help='Database name')
    parser.add_argument('--user', required=True, help='Database user')
    parser.add_argument('--password', required=True, help='Database password')
    parser.add_argument('--schema', default='public', help='Schema to work on (default: public)')

    # Operations
    parser.add_argument('--full-hygiene', action='store_true', help='Run full hygiene routine (vacuum, reindex, stats)')
    parser.add_argument('--vacuum', action='store_true', help='Run VACUUM ANALYZE on all tables')
    parser.add_argument('--full', action='store_true', help='Use VACUUM FULL (WARNING: locks tables)')
    parser.add_argument('--reindex', action='store_true', help='Reindex all tables')
    parser.add_argument('--stats', action='store_true', help='Show database statistics only')
    parser.add_argument('--postgis', action='store_true', help='Run PostGIS-specific maintenance')

    args = parser.parse_args()

    # Create hygiene instance
    db = DatabaseHygiene(args.host, args.port, args.database, args.user, args.password)

    # Connect to database
    if not db.connect():
        sys.exit(1)

    try:
        # Determine what operations to run
        if args.full_hygiene:
            db.run_full_hygiene(args.schema, full_vacuum=args.full)
        else:
            if args.stats:
                db.get_database_size()
                db.check_postgis_version()
                db.get_dead_tuples_stats(args.schema)
                db.get_table_bloat(args.schema)

            if args.vacuum:
                db.vacuum_all_tables(args.schema, full=args.full)

            if args.reindex:
                db.reindex_all_tables(args.schema)

            if args.postgis:
                if db.check_postgis_version():
                    db.vacuum_spatial_tables(args.schema, full=args.full)
                    db.reindex_spatial_tables(args.schema)

            # If no operation specified, show help
            if not (args.stats or args.vacuum or args.reindex or args.postgis):
                parser.print_help()

    finally:
        db.disconnect()


if __name__ == '__main__':
    main()
