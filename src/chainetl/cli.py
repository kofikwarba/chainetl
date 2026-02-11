"""Command-line interface."""

from datetime import UTC, datetime

import structlog
import typer

from chainetl.config import settings
from chainetl.extractors.base import BaseExtractor
from chainetl.extractors.base_l2 import BaseL2Extractor
from chainetl.extractors.ethereum import EthereumExtractor
from chainetl.loaders.analytics import AnalyticsLoader
from chainetl.loaders.postgres import PostgresLoader
from chainetl.models.checkpoint import Checkpoint

app = typer.Typer(help="ChainETL - Blockchain data pipelines")
logger = structlog.get_logger()


@app.command()
def sync(
    chain: str = typer.Option("ethereum", help="Blockchain to sync (ethereum, base)"),
    start_block: int | None = typer.Option(None, help="Starting block number"),
    destination: str = typer.Option("postgres", help="Destination (postgres, file)"),
    resume: bool = typer.Option(False, help="Resume from last checkpoint"),
    count: int = typer.Option(1, help="Number of blocks to sync"),
) -> None:
    """Sync blockchain data to destination.

    This command extracts blocks from the configured RPC endpoint and writes
    them to the configured destination. The optional `start_block` sets the
    block number to extract; if omitted the extractor's latest block number
    will be used.

    Use --resume to continue from the last checkpoint. If a checkpoint exists,
    it will start from the next block after the checkpoint.

    Use --count to specify how many blocks to sync (default: 1).

    Examples:
        Sync 10 Ethereum blocks starting from block 18000000:
        $ chainetl sync --chain ethereum --start-block 18000000 --count 10

        Sync 100 Base L2 blocks starting from block 10000000:
        $ chainetl sync --chain base --start-block 10000000 --count 100

        Resume Ethereum sync from last checkpoint:
        $ chainetl sync --chain ethereum --resume --count 1000

        Resume Base L2 sync from last checkpoint:
        $ chainetl sync --chain base --resume --count 1000
    """

    # Log the incoming request; start_block may be resolved later.
    logger.info(
        "starting_sync",
        chain=chain,
        start_block=start_block,
        destination=destination,
        resume=resume,
        count=count,
    )

    # Initialize extractor based on chain
    extractor: BaseExtractor
    if chain == "ethereum":
        extractor = EthereumExtractor(rpc_url=settings.ethereum_rpc_url)
    elif chain == "base":
        extractor = BaseL2Extractor(rpc_url=settings.base_rpc_url)
    else:
        typer.echo(f"Chain '{chain}' not supported. Supported chains: ethereum, base")
        raise typer.Exit(1)

    # Initialize loader
    if destination == "postgres":
        loader = PostgresLoader(settings.database_url)
    else:
        typer.echo(f"Destination '{destination}' not supported yet")
        raise typer.Exit(1)

    # Get starting block
    if resume:
        checkpoint = loader.load_checkpoint(chain)
        if checkpoint:
            start_block = checkpoint.last_synced_block + 1
            typer.echo(
                f"Resuming from checkpoint: block {checkpoint.last_synced_block} -> {start_block}"
            )
        else:
            typer.echo("No checkpoint found, starting from latest block")
            start_block = extractor.extract_latest_block_number()
    elif start_block is None:
        start_block = extractor.extract_latest_block_number()
        typer.echo(f"Starting from latest block: {start_block}")
    else:
        typer.echo(f"Starting from block: {start_block}")

    # Extract and load
    try:
        if count == 1:
            # Single block extraction
            block = extractor.extract_block(start_block)

            # Check for reorg
            if loader.detect_reorg(block):
                typer.echo(
                    f"WARNING: Chain reorganization detected at block {block.number}",
                    err=True,
                )
                typer.echo(
                    "The new block's parent hash doesn't match the previous block.",
                    err=True,
                )
                typer.echo("Continuing with sync (reorg handling is basic).", err=True)

            loader.load_block(block)
            typer.echo(f"Loaded block {block.number}: {block.hash}")

            # Save checkpoint
            checkpoint = Checkpoint(
                chain=chain,
                last_synced_block=block.number,
                last_synced_hash=block.hash,
                synced_at=datetime.now(UTC),
                status="active",
            )
            loader.save_checkpoint(checkpoint)
            typer.echo(f"Checkpoint saved at block {block.number}")

        else:
            # Batch extraction
            end_block = start_block + count - 1
            typer.echo(f"Syncing blocks {start_block} to {end_block} ({count} blocks)")

            # Show progress for larger batches
            if count >= 10:
                with typer.progressbar(
                    range(start_block, end_block + 1),
                    label="Extracting blocks",
                    show_pos=True,
                ) as progress:
                    blocks = []
                    for block_num in progress:
                        block = extractor.extract_block(block_num)
                        blocks.append(block)
            else:
                blocks = extractor.extract_blocks(start_block, end_block)

            # Check for reorg in first block
            if blocks and loader.detect_reorg(blocks[0]):
                typer.echo(
                    f"WARNING: Chain reorganization detected at block {blocks[0].number}",
                    err=True,
                )
                typer.echo(
                    "The new block's parent hash doesn't match the previous block.",
                    err=True,
                )
                typer.echo("Continuing with sync (reorg handling is basic).", err=True)

            loader.load_blocks(blocks)
            typer.echo(f"Loaded {len(blocks)} blocks")

            # Save checkpoint at the last block
            last_block = blocks[-1]
            checkpoint = Checkpoint(
                chain=chain,
                last_synced_block=last_block.number,
                last_synced_hash=last_block.hash,
                synced_at=datetime.now(UTC),
                status="active",
            )
            loader.save_checkpoint(checkpoint)
            typer.echo(f"Checkpoint saved at block {last_block.number}")

    except Exception as e:
        logger.exception("sync_failed", error=str(e))
        typer.echo(f"Sync failed: {e}")
        raise typer.Exit(1)


