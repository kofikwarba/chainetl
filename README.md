<div align="center">

# ChainETL

**Production-grade blockchain data pipelines for Ethereum and Base L2**

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://img.shields.io/badge/tests-89%25%20coverage-brightgreen.svg)](tests/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

[Quick Start](#quick-start) • [Documentation](#documentation) • [Examples](examples/) • [Contributing](CONTRIBUTING.md)

</div>

---

## Overview

ChainETL is an open-source tool for **extracting, transforming, and loading blockchain data** into analytics-ready formats. Think of it as **Airbyte/Fivetran for blockchain data**.

Extract blocks, transactions, logs, and token transfers from Ethereum and Base L2 into PostgreSQL with built-in:
- ✅ **Resumable syncs** with automatic checkpointing
- ✅ **Reorg detection** for data integrity
- ✅ **Multi-chain support** (Ethereum + Base L2)
- ✅ **Analytics-ready** with SQL functions and materialized views
- ✅ **Production-ready** with 89% test coverage and Docker deployment

### Why ChainETL?

| Challenge | ChainETL Solution |
|-----------|-------------------|
| **RPC Complexity** | Clean abstraction layer handles hex conversion, missing fields, and chain differences |
| **Reliability** | Automatic retries, checkpoints, and reorg detection keep your data consistent |
| **Multi-Chain** | Add new EVM chains in <2 hours with abstract extractor interface |
| **Analytics** | Pre-built SQL functions, indexes, and materialized views for instant queries |

---

## Table of Contents

- [Quick Start](#quick-start)
- [Features](#features)
- [Usage](#usage)
- [Analytics](#analytics)
- [Architecture](#architecture)
- [Development](#development)
- [Examples](#examples)
- [FAQ](#faq)
- [Contributing](#contributing)
- [Roadmap](#roadmap)

---

## Quick Start

### Option 1: Docker (Recommended)

Get up and running in 60 seconds:

```bash
# Clone the repository
git clone https://github.com/kofikwarba/chainetl.git
cd chainetl

# Start ChainETL + PostgreSQL
docker-compose up -d

# Sync your first 10 blocks
docker-compose exec chainetl-ethereum chainetl sync --chain ethereum --start-block 18000000 --count 10

# Check status
docker-compose exec chainetl-ethereum chainetl status --chain ethereum
```

**That's it!** Your blockchain data is now in PostgreSQL.

### Option 2: Python (Using uv)

```bash
# Clone and install
git clone https://github.com/kofikwarba/chainetl.git
cd chainetl
uv sync

# Configure environment
cp .env.example .env
# Edit .env with your DATABASE_URL and RPC endpoints

# Create database
createdb chainetl_dev

# Sync blocks
uv run chainetl sync --chain ethereum --start-block 18000000 --count 10
```

---

## Features

### Multi-Chain Support

- **Ethereum** mainnet
- **Base L2** with L2-specific metadata
- **Coming soon:** Polygon, Arbitrum, Optimism

### Complete Data Extraction

| Data Type | Description |
|-----------|-------------|
| **Blocks** | Number, hash, timestamp, gas metrics |
| **Transactions** | Full tx details with EIP-1559 support |
| **Logs** | Smart contract event logs |
| **Token Transfers** | Auto-parsed ERC-20 and ERC-721 transfers |

### Production Features

- **Checkpoints**: Resume from where you left off after interruptions
- **Reorg Detection**: Validates parent hashes to catch chain reorganizations
- **Retry Logic**: Exponential backoff for transient RPC failures
- **Batch Processing**: Efficient bulk inserts (50-200 blocks/sec)
- **Type-Safe**: Full type hints with Pydantic models
- **Docker Ready**: One-command deployment

---

## Usage

### Syncing Data

```bash
# Sync Ethereum blocks
uv run chainetl sync --chain ethereum --start-block 18000000 --count 1000

# Sync Base L2 blocks
uv run chainetl sync --chain base --start-block 10000000 --count 1000

# Resume from checkpoint
uv run chainetl sync --chain ethereum --resume --count 10000

# Sync from latest block
uv run chainetl sync --chain ethereum
```

### Checking Status

```bash
uv run chainetl status --chain ethereum
```

**Example Output:**
```
ChainETL Status:
  Chain: ethereum
  Status: Ready
  RPC: https://eth.llamarpc.com
  Database: postgresql://localhost/chainetl_dev

Checkpoint:
  Last synced block: 18000999
  Last synced hash: 0x7f7889c3686d7f560dd690aeb2a10b49e3a76844543cf78cc0dfe4687e2985d2
  Synced at: 2025-11-16 00:22:02
  Status: active
```

### Multi-Chain Setup

Run multiple chains simultaneously:

```bash
# Terminal 1
uv run chainetl sync --chain ethereum --resume --count 1000

# Terminal 2
uv run chainetl sync --chain base --resume --count 1000
```

Each chain maintains its own independent checkpoint.

---

## Analytics

ChainETL includes built-in analytics infrastructure for instant insights.

### Initialize Analytics

```bash
chainetl init-analytics
```

This creates:
- **Performance indexes** on addresses, timestamps, block numbers
- **SQL helper functions** for wei ↔ ETH conversion, gas calculations
- **Materialized views** for pre-aggregated metrics

### Example Queries

See [examples/queries.sql](examples/queries.sql) for 15+ ready-to-use analytics queries:

```sql
-- Top 10 gas spenders
SELECT
    from_address,
    COUNT(*) as tx_count,
    wei_to_eth(SUM(gas * COALESCE(gas_price, max_fee_per_gas))) as total_gas_spent_eth
FROM transactions
WHERE block_number > (SELECT MAX(number) - 1000 FROM blocks)
GROUP BY from_address
ORDER BY total_gas_spent_eth DESC
LIMIT 10;

-- Daily token transfer volume
SELECT * FROM token_transfer_volume_24h
ORDER BY transfer_count DESC
LIMIT 20;
```

### SQL Helper Functions

- `wei_to_eth(wei)` - Convert wei to ETH
- `wei_to_gwei(wei)` - Convert wei to gwei
- `calculate_gas_cost(gas_used, gas_price)` - Total gas cost in ETH
- `format_address(address)` - Normalize address formatting
- `decode_address_from_topic(topic)` - Extract address from event topic

### Refresh Materialized Views

```bash
chainetl refresh-analytics
```

---

## Architecture

ChainETL uses a modular, extensible architecture:

```
┌─────────────┐
│  RPC Nodes  │  (Ethereum, Base L2, ...)
└──────┬──────┘
       │
┌──────▼──────┐
│ Extractors  │  Abstract interface for multi-chain support
└──────┬──────┘
       │
┌──────▼──────┐
│   Models    │  Type-safe Pydantic validation
└──────┬──────┘
       │
┌──────▼──────┐
│   Loaders   │  PostgreSQL + Checkpointing
└──────┬──────┘
       │
┌──────▼──────┐
│  Analytics  │  SQL functions + Materialized views
└─────────────┘
```

**Key Design Principles:**
- **Abstract Extractor Pattern**: Add new chains by implementing a simple interface
- **Type-Safe Models**: Catch errors at development time with Pydantic
- **Checkpoint System**: Independent checkpoints per chain for resilience
- **Batch Processing**: Efficient bulk operations for performance

See full [Architecture Diagram](#architecture-diagram) below.

---

## Development

### Setup

```bash
# Install dependencies (including dev tools)
uv sync --all-extras

# Run tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=src --cov-report=html

# Type checking
uv run mypy src/

# Linting
uv run ruff check .

# Format code
uv run ruff format .
```

**Current test coverage:** 89% (49 tests)

### Running Tests

```bash
# All tests
uv run pytest

# Specific test file
uv run pytest tests/test_extractors.py

# Verbose output
uv run pytest -v

# Coverage report
uv run pytest --cov=src --cov-report=term-missing
```

### Adding a New Chain

See [CONTRIBUTING.md](CONTRIBUTING.md) for a detailed guide. Most EVM-compatible chains can be added in <2 hours by implementing the `BaseExtractor` interface.

---

## Examples

Detailed guides in the [`examples/`](examples/) directory:

- **[Ethereum Sync Guide](examples/ethereum.md)** - Complete walkthrough for Ethereum
- **[Base L2 Sync Guide](examples/base.md)** - Base L2 with L2-specific fields
- **[Analytics Queries](examples/queries.sql)** - 15+ pre-built SQL queries
- **[Environment Config](.env.example)** - Configuration template

---

## Configuration

### Environment Variables

Create a `.env` file:

```bash
# Database (required)
DATABASE_URL=postgresql://localhost/chainetl_dev

# RPC endpoints
ETHEREUM_RPC_URL=https://eth.llamarpc.com
BASE_RPC_URL=https://mainnet.base.org

# Optional: Logging
LOG_LEVEL=INFO
LOG_FORMAT=json
```

### Database Setup

```bash
# Create database
createdb chainetl_dev

# Schema is created automatically on first run
```

### RPC Endpoints

**Free Public RPCs:**
- Ethereum: `https://eth.llamarpc.com`, `https://rpc.ankr.com/eth`
- Base L2: `https://mainnet.base.org`, `https://base.llamarpc.com`

**Paid Services:** Alchemy, Infura, QuickNode (recommended for production)

---

## FAQ

<details>
<summary><b>What blockchains are supported?</b></summary>
<br>
Currently Ethereum mainnet and Base L2. More chains (Polygon, Arbitrum, Optimism, Solana) are planned.
</details>

<details>
<summary><b>Do I need to run my own blockchain node?</b></summary>
<br>
No! ChainETL works with any RPC endpoint. Use free public RPCs or paid services like Alchemy/Infura.
</details>

<details>
<summary><b>Can I use ChainETL in production?</b></summary>
<br>
Yes! ChainETL includes production features: checkpoints, retry logic, reorg detection, comprehensive logging, and 89% test coverage.
</details>

<details>
<summary><b>How fast is syncing?</b></summary>
<br>
Depends on your RPC endpoint. Typically 50-100 blocks/sec for Ethereum, 100-200 blocks/sec for Base L2.
</details>

<details>
<summary><b>What happens if syncing is interrupted?</b></summary>
<br>
Use `--resume` to continue from the last checkpoint. ChainETL automatically saves progress after each batch.
</details>

<details>
<summary><b>Can I sync multiple chains simultaneously?</b></summary>
<br>
Yes! Each chain maintains independent checkpoints. Run separate sync commands in different terminals.
</details>

<details>
<summary><b>How do I add support for a new blockchain?</b></summary>
<br>
See <a href="CONTRIBUTING.md">CONTRIBUTING.md</a> for a guide. Most EVM-compatible chains can be added in <2 hours.
</details>

---

## Troubleshooting

**Database Connection Error**
```
Error: could not connect to server
```
→ Ensure PostgreSQL is running and `DATABASE_URL` is correct.

**RPC Rate Limits**
```
Error: Too many requests
```
→ Use a different RPC provider or run your own node.

**Checkpoint Not Found**
```
Checkpoint: None (no ethereum sync yet)
```
→ This is normal for first-time syncs. The checkpoint is created after the first successful sync.

**Need more help?**
- Check [examples/](examples/) for usage guides
- Review [docs/](docs/) for technical documentation
- Open an [issue](https://github.com/kofikwarba/chainetl/issues) on GitHub

---

## Contributing

We welcome contributions! 🎉

**Quick Start:**
1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make changes with tests
4. Ensure tests pass: `uv run pytest`
5. Ensure code quality: `uv run ruff check . && uv run mypy src/`
6. Commit: `git commit -m 'Add amazing feature'`
7. Push: `git push origin feature/amazing-feature`
8. Open a Pull Request

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines.

---

## Roadmap

### ✅ v0.1.0 (Current)

- Multi-chain support (Ethereum, Base L2)
- Blocks, transactions, logs, token transfers
- Resumable syncs with checkpoints
- Reorg detection
- Analytics infrastructure
- 89% test coverage
- Docker deployment

### 🚀 Upcoming

- **v0.2.0:** Additional chains (Polygon, Arbitrum, Optimism)
- **v0.3.0:** Cloud loaders (BigQuery, Snowflake, S3/Parquet)
- **v0.4.0:** Real-time streaming mode
- **v0.5.0:** dbt transformation layer
- **v1.0.0:** API server mode + Solana support

---

## Performance

- **Sync speed:** 50-100 blocks/sec (Ethereum), 100-200 blocks/sec (Base L2)
- **Memory usage:** <100MB for typical syncs
- **Database size:** ~1KB per block

**Optimization Tips:**
1. Use batch syncing: `--count 1000` is faster than 1 block at a time
2. Run your own node to eliminate RPC rate limits
3. Use connection pooling for PostgreSQL
4. Monitor RPC health and switch endpoints if needed

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         ChainETL Pipeline                       │
└─────────────────────────────────────────────────────────────────┘

┌──────────────┐         ┌──────────────────────────────────┐
│              │         │                                  │
│  Ethereum    │◄────────│  EthereumExtractor               │
│  RPC Node    │         │  - extract_block()               │
│              │         │  - extract_blocks()              │
└──────────────┘         │  - extract_latest_block_number() │
                         │                                  │
                         └──────────────┬───────────────────┘
                                        │
┌──────────────┐         ┌──────────────▼───────────────────┐
│              │         │                                  │
│  Base L2     │◄────────│  BaseL2Extractor                 │
│  RPC Node    │         │  - extract_block()               │
│              │         │  - extract_blocks()              │
└──────────────┘         │  - extract_latest_block_number() │
                         │                                  │
                         └──────────────┬───────────────────┘
                                        │
                         ┌──────────────▼───────────────────┐
                         │                                  │
                         │  Block Model (Pydantic)          │
                         │  - Validates RPC response        │
                         │  - Type-safe data structures     │
                         │                                  │
                         └──────────────┬───────────────────┘
                                        │
                         ┌──────────────▼───────────────────┐
                         │                                  │
                         │  PostgresLoader                  │
                         │  - load_block() / load_blocks()  │
                         │  - save_checkpoint()             │
                         │  - detect_reorg()                │
                         │                                  │
                         └──────────────┬───────────────────┘
                                        │
                         ┌──────────────▼───────────────────┐
                         │                                  │
                         │  PostgreSQL Database             │
                         │  ┌────────────────────────────┐  │
                         │  │  blocks                    │  │
                         │  │  transactions              │  │
                         │  │  logs                      │  │
                         │  │  token_transfers           │  │
                         │  │  checkpoints               │  │
                         │  └────────────────────────────┘  │
                         │                                  │
                         └──────────────────────────────────┘
```

---

## License

Apache 2.0 - See [LICENSE](LICENSE) for details.

---

## Acknowledgments

Built with:
- [Typer](https://typer.tiangolo.com/) - CLI framework
- [Pydantic](https://docs.pydantic.dev/) - Data validation
- [SQLAlchemy](https://www.sqlalchemy.org/) - Database operations
- [structlog](https://www.structlog.org/) - Structured logging

---

## Star History

If you find ChainETL useful, please consider starring the repository! ⭐

---

<div align="center">

**Built by [Kofi](https://github.com/kofikwarba)**

[Report Bug](https://github.com/kofikwarba/chainetl/issues) • [Request Feature](https://github.com/kofikwarba/chainetl/issues) • [Discussions](https://github.com/kofikwarba/chainetl/discussions)

</div>
