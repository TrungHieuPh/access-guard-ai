"""PostgreSQL implementations of the storage contracts in app/services/repositories/__init__.py.

Every method runs in its own short transaction, as each in-memory method is atomic on its own.
"""