@app.command()
def status(
    chain: str = typer.Option("ethereum", help="Blockchain to check (ethereum, base)"),
) -> None:
    """Show sync status and checkpoint information.

    Examples:
        Check Ethereum sync status:
        $ chainetl status --chain ethereum

        Check Base L2 sync status:
        $ chainetl status --chain base
    """
    typer.echo("ChainETL Status:")
    typer.echo(f"  Chain: {chain}")
    typer.echo("  Status: Ready")

    # Show RPC endpoint for the chain
    if chain == "ethereum":
        typer.echo(f"  RPC: {settings.ethereum_rpc_url}")
    elif chain == "base":
        typer.echo(f"  RPC: {settings.base_rpc_url}")
    else:
        typer.echo(f"  Chain '{chain}' not supported")
        raise typer.Exit(1)

    typer.echo(f"  Database: {settings.database_url}")

    # Show checkpoint if available
    try:
        loader = PostgresLoader(settings.database_url)
        checkpoint = loader.load_checkpoint(chain)
        if checkpoint:
            typer.echo("\nCheckpoint:")
            typer.echo(f"  Last synced block: {checkpoint.last_synced_block}")
            typer.echo(f"  Last synced hash: {checkpoint.last_synced_hash}")
            typer.echo(f"  Synced at: {checkpoint.synced_at}")
            typer.echo(f"  Status: {checkpoint.status}")
        else:
            typer.echo(f"\nCheckpoint: None (no {chain} sync yet)")
    except Exception as e:
        logger.warning("failed_to_load_checkpoint", error=str(e), chain=chain)


@app.command()
def init_analytics() -> None:
    """Initialize analytics infrastructure (indexes, views, functions).

    This command creates database indexes for improved query performance,
    materialized views for pre-aggregated analytics, and SQL helper functions
    for blockchain-specific operations.

    Run this once after initial data sync to enable fast analytics queries.

    Examples:
        Initialize analytics infrastructure:
        $ chainetl init-analytics

    What this creates:
        - Performance indexes on transactions, logs, token_transfers
        - Materialized views for daily stats, gas consumption, token volume
        - Helper functions for wei/eth conversion, address formatting, etc.
    """
    typer.echo("Initializing analytics infrastructure...")

    try:
        analytics = AnalyticsLoader(settings.database_url)

        typer.echo("Creating performance indexes...")
        analytics.create_indexes()
        typer.echo("✓ Indexes created")

        typer.echo("Creating SQL helper functions...")
        analytics.create_functions()
        typer.echo("✓ Helper functions created")

        typer.echo("Creating materialized views...")
        analytics.create_views()
        typer.echo("✓ Materialized views created")

        typer.echo("\n✓ Analytics infrastructure initialized successfully!")
        typer.echo("\nNext steps:")
        typer.echo("  1. Run queries from examples/queries.sql")
        typer.echo("  2. Refresh views periodically: chainetl refresh-analytics")
        typer.echo("  3. Query materialized views for fast analytics")

    except Exception as e:
        logger.exception("init_analytics_failed", error=str(e))
        typer.echo(f"Failed to initialize analytics: {e}", err=True)
        raise typer.Exit(1)


@app.command()
def refresh_analytics() -> None:
    """Refresh materialized views with latest data.

    Materialized views cache query results for performance. Run this command
    periodically to update views with the latest blockchain data.

    Examples:
        Refresh all analytics views:
        $ chainetl refresh-analytics

    Recommended frequency:
        - High-activity chains: Every hour
        - Low-activity chains: Daily
        - After large data syncs: Immediately
    """
    typer.echo("Refreshing materialized views...")

    try:
        analytics = AnalyticsLoader(settings.database_url)
        analytics.refresh_views()
        typer.echo("✓ All materialized views refreshed successfully!")
        typer.echo("\nViews updated:")
        typer.echo("  - daily_transaction_stats")
        typer.echo("  - token_transfer_volume_24h")
        typer.echo("  - top_gas_consumers")
        typer.echo("  - active_contracts_24h")

    except Exception as e:
        logger.exception("refresh_analytics_failed", error=str(e))
        typer.echo(f"Failed to refresh analytics: {e}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
