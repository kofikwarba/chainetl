"""Tests for Phase 6: Analytics & Query Optimization."""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from chainetl.loaders.analytics import AnalyticsLoader
from chainetl.loaders.postgres import PostgresLoader
from chainetl.models.block import Block
from chainetl.models.log import Log
from chainetl.models.token_transfer import TokenTransfer
from chainetl.models.transaction import Transaction


@pytest.fixture
def shared_engine():
    """Create a shared database engine for all loaders."""

    engine = create_engine("sqlite:///:memory:")
    yield engine
    engine.dispose()


@pytest.fixture
def postgres_loader(shared_engine) -> PostgresLoader:
    """Create a PostgresLoader with shared test database."""
    loader = PostgresLoader.__new__(PostgresLoader)
    loader.engine = shared_engine
    from chainetl.loaders.postgres import Base

    Base.metadata.create_all(shared_engine)
    return loader


@pytest.fixture
def analytics_loader(shared_engine) -> AnalyticsLoader:
    """Create an AnalyticsLoader with shared test database."""
    loader = AnalyticsLoader.__new__(AnalyticsLoader)
    loader.engine = shared_engine
    return loader


@pytest.fixture
def sample_data(postgres_loader: PostgresLoader) -> None:
    """Load sample data for testing analytics."""
    # Create blocks
    blocks = [
        Block(number=100, hash="0x" + "a" * 64, parent_hash="0x" + "b" * 64, timestamp=1700000000),
        Block(number=101, hash="0x" + "c" * 64, parent_hash="0x" + "a" * 64, timestamp=1700000012),
        Block(number=102, hash="0x" + "d" * 64, parent_hash="0x" + "c" * 64, timestamp=1700000024),
    ]
    postgres_loader.load_blocks(blocks)

    # Create transactions
    transactions = [
        Transaction(
            hash="0x" + "e" * 64,
            block_number=100,
            block_hash="0x" + "a" * 64,
            transaction_index=0,
            **{
                "from": "0x" + "f" * 40,
                "to": "0x" + "1" * 40,
                "value": 1000000000000000000,  # 1 ETH
                "input": "0x",
                "gas": 21000,
                "gasPrice": 50000000000,  # 50 gwei
                "nonce": 0,
                "type": 0,
            },
        ),
        Transaction(
            hash="0x" + "g" * 64,
            block_number=101,
            block_hash="0x" + "c" * 64,
            transaction_index=0,
            **{
                "from": "0x" + "2" * 40,
                "to": "0x" + "3" * 40,
                "value": 2000000000000000000,  # 2 ETH
                "input": "0x",
                "gas": 21000,
                "gasPrice": 60000000000,  # 60 gwei
                "nonce": 0,
                "type": 0,
            },
        ),
    ]
    postgres_loader.load_transactions(transactions)

    # Create logs (with explicit field aliases)
    logs = [
        Log(
            address="0x" + "4" * 40,
            topics=["0x" + "5" * 64, "0x" + "6" * 64],
            data="0x1234",
            logIndex=0,
            transactionHash="0x" + "e" * 64,
            blockNumber=100,
        ),
    ]
    postgres_loader.load_logs(logs)

    # Create token transfers
    token_transfers = [
        TokenTransfer(
            transaction_hash="0x" + "e" * 64,
            log_index=0,
            block_number=100,
            token_address="0x" + "7" * 40,
            token_standard="ERC-20",
            from_address="0x" + "8" * 40,
            to_address="0x" + "9" * 40,
            value="1000",
            token_symbol="TEST",
        ),
    ]
    postgres_loader.load_token_transfers(token_transfers)


def test_analytics_loader_initialization(analytics_loader: AnalyticsLoader) -> None:
    """AnalyticsLoader should initialize successfully."""
    assert analytics_loader.engine is not None


def test_create_indexes(analytics_loader: AnalyticsLoader, sample_data: None) -> None:
    """create_indexes should create all performance indexes."""
    analytics_loader.create_indexes()

    # Verify indexes were created by checking they don't error on re-creation
    analytics_loader.create_indexes()  # Should be idempotent


