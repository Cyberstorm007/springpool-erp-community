# Contributing to SpringPool ERP Community

Add receipt reference IDs with duplicate rejection and tests for retrying the same receipt.

Start with a small synthetic input and the expected output. In a branch from main, write a failing unittest, make the change, then run `python3 -m unittest -v` and `python3 erp.py demo`. Update the example and report together if behavior changes.

Describe the old and new results in your pull request. Keep the offline example dependency-free. Never upload real records, local databases, access keys or raw service logs. Use fictional data in issue reports.
