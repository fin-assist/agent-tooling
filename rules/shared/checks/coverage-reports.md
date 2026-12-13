### Coverage reports (FIN-243)

`make cover-unit`, `make cover-integration` and `make cover-api` collect fresh `*.out` and `*.jsonl` files and enforce
their respective threshold. `make cover` runs all three gates. `make cover-combined` uses the tool's built-in comma
profile union. CI saves profiles, execution JSON, native breakdowns and reports as artifacts and publishes a run
summary. There is no PR-writing token or custom coverage parser/calculator. Run script regressions with
`python3 -m unittest discover -s scripts -p 'test_*.py'`.
