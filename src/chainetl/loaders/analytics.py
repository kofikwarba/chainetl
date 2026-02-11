"""Analytics loader for creating database indexes, views, and helper functions."""

import structlog
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

logger = structlog.get_logger()


class AnalyticsLoader:
    """Create and manage analytics infrastructure (indexes, views, functions)."""

    def __init__(self, connection_string: str) -> None:
        """Initialize analytics loader.

        Args:
            connection_string: Postgres connection string
        """
        self.engine = create_engine(connection_string)
        logger.info("analytics_loader_initialized", connection_string=connection_string)

    def create_indexes(self) -> None:
        """Create performance indexes for common query patterns."""
        logger.info("creating_analytics_indexes")

        with Session(self.engine) as session:
            # Blocks table indexes
            session.execute(
                text("""
                CREATE INDEX IF NOT EXISTS idx_blocks_timestamp
                ON blocks(timestamp);
            """)
            )

            # Transactions table indexes
            session.execute(
                text("""
                CREATE INDEX IF NOT EXISTS idx_transactions_value
                ON transactions(value);
            """)
            )

            session.execute(
                text("""
                CREATE INDEX IF NOT EXISTS idx_transactions_type
                ON transactions(transaction_type);
            """)
            )

            # Composite index for time-series queries
            session.execute(
                text("""
                CREATE INDEX IF NOT EXISTS idx_transactions_block_time
                ON transactions(block_number DESC);
            """)
            )

            # Logs table indexes - GIN index for JSONB topics array
            # Note: topics is stored as TEXT, so we'll index on the text field
            session.execute(
                text("""
                CREATE INDEX IF NOT EXISTS idx_logs_address_block
                ON logs(address, block_number DESC);
            """)
            )

            # Token transfers table indexes
            session.execute(
                text("""
                CREATE INDEX IF NOT EXISTS idx_token_transfers_token_block
                ON token_transfers(token_address, block_number DESC);
            """)
            )

            session.execute(
                text("""
                CREATE INDEX IF NOT EXISTS idx_token_transfers_from_to
                ON token_transfers(from_address, to_address);
            """)
            )

            session.execute(
                text("""
                CREATE INDEX IF NOT EXISTS idx_token_transfers_value
                ON token_transfers(value);
            """)
            )

            session.commit()
            logger.info("analytics_indexes_created")

    def create_functions(self) -> None:
        """Create SQL helper functions for blockchain data operations."""
        logger.info("creating_helper_functions")

        with Session(self.engine) as session:
            # Wei to ETH conversion
            session.execute(
                text("""
                CREATE OR REPLACE FUNCTION wei_to_eth(wei NUMERIC)
                RETURNS NUMERIC AS $$
                BEGIN
                    RETURN wei / 1000000000000000000.0;
                END;
                $$ LANGUAGE plpgsql IMMUTABLE;
            """)
            )

            # Wei to Gwei conversion (for gas prices)
            session.execute(
                text("""
                CREATE OR REPLACE FUNCTION wei_to_gwei(wei NUMERIC)
                RETURNS NUMERIC AS $$
                BEGIN
                    RETURN wei / 1000000000.0;
                END;
                $$ LANGUAGE plpgsql IMMUTABLE;
            """)
            )

            # Calculate gas cost in ETH
            session.execute(
                text("""
                CREATE OR REPLACE FUNCTION calculate_gas_cost(
                    gas_used BIGINT,
                    gas_price BIGINT
                )
                RETURNS NUMERIC AS $$
                BEGIN
                    RETURN wei_to_eth(gas_used * gas_price);
                END;
                $$ LANGUAGE plpgsql IMMUTABLE;
            """)
            )

            # Format address (lowercase with 0x prefix)
            session.execute(
                text("""
                CREATE OR REPLACE FUNCTION format_address(address TEXT)
                RETURNS TEXT AS $$
                BEGIN
                    IF address IS NULL THEN
                        RETURN NULL;
                    END IF;
                    -- Ensure 0x prefix and lowercase
                    IF NOT address LIKE '0x%' THEN
                        RETURN '0x' || LOWER(address);
                    END IF;
                    RETURN LOWER(address);
                END;
                $$ LANGUAGE plpgsql IMMUTABLE;
            """)
            )

            # Decode address from indexed topic (remove 0x000...000 padding)
            session.execute(
                text("""
                CREATE OR REPLACE FUNCTION decode_address_from_topic(topic TEXT)
                RETURNS TEXT AS $$
                BEGIN
                    IF topic IS NULL OR LENGTH(topic) < 66 THEN
                        RETURN NULL;
                    END IF;
                    -- Extract last 40 characters (20 bytes) and add 0x prefix
                    RETURN '0x' || SUBSTRING(topic FROM 27 FOR 40);
                END;
                $$ LANGUAGE plpgsql IMMUTABLE;
            """)
            )

            session.commit()
            logger.info("helper_functions_created")

    def create_views(self) -> None:
        """Create materialized views for common analytics queries."""
        logger.info("creating_materialized_views")

        with Session(self.engine) as session:
            # View 1: Daily transaction statistics
            session.execute(
                text("""
                CREATE MATERIALIZED VIEW IF NOT EXISTS daily_transaction_stats AS
                SELECT
                    DATE(to_timestamp(b.timestamp)) as date,
                    COUNT(*) as transaction_count,
                    wei_to_eth(SUM(t.value)) as total_value_eth,
                    wei_to_gwei(
                        AVG(COALESCE(t.gas_price, t.max_fee_per_gas))
                    ) as avg_gas_price_gwei,
                    COUNT(DISTINCT t.from_address) as unique_senders,
                    COUNT(DISTINCT t.to_address) as unique_receivers
                FROM transactions t
                JOIN blocks b ON t.block_number = b.number
                GROUP BY DATE(to_timestamp(b.timestamp))
                ORDER BY date DESC;
            """)
            )

            # View 2: 24-hour token transfer volume
            session.execute(
                text("""
                CREATE MATERIALIZED VIEW IF NOT EXISTS token_transfer_volume_24h AS
                SELECT
                    tt.token_address,
                    tt.token_symbol,
                    COUNT(*) as transfer_count,
                    SUM(tt.value::NUMERIC) as total_volume,
                    COUNT(DISTINCT tt.from_address) as unique_senders,
                    COUNT(DISTINCT tt.to_address) as unique_receivers,
                    MAX(to_timestamp(b.timestamp)) as last_updated
                FROM token_transfers tt
                JOIN blocks b ON tt.block_number = b.number
                WHERE to_timestamp(b.timestamp) > NOW() - INTERVAL '24 hours'
                GROUP BY tt.token_address, tt.token_symbol
                ORDER BY transfer_count DESC;
            """)
            )

            # View 3: Top gas consumers
            session.execute(
                text("""
                CREATE MATERIALIZED VIEW IF NOT EXISTS top_gas_consumers AS
                SELECT
                    t.from_address as address,
                    COUNT(*) as total_transactions,
                    SUM(t.gas) as total_gas_used,
                    wei_to_eth(
                        SUM(t.gas * COALESCE(t.gas_price, t.max_fee_per_gas))
                    ) as total_gas_cost_eth,
                    wei_to_gwei(
                        AVG(COALESCE(t.gas_price, t.max_fee_per_gas))
                    ) as avg_gas_price_gwei
                FROM transactions t
                GROUP BY t.from_address
                ORDER BY total_gas_cost_eth DESC
                LIMIT 1000;
            """)
            )

            # View 4: Active contracts in last 24 hours
            session.execute(
                text("""
                CREATE MATERIALIZED VIEW IF NOT EXISTS active_contracts_24h AS
                SELECT
                    l.address as contract_address,
                    COUNT(DISTINCT l.transaction_hash) as transaction_count,
                    COUNT(*) as log_count,
                    COUNT(DISTINCT t.from_address) as unique_callers,
                    MAX(to_timestamp(b.timestamp)) as last_activity
                FROM logs l
                JOIN transactions t ON l.transaction_hash = t.hash
                JOIN blocks b ON l.block_number = b.number
                WHERE to_timestamp(b.timestamp) > NOW() - INTERVAL '24 hours'
                GROUP BY l.address
                ORDER BY log_count DESC
                LIMIT 1000;
            """)
            )

            session.commit()
            logger.info("materialized_views_created")

    def refresh_views(self) -> None:
        """Refresh all materialized views with latest data."""
        logger.info("refreshing_materialized_views")

        with Session(self.engine) as session:
            views = [
                "daily_transaction_stats",
                "token_transfer_volume_24h",
                "top_gas_consumers",
                "active_contracts_24h",
            ]

            for view in views:
                logger.info("refreshing_view", view=view)
                session.execute(text(f"REFRESH MATERIALIZED VIEW {view};"))

            session.commit()
            logger.info("materialized_views_refreshed")

    def drop_views(self) -> None:
        """Drop all materialized views (useful for testing)."""
        logger.info("dropping_materialized_views")

        with Session(self.engine) as session:
            views = [
                "daily_transaction_stats",
                "token_transfer_volume_24h",
                "top_gas_consumers",
                "active_contracts_24h",
            ]

            for view in views:
                session.execute(text(f"DROP MATERIALIZED VIEW IF EXISTS {view};"))

            session.commit()
            logger.info("materialized_views_dropped")

    def init_analytics(self) -> None:
        """Initialize all analytics infrastructure (indexes, functions, views)."""
        logger.info("initializing_analytics_infrastructure")

        self.create_indexes()
        self.create_functions()
        self.create_views()

        logger.info("analytics_infrastructure_initialized")
