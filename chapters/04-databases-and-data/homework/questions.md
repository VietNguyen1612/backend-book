# Comprehensive Homework: 04-databases-and-data

[Back to Chapter](../README.md) | [Back to Book Index](../../../README.md)

## Bookstore checkpoint

Use the [guided project](../../../start.md). Try two simultaneous withdrawals of 80 from 100. Assert one rejection, no negative balance and an unchanged total across accounts.

## Relational DBs: Query Builder

Implement a programmatic SQL query builder to avoid SQL injection.
**Implement in** [`hw_sql.py`](hw_sql.py)

## NoSQL: Key-Value Store

Implement a thread-safe in-memory key-value store with TTL expiration (like a mini-Redis).
**Implement in** [`hw_nosql.py`](hw_nosql.py)

## Data Mgmt: Migration Runner

Write a script that reads a list of 'migration' files and executes them in sequential order while tracking applied migrations in a mock DB.
**Implement in** [`hw_migrations.py`](hw_migrations.py)
