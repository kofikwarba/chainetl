-- ChainETL Example Analytics Queries
-- =====================================
-- This file contains example SQL queries for analyzing blockchain data
-- extracted by ChainETL. These queries demonstrate common patterns for
-- blockchain analytics, DeFi analysis, and on-chain research.

-- Setup: Make sure you've initialized analytics infrastructure
-- Run: chainetl init-analytics


-- =============================================================================
-- 1. TOP GAS SPENDERS (Last 1000 Blocks)
-- =============================================================================
-- Purpose: Identify addresses spending the most on gas fees
-- Use case: MEV bot detection, whale tracking, network activity analysis

SELECT
    from_address,
    COUNT(*) as tx_count,
    wei_to_eth(SUM(gas * COALESCE(gas_price, max_fee_per_gas))) as total_gas_spent_eth,
    wei_to_gwei(AVG(COALESCE(gas_price, max_fee_per_gas))) as avg_gas_price_gwei
FROM transactions
WHERE block_number > (SELECT MAX(number) - 1000 FROM blocks)
GROUP BY from_address
ORDER BY total_gas_spent_eth DESC
LIMIT 10;


-- =============================================================================
-- 2. DAILY TOKEN TRANSFER VOLUME
-- =============================================================================
-- Purpose: Calculate daily transfer volume for specific tokens
-- Use case: Token analytics dashboards, liquidity tracking

SELECT
    DATE(to_timestamp(b.timestamp)) as date,
    tt.token_symbol,
    COUNT(*) as transfer_count,
    SUM(tt.value::NUMERIC) as total_volume,
    COUNT(DISTINCT tt.from_address) as unique_senders,
    COUNT(DISTINCT tt.to_address) as unique_receivers
FROM token_transfers tt
JOIN blocks b ON tt.block_number = b.number
WHERE tt.token_standard = 'ERC-20'
    AND to_timestamp(b.timestamp) > NOW() - INTERVAL '30 days'
GROUP BY DATE(to_timestamp(b.timestamp)), tt.token_symbol
ORDER BY date DESC, total_volume DESC;


-- =============================================================================
-- 3. MOST ACTIVE SMART CONTRACTS
-- =============================================================================
-- Purpose: Find contracts with highest event emission volume
-- Use case: DeFi protocol analytics, contract monitoring

SELECT
    address as contract_address,
    COUNT(*) as log_count,
    COUNT(DISTINCT transaction_hash) as unique_transactions,
    COUNT(DISTINCT block_number) as blocks_active
FROM logs
WHERE block_number > (SELECT MAX(number) - 10000 FROM blocks)
GROUP BY address
ORDER BY log_count DESC
LIMIT 20;


-- =============================================================================
-- 4. WHALE TRANSACTIONS (> 100 ETH)
-- =============================================================================
-- Purpose: Track large value transfers
-- Use case: Market analysis, whale watching, OTC desk monitoring

SELECT
    t.hash,
    t.from_address,
    t.to_address,
    wei_to_eth(t.value) as value_eth,
    to_timestamp(b.timestamp) as timestamp
FROM transactions t
JOIN blocks b ON t.block_number = b.number
WHERE wei_to_eth(t.value) > 100
ORDER BY t.value DESC
LIMIT 100;


-- =============================================================================
-- 5. HOURLY GAS PRICE TRENDS
-- =============================================================================
-- Purpose: Analyze gas price patterns by hour of day
-- Use case: Transaction timing optimization, cost forecasting

SELECT
    EXTRACT(HOUR FROM to_timestamp(b.timestamp)) as hour_of_day,
    wei_to_gwei(AVG(COALESCE(t.gas_price, t.max_fee_per_gas))) as avg_gas_price_gwei,
    wei_to_gwei(MIN(COALESCE(t.gas_price, t.max_fee_per_gas))) as min_gas_price_gwei,
    wei_to_gwei(MAX(COALESCE(t.gas_price, t.max_fee_per_gas))) as max_gas_price_gwei,
    COUNT(*) as tx_count
FROM transactions t
JOIN blocks b ON t.block_number = b.number
WHERE to_timestamp(b.timestamp) > NOW() - INTERVAL '7 days'
GROUP BY EXTRACT(HOUR FROM to_timestamp(b.timestamp))
ORDER BY hour_of_day;


-- =============================================================================
-- 6. TOKEN HOLDER ACTIVITY ANALYSIS
-- =============================================================================
-- Purpose: Track specific address's token sending/receiving patterns
-- Use case: Wallet analytics, airdrop eligibility, holder behavior

