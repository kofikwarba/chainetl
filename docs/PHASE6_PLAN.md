# Phase 6: Analytics & Query Optimization - Plan

## Goal
Make ChainETL data analytics-ready by optimizing database schema and providing useful query patterns for blockchain data analysis.

---

## 1. Additional Indexes Needed

### Blocks Table
- [x] `idx_blocks_timestamp` - Index on timestamp for time-range queries (hourly/daily aggregations)

### Transactions Table
- [x] `idx_transactions_value` - Index on value for high-value transaction queries
- [x] `idx_transactions_type` - Index on transaction_type for filtering by tx type (legacy vs EIP-1559)
- [x] `idx_transactions_timestamp` - Composite index on (block_number, timestamp) for time-series analysis

### Logs Table
- [x] `idx_logs_topics` - GIN index on topics for efficient event filtering
- [x] `idx_logs_address_block` - Composite index on (address, block_number) for contract activity over time

### Token Transfers Table
- [x] `idx_token_transfers_token_block` - Composite index on (token_address, block_number) for token history
- [x] `idx_token_transfers_from_to` - Composite index on (from_address, to_address) for transfer patterns
- [x] `idx_token_transfers_value` - Index on value for large transfer detection

### Performance Rationale
- **Time-based queries**: Enable efficient dashboard aggregations
- **Address tracking**: Fast wallet portfolio analysis
- **Token analytics**: Quick token holder and volume queries
- **Event filtering**: Rapid smart contract event searches

---

## 2. Materialized Views

### View 1: daily_transaction_stats
**Purpose:** Daily aggregated transaction metrics for dashboards
**Columns:**
- date (DATE)
- transaction_count (BIGINT)
- total_value_eth (NUMERIC)
- avg_gas_price_gwei (NUMERIC)
- unique_senders (BIGINT)
- unique_receivers (BIGINT)
**Refresh frequency:** Daily (can be triggered manually via CLI)

### View 2: token_transfer_volume_24h
**Purpose:** 24-hour token transfer volume for trending tokens
**Columns:**
- token_address (STRING)
- token_symbol (STRING)
- transfer_count (BIGINT)
- total_volume (NUMERIC)
- unique_senders (BIGINT)
- unique_receivers (BIGINT)
- last_updated (TIMESTAMP)
**Refresh frequency:** Hourly

### View 3: top_gas_consumers
**Purpose:** Identify highest gas-spending addresses and contracts
**Columns:**
- address (STRING)
- total_transactions (BIGINT)
- total_gas_used (BIGINT)
- total_gas_cost_eth (NUMERIC)
- avg_gas_price_gwei (NUMERIC)
**Refresh frequency:** Daily

### View 4: active_contracts_24h
**Purpose:** Most active smart contracts by event/transaction count
**Columns:**
- contract_address (STRING)
- transaction_count (BIGINT)
- log_count (BIGINT)
- unique_callers (BIGINT)
- last_activity (TIMESTAMP)
**Refresh frequency:** Hourly

---

## 3. SQL Helper Functions

### Function 1: wei_to_eth(wei NUMERIC)
**Purpose:** Convert wei amounts to ETH with proper decimal precision
**Input:** wei (NUMERIC) - Amount in wei
**Output:** NUMERIC - Amount in ETH (18 decimal places)

### Function 2: wei_to_gwei(wei NUMERIC)
**Purpose:** Convert wei to gwei for gas price readability
**Input:** wei (NUMERIC) - Amount in wei
**Output:** NUMERIC - Amount in gwei (9 decimal places)

### Function 3: calculate_gas_cost(gas_used BIGINT, gas_price BIGINT)
**Purpose:** Calculate total gas cost in ETH
**Input:** gas_used (BIGINT), gas_price (BIGINT)
**Output:** NUMERIC - Gas cost in ETH

### Function 4: format_address(address TEXT)
**Purpose:** Ensure consistent address formatting (lowercase, 0x prefix)
**Input:** address (TEXT)
**Output:** TEXT - Formatted address

### Function 5: decode_transfer_topic(topic TEXT)
**Purpose:** Extract address from indexed topic (remove padding)
**Input:** topic (TEXT) - 32-byte hex topic
**Output:** TEXT - 20-byte address

---

## 4. Example Analytics Queries

### 1. Top 10 Gas Spenders (Last 1000 Blocks)
**Purpose:** Identify addresses spending most on gas fees
**Tables used:** transactions, blocks
**Use case:** MEV analysis, whale tracking

### 2. Daily Token Transfer Volume
**Purpose:** Calculate daily transfer volume for specific tokens
**Tables used:** token_transfers, blocks
**Use case:** Token analytics dashboards, liquidity tracking

### 3. Most Active Smart Contracts
**Purpose:** Find contracts with highest transaction/event volume
**Tables used:** logs, transactions
**Use case:** DeFi protocol analytics, contract monitoring

### 4. Whale Transactions (>100 ETH)
**Purpose:** Track large value transfers
**Tables used:** transactions
**Use case:** Market analysis, whale watching

### 5. Hourly Gas Price Trends
**Purpose:** Analyze gas price patterns by hour of day
**Tables used:** transactions, blocks
**Use case:** Transaction timing optimization

### 6. Token Holder Activity
**Purpose:** Track token holder sending/receiving patterns
**Tables used:** token_transfers
**Use case:** Token holder analysis, airdrop eligibility

### 7. Contract Deployment Tracking
**Purpose:** Find newly deployed contracts
**Tables used:** transactions (where to_address IS NULL)
**Use case:** New project discovery, smart contract monitoring

### 8. ERC-20 vs ERC-721 Transfer Distribution
**Purpose:** Analyze fungible vs non-fungible token activity
**Tables used:** token_transfers
**Use case:** Market trend analysis

### 9. Failed Transaction Analysis
**Purpose:** Track transaction failure rates (requires receipt status - future)
**Tables used:** transactions
**Use case:** Network health monitoring

### 10. Cross-contract Interaction Patterns
**Purpose:** Map contract call relationships
**Tables used:** logs, transactions
**Use case:** Protocol dependency analysis, DeFi composability research

---

## Implementation Checklist

- [ ] Create `src/chainetl/loaders/analytics.py`
- [ ] Add `AnalyticsLoader` class with methods:
  - [ ] `create_indexes()` - Add all performance indexes
  - [ ] `create_views()` - Create materialized views
  - [ ] `create_functions()` - Add SQL helper functions
  - [ ] `refresh_views()` - Refresh all materialized views
- [ ] Create `examples/queries.sql` with 10+ example queries
- [ ] Add `chainetl init-analytics` CLI command
- [ ] Add `chainetl refresh-analytics` CLI command
- [ ] Write comprehensive tests in `tests/test_analytics.py`
- [ ] Update README with Phase 6 documentation
- [ ] Update CHECKLIST.md with Phase 6 status

---

## Estimated Time: 4-5 hours

## Priority: High
Analytics capabilities are essential for making extracted data useful.

## Dependencies:
- Phase 5 (Transaction & Log Extraction) ✅ Complete
