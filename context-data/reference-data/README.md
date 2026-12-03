# Reference data (synthetic, from the GAIK hackathon UC10 dataset)

| File | Used by |
|---|---|
| `routing_list.csv` | Categories, responsible teams and what each covers. Builds the GAIK extraction options, the classifier labels and the team lookup (`solution/uc10/reference.py`). Edit this file to change routing; no code change needed. |
| `customer_list.csv` | Local customer matching by sender email, account number or name (`solution/uc10/customers.py`). Never sent to the model. |
| `routing_rules.md` | Business rules R1–R7, implemented as code in `solution/uc10/rules.py`. |
