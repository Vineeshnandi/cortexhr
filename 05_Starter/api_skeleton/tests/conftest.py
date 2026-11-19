import os

# A throwaway key for tests only. It is not a secret, and it keeps the tests independent of the real key.
os.environ.setdefault("CORTEXHR_API_KEY", "test-key-not-a-secret")