@pytest.mark.skip(reason="PostgreSQL-specific functions not supported in SQLite")
def test_create_functions(analytics_loader: AnalyticsLoader) -> None:
    """create_functions should create all SQL helper functions."""
    analytics_loader.create_functions()

    with Session(analytics_loader.engine) as session:
        # Test wei_to_eth function
        result = session.execute(text("SELECT wei_to_eth(1000000000000000000)")).scalar()
        assert result == 1.0

        # Test wei_to_gwei function
        result = session.execute(text("SELECT wei_to_gwei(50000000000)")).scalar()
        assert result == 50.0

        # Test calculate_gas_cost function
        result = session.execute(text("SELECT calculate_gas_cost(21000, 50000000000)")).scalar()
        # 21000 * 50 gwei = 0.00105 ETH
        assert abs(result - 0.00105) < 0.000001

        # Test format_address function
        result = session.execute(
            text("SELECT format_address('742d35Cc6634C0532925a3b844Bc9e7595f0bEb')")
        ).scalar()
        assert result == "0x742d35cc6634c0532925a3b844bc9e7595f0beb"

        # Test decode_address_from_topic function
        topic = "0x" + "0" * 24 + "f" * 40
        result = session.execute(text(f"SELECT decode_address_from_topic('{topic}')")).scalar()
        assert result == "0x" + "f" * 40


@pytest.mark.skip(reason="PostgreSQL-specific functions not supported in SQLite")
def test_wei_to_eth_edge_cases(analytics_loader: AnalyticsLoader) -> None:
    """wei_to_eth should handle edge cases correctly."""
    analytics_loader.create_functions()

    with Session(analytics_loader.engine) as session:
        # Zero wei
        result = session.execute(text("SELECT wei_to_eth(0)")).scalar()
        assert result == 0.0

        # Very large value
        result = session.execute(text("SELECT wei_to_eth(1000000000000000000000)")).scalar()
        assert result == 1000.0


@pytest.mark.skip(reason="PostgreSQL-specific functions not supported in SQLite")
def test_format_address_edge_cases(analytics_loader: AnalyticsLoader) -> None:
    """format_address should handle edge cases."""
    analytics_loader.create_functions()

    with Session(analytics_loader.engine) as session:
        # NULL address
        result = session.execute(text("SELECT format_address(NULL)")).scalar()
        assert result is None

        # Already has 0x prefix
        result = session.execute(text("SELECT format_address('0xABCD')")).scalar()
        assert result == "0xabcd"

        # Mixed case
        result = session.execute(text("SELECT format_address('AbCdEf')")).scalar()
        assert result == "0xabcdef"


@pytest.mark.skip(reason="PostgreSQL-specific views not supported in SQLite")
def test_create_views_without_data(analytics_loader: AnalyticsLoader) -> None:
    """create_views should work even with empty tables."""
    # Create functions first (views depend on them)
    analytics_loader.create_functions()

    # This should not error even with no data
    analytics_loader.create_views()


@pytest.mark.skip(reason="PostgreSQL-specific views not supported in SQLite")
def test_create_views_with_data(
    analytics_loader: AnalyticsLoader, postgres_loader: PostgresLoader, sample_data: None
) -> None:
    """create_views should create queryable materialized views."""
    analytics_loader.create_functions()
    analytics_loader.create_views()

    with Session(analytics_loader.engine) as session:
        # Query daily_transaction_stats view
        result = session.execute(text("SELECT COUNT(*) FROM daily_transaction_stats")).scalar()
        assert result is not None

        # Query top_gas_consumers view
        result = session.execute(text("SELECT COUNT(*) FROM top_gas_consumers")).scalar()
        assert result is not None


@pytest.mark.skip(reason="PostgreSQL-specific views not supported in SQLite")
def test_refresh_views(analytics_loader: AnalyticsLoader, sample_data: None) -> None:
    """refresh_views should update all materialized views."""
    analytics_loader.create_functions()
    analytics_loader.create_views()

    # Should not error
    analytics_loader.refresh_views()