-- Replace '0x...' with the address you want to analyze
WITH holder_activity AS (
    SELECT
        token_address,
        token_symbol,
        COUNT(*) FILTER (WHERE from_address = '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb') as sends,
        COUNT(*) FILTER (WHERE to_address = '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb') as receives,
        SUM(value::NUMERIC) FILTER (WHERE from_address = '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb') as total_sent,
        SUM(value::NUMERIC) FILTER (WHERE to_address = '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb') as total_received
    FROM token_transfers
    WHERE from_address = '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb'
        OR to_address = '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb'
    GROUP BY token_address, token_symbol
)
SELECT
    token_symbol,
    sends,
    receives,
    total_received - total_sent as net_balance
FROM holder_activity
ORDER BY (sends + receives) DESC;


-- =============================================================================
-- 7. CONTRACT DEPLOYMENT TRACKING
-- =============================================================================
-- Purpose: Find newly deployed contracts
-- Use case: New project discovery, smart contract monitoring

SELECT
    t.hash as deployment_tx,
    t.from_address as deployer,
    t.block_number,
    to_timestamp(b.timestamp) as deployed_at,
    LENGTH(t.input) / 2 as bytecode_size_bytes
FROM transactions t
JOIN blocks b ON t.block_number = b.number
WHERE t.to_address IS NULL  -- Contract creation transactions
    AND to_timestamp(b.timestamp) > NOW() - INTERVAL '7 days'
ORDER BY t.block_number DESC
LIMIT 50;


-- =============================================================================
-- 8. ERC-20 VS ERC-721 TRANSFER DISTRIBUTION
-- =============================================================================
-- Purpose: Analyze fungible vs non-fungible token activity
-- Use case: Market trend analysis, NFT vs token comparison

SELECT
    token_standard,
    COUNT(*) as transfer_count,
    COUNT(DISTINCT token_address) as unique_tokens,
    COUNT(DISTINCT from_address) as unique_senders,
    COUNT(DISTINCT to_address) as unique_receivers
FROM token_transfers
WHERE block_number > (SELECT MAX(number) - 10000 FROM blocks)
GROUP BY token_standard
ORDER BY transfer_count DESC;


-- =============================================================================
-- 9. TRANSACTION TYPE DISTRIBUTION
-- =============================================================================
-- Purpose: Compare legacy vs EIP-1559 transaction adoption
-- Use case: Network upgrade monitoring, gas mechanism analysis

SELECT
    CASE
        WHEN transaction_type = 0 THEN 'Legacy'
        WHEN transaction_type = 2 THEN 'EIP-1559'
        ELSE 'Other'
    END as tx_type,
    COUNT(*) as count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) as percentage,
    wei_to_gwei(AVG(COALESCE(gas_price, max_fee_per_gas))) as avg_gas_price_gwei
FROM transactions
WHERE block_number > (SELECT MAX(number) - 10000 FROM blocks)
GROUP BY transaction_type
ORDER BY count DESC;


-- =============================================================================
-- 10. TOP TOKEN TRANSFER PAIRS (Trading Activity)
-- =============================================================================
-- Purpose: Identify most common token transfer patterns
-- Use case: DEX activity analysis, liquidity pool monitoring

SELECT
    tt.token_symbol,
    tt.from_address,
    tt.to_address,
    COUNT(*) as transfer_count,
    SUM(tt.value::NUMERIC) as total_volume
FROM token_transfers tt
WHERE block_number > (SELECT MAX(number) - 10000 FROM blocks)
    AND token_standard = 'ERC-20'
GROUP BY tt.token_symbol, tt.from_address, tt.to_address
HAVING COUNT(*) > 5  -- Filter for repeated transfers
ORDER BY transfer_count DESC
LIMIT 50;


-- =============================================================================
-- 11. DAILY NETWORK ACTIVITY OVERVIEW
-- =============================================================================
-- Purpose: Comprehensive daily network metrics
-- Use case: Dashboard KPIs, network health monitoring

SELECT
    DATE(to_timestamp(b.timestamp)) as date,
    COUNT(DISTINCT b.number) as blocks,
    COUNT(DISTINCT t.hash) as transactions,
    COUNT(DISTINCT l.transaction_hash) as transactions_with_logs,
    COUNT(DISTINCT tt.transaction_hash) as transactions_with_token_transfers,
    wei_to_eth(SUM(t.value)) as total_eth_transferred,
    wei_to_gwei(AVG(COALESCE(t.gas_price, t.max_fee_per_gas))) as avg_gas_price_gwei
