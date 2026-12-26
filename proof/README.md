# Proof of execution

Unedited PowerShell screenshots from a run on Windows with Python 3.14.10, 26 December 2026.

| Screenshot | What it shows |
|---|---|
| [01-python-version-and-files.png](01-python-version-and-files.png) | Python 3.14.10 and the project files |
| [02-output-hashes-before.png](02-output-hashes-before.png) | SHA-256 of the shipped outputs, before running |
| [03-validation.png](03-validation.png) | `validate.py`: 6/6 cases, 14/14 unit tests, exit code 0 |
| [04-output-hashes-after.png](04-output-hashes-after.png) | Same seven hashes after the outputs were regenerated |
| [05-unit-tests.png](05-unit-tests.png) | 14 unit tests, all ok |
| [06-query-access.png](06-query-access.png) | Access question returns the Access excerpt |
| [07-query-billing.png](07-query-billing.png) | Billing question returns the Billing excerpt |
| [08-query-privacy.png](08-query-privacy.png) | Privacy question: status `restricted` |
| [09-query-out-of-scope.png](09-query-out-of-scope.png) | Unrelated question: status `no_match` |
| [10-invalid-input.png](10-invalid-input.png) | Empty query, `top_k` 0 and missing file are rejected |
| [11-known-limitations.png](11-known-limitations.png) | Two known failures: a missed paraphrase and a wrong match |
| [12-results-and-input-hash.png](12-results-and-input-hash.png) | Result files and the input SHA-256 |
