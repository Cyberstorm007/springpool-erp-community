# SpringPool ERP Community

A local command-line register for customer notes, stock, invoice balances, attendance and daily work logs. Built for a single trusted operator.

[![Tests](https://github.com/Cyberstorm007/springpool-erp-community/actions/workflows/tests.yml/badge.svg)](https://github.com/Cyberstorm007/springpool-erp-community/actions/workflows/tests.yml)

## Run the offline example

Use Python 3.11 or newer. All dependencies are in the standard library. Download and extract the source or use Git.

```sh
git clone https://github.com/Cyberstorm007/springpool-erp-community.git
cd springpool-erp-community
python3 erp.py demo
python3 -m unittest -v
```

Compare the output with [report.json](report.json). Run `python3 erp.py --help` for all commands.

## Try a persistent register

The demo uses memory. It leaves seven boxes and a balance of 27,500 paise. To create a separate local database, run the following once from the project folder.

```sh
printf '%s\n' '{"op":"customer","id":"C1","name":"Example Store"}' | python3 erp.py record
printf '%s\n' '{"op":"receive","sku":"BOX","qty":10}' | python3 erp.py record
printf '%s\n' '{"op":"invoice","ref":"I1","customer":"C1","time":"2026-01-01T09:00Z","lines":[{"sku":"BOX","qty":3,"unit_paise":12500}]}' | python3 erp.py record
python3 erp.py invoice I1
python3 erp.py report
```

Each record takes **one** JSON object on stdin. See [example.json](example.json) for all seven operations. Use `--db filename.db` before the command to change the database. Amounts are integer INR paise. Give each invoice a distinct reference and use each SKU once per invoice. All lines commit together or roll back. Payments are local bookkeeping entries only. Receipts and payments are additive, so avoid replaying them.

Enter shifts chronologically with timezone offsets. Closing a shift requires a work note. Timestamps normalize to UTC. Reports contain every local record.

## Scope

This educational edition does not connect to any company system. It has no access controls, encryption layer, tax calculation, statutory invoicing, payroll, or bank integration. Use fictional records and keep the database private. It is unsuitable for shared production use.

## Development

Add receipt reference IDs with duplicate rejection and tests for retrying the same receipt. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Released under the [MIT license](LICENSE).


## Safe retries

Include a distinct request_id on every transaction you may retry. For example, submit `{"op":"receive","request_id":"delivery-41","sku":"BOX","qty":10}` twice through record. The second returns recorded=false without adding any units. Different data with the same ID is rejected. Failed transactions leave no reserved ID. Events without an ID retain the original additive behavior. The local database stores the full payload for each ID, so protect it like the register itself.