FROM blocks b
LEFT JOIN transactions t ON b.number = t.block_number
LEFT JOIN logs l ON t.hash = l.transaction_hash
LEFT JOIN token_transfers tt ON t.hash = tt.transaction_hash
WHERE to_timestamp(b.timestamp) > NOW() - INTERVAL '30 days'
GROUP BY DATE(to_timestamp(b.timestamp))
ORDER BY date DESC;


-- =============================================================================
-- 12. GAS PRICE PERCENTILES (Last 1000 Blocks)
-- =============================================================================
-- Purpose: Calculate gas price distribution for transaction timing
-- Use case: Optimal gas price selection, mempool analysis

SELECT
    wei_to_gwei(MIN(COALESCE(gas_price, max_fee_per_gas))) as min_gwei,
    wei_to_gwei(PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY COALESCE(gas_price, max_fee_per_gas))) as p25_gwei,
    wei_to_gwei(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY COALESCE(gas_price, max_fee_per_gas))) as median_gwei,
    wei_to_gwei(PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY COALESCE(gas_price, max_fee_per_gas))) as p75_gwei,
    wei_to_gwei(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY COALESCE(gas_price, max_fee_per_gas))) as p90_gwei,
    wei_to_gwei(MAX(COALESCE(gas_price, max_fee_per_gas))) as max_gwei
FROM transactions
WHERE block_number > (SELECT MAX(number) - 1000 FROM blocks);


-- =============================================================================
-- 13. TOKEN CONCENTRATION ANALYSIS
-- =============================================================================
-- Purpose: Find tokens with highest transfer activity
-- Use case: Trending token discovery, volume leaders

SELECT
    token_address,
    token_symbol,
    COUNT(*) as transfer_count,
    COUNT(DISTINCT from_address) as unique_senders,
    COUNT(DISTINCT to_address) as unique_receivers,
    ROUND(100.0 * COUNT(DISTINCT to_address) / NULLIF(COUNT(DISTINCT from_address), 0), 2) as receiver_sender_ratio
FROM token_transfers
WHERE block_number > (SELECT MAX(number) - 10000 FROM blocks)
    AND token_standard = 'ERC-20'
GROUP BY token_address, token_symbol
HAVING COUNT(*) > 10
ORDER BY transfer_count DESC
LIMIT 20;


-- =============================================================================
-- 14. BLOCKS WITH HIGHEST TRANSACTION COUNT
-- =============================================================================
-- Purpose: Identify blocks with unusual activity
-- Use case: Network congestion analysis, MEV activity detection

SELECT
    b.number,
    b.hash,
    to_timestamp(b.timestamp) as timestamp,
    COUNT(t.hash) as tx_count,
    wei_to_gwei(AVG(COALESCE(t.gas_price, t.max_fee_per_gas))) as avg_gas_price_gwei,
    SUM(t.gas) as total_gas_used
FROM blocks b
LEFT JOIN transactions t ON b.number = t.block_number
WHERE b.number > (SELECT MAX(number) - 10000 FROM blocks)
GROUP BY b.number, b.hash, b.timestamp
ORDER BY tx_count DESC
LIMIT 20;


-- =============================================================================
-- 15. USING MATERIALIZED VIEWS (Fast Pre-Aggregated Queries)
-- =============================================================================
-- Note: These views are refreshed periodically for performance

-- View 1: Daily transaction statistics
SELECT * FROM daily_transaction_stats
ORDER BY date DESC
LIMIT 30;

-- View 2: Top trending tokens (24h)
SELECT * FROM token_transfer_volume_24h
ORDER BY transfer_count DESC
LIMIT 20;

-- View 3: Biggest gas spenders
SELECT * FROM top_gas_consumers
LIMIT 20;

-- View 4: Most active contracts (24h)
SELECT * FROM active_contracts_24h
ORDER BY log_count DESC
LIMIT 20;


-- =============================================================================
-- NOTES
-- =============================================================================
--
-- 1. Refresh materialized views regularly for up-to-date analytics:
--    chainetl refresh-analytics
--
-- 2. Helper functions available:
--    - wei_to_eth(wei) - Convert wei to ETH
--    - wei_to_gwei(wei) - Convert wei to gwei
--    - calculate_gas_cost(gas_used, gas_price) - Total gas cost in ETH
--    - format_address(address) - Normalize address format
--    - decode_address_from_topic(topic) - Extract address from indexed topic
--
-- 3. For optimal performance on large datasets:
--    - Use block_number ranges in WHERE clauses
--    - Filter on indexed columns (addresses, timestamps)
--    - Consider using materialized views for repeated queries
--
-- 4. Time-based filtering:
--    - Use to_timestamp(blocks.timestamp) for date/time operations
--    - Timestamps are stored as Unix epoch (seconds since 1970-01-01)
--
-- =============================================================================
