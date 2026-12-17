# Comprehensive Homework: 11-django-web-frameworks

[Back to Chapter](../README.md) | [Back to Book Index](../../../README.md)

## Bookstore checkpoint

Use the [guided project](../../../start.md). Compare the query count for ten books before and after joining authors. Assert that adding another book does not add a query.

## Django: N+1 Optimizer

Simulate solving the N+1 problem by bulk fetching foreign keys in memory.
**Implement in** [`hw_django.py`](hw_django.py)

## Agnostic: Middleware Chain

Implement a simple web middleware chain (Pipeline pattern).
**Implement in** [`hw_framework.py`](hw_framework.py)