@pytest.mark.skip(reason="PostgreSQL-specific views not supported in SQLite")
def test_drop_views(analytics_loader: AnalyticsLoader) -> None:
    """drop_views should remove all materialized views."""
    analytics_loader.create_functions()
    analytics_loader.create_views()

    # Drop views
    analytics_loader.drop_views()

    # Views should not exist anymore
    with Session(analytics_loader.engine) as session:
        with pytest.raises(Exception):
            session.execute(text("SELECT COUNT(*) FROM daily_transaction_stats"))


@pytest.mark.skip(reason="PostgreSQL-specific features not supported in SQLite")
def test_init_analytics(
    analytics_loader: AnalyticsLoader, postgres_loader: PostgresLoader, sample_data: None
) -> None:
    """init_analytics should initialize all infrastructure."""
    analytics_loader.init_analytics()

    # Verify indexes, functions, and views exist
    with Session(analytics_loader.engine) as session:
        # Test a function
        result = session.execute(text("SELECT wei_to_eth(1000000000000000000)")).scalar()
        assert result == 1.0

        # Test a view
        result = session.execute(text("SELECT COUNT(*) FROM daily_transaction_stats")).scalar()
        assert result is not None


@pytest.mark.skip(reason="PostgreSQL-specific features not supported in SQLite")
def test_analytics_query_performance(
    analytics_loader: AnalyticsLoader, postgres_loader: PostgresLoader, sample_data: None
) -> None:
    """Verify analytics queries work with real-world patterns."""
    analytics_loader.init_analytics()

    with Session(analytics_loader.engine) as session:
        # Top gas spenders query
        query = """
        SELECT
            from_address,
            COUNT(*) as tx_count,
            wei_to_eth(SUM(gas * COALESCE(gas_price, max_fee_per_gas))) as total_gas_spent_eth
        FROM transactions
        GROUP BY from_address
        ORDER BY total_gas_spent_eth DESC
        LIMIT 5
        """
        result = session.execute(text(query)).fetchall()
        assert len(result) > 0

        # Token transfer volume query
        query = """
        SELECT
            token_symbol,
            COUNT(*) as transfer_count
        FROM token_transfers
        GROUP BY token_symbol
        """
        result = session.execute(text(query)).fetchall()
        assert len(result) > 0


def test_composite_index_queries(
    analytics_loader: AnalyticsLoader, postgres_loader: PostgresLoader, sample_data: None
) -> None:
    """Verify queries benefit from composite indexes."""
    analytics_loader.create_indexes()

    with Session(analytics_loader.engine) as session:
        # Query that uses (address, block_number) index
        query = """
        SELECT COUNT(*)
        FROM logs
        WHERE address = '0x4444444444444444444444444444444444444444'
            AND block_number > 50
        """
        result = session.execute(text(query)).scalar()
        assert result is not None


@pytest.mark.skip(reason="PostgreSQL-specific views not supported in SQLite")
def test_materialized_view_refresh_updates_data(
    analytics_loader: AnalyticsLoader, postgres_loader: PostgresLoader, sample_data: None
) -> None:
    """Refreshing views should include new data."""
    analytics_loader.init_analytics()

    with Session(analytics_loader.engine) as session:
        # Add more transactions
        new_tx = Transaction(
            hash="0x" + "h" * 64,
            block_number=103,
            block_hash="0x" + "e" * 64,
            transaction_index=0,
            **{
                "from": "0x" + "a" * 40,
                "to": "0x" + "b" * 40,
                "value": 1000000000000000000,
                "input": "0x",
                "gas": 21000,
                "gasPrice": 100000000000,
                "nonce": 0,
                "type": 0,
            },
        )
        postgres_loader.load_transaction(new_tx)

        # Refresh views
        analytics_loader.refresh_views()

        # Count should potentially change (or stay same, but refresh shouldn't error)
        result = session.execute(text("SELECT COUNT(*) FROM top_gas_consumers")).scalar()
        assert result is not None
