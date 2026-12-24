# Sales Insights Agent

[Polski](README.md) | **English**

A Copilot Studio agent you can ask about a lab's sales and get an actual number back. Plus a Power Automate flow that loads new data every month on its own.

![demo](docs/demo.gif)

## How it works

1. You drop a monthly orders file into a SharePoint folder.
2. The flow checks it. If there are errors, it rejects the whole file and emails a list of the bad rows. If it's fine, it appends the data to the main Excel file.
3. The agent computes answers in Python on the full data, so it doesn't guess.
4. The agent also has a tool to check the import status, so you can ask "is November in yet?".

The data is made up, generated in Python.

## Results

I wrote 25 questions, computed the correct answers in pandas and compared them with what the agent said.

- First run: 23/25.
- I fixed two things: the agent was reading an outdated date range, and it rounded percentages twice.
- Then I ran the full test again and got 25/25, with zero made-up numbers.

The automatic graders in Copilot Studio gave 96%. I checked the two "failures" by hand and neither was a real error. In one the agent translated the region names, and in the other it correctly refused to answer about the future.

I hid 3 trends in the data (a client that stops ordering, a lab getting slower, and an industry with good margin that isn't growing). The agent found all of them.

## What went wrong along the way

- The first version of the agent made up numbers. Only the code interpreter fixed that.
- The flow kept failing on moving the file, because SharePoint held a lock on it. The built-in retry doesn't catch that, so I built my own loop that waits a minute.
- Running the Excel script didn't work because I typed the file path instead of picking the file from the list (the action needs the file ID).

## Limitations

- The agent answers in English, even though its instructions say Polish.
- Excel as a database is fine for a demo. At a bigger scale I'd use SQL or Dataverse.

## What's in the repo

- `generate_data.py`, `new_month.py` - generate the data and further months (`--errors` gives a file with errors for testing)
- `office_scripts/appendOrders.ts` - script that appends data to Excel without duplicates
- `agent_instructions.txt`, `kpi_definitions.txt` - instructions and definitions for the agent
- `answers.py` - computes the correct answers for the tests
- `eval_results_v3.csv` - test results question by question
- `data/` - generated data

## Running the data part

```
pip install pandas numpy openpyxl
python generate_data.py
python new_month.py 2026-11
python answers.py --with-incoming
```

The agent and the flow need to be set up in Copilot Studio and Power Automate. Everything they need is in the files above.
