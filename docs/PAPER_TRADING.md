# PAPER trading lifecycle

This module is a pure domain layer. It does not connect to Shoonya, send orders, or claim to persist positions. A future application service must commit the order, fill, position, mark and exit events to PostgreSQL in one transaction and use a unique idempotency key before exposing this engine to the dashboard.

The simulated fill price must be sourced from a verified live quote. No synthetic market prices are generated. A buy-option position uses point-based stop and target levels; realized P&L is (exit - entry) x quantity. Fees, taxes, slippage and partial fills are not yet modeled.

LIVE mode is intentionally not supported.
