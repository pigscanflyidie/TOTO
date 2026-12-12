# Draw Desk

A Singapore TOTO desk, with a research database underneath it. The desk follows the published TOTO rules and can weight a board from the draw record. That weighting is a reading of the past, not a change in the odds.

## Phase 1 — TOTO database

`data/toto.sqlite` holds the checked draw record. Draws are stored separately for each published format:

| Format | In force | In the database |
| --- | --- | --- |
| 5/49 | 19 May 1986 – 31 May 1988 | 0 draws. No source file. |
| 6/42 | 1 June 1988 – 30 June 1997 | 0 draws. No source file. |
| 6/45 | 1 July 1997 – 6 October 2014 | 0 draws. No source file. |
| 6/49 | 7 October 2014 onward | 1,248 draws, 2995–4242, 9 Oct 2014 – 10 Dec 2026 |

The iCloud folder named TOTO is not available here. The 6/49 rows come from the public results archive. 4D is not imported. The June 1988 format change is published as a month, so that boundary uses 1 June.

```bash
python3 -m unittest research.tests.test_ingest
python3 -m research.build_db
python3 -m research.import_csv path/to/new-results.csv
npm install
npm run dev
```

A new CSV needs `draw,date,n1,n2,n3,n4,n5,n6,additional`. Invalid rows are reported and left out. They are not replaced with generated numbers.

## Models

Random Forest and XGBoost score each number from draws that came before it. Tree depth and the blend weight are chosen on a validation stretch. Draws 4013–4242 were held out of that choice.

On those 230 draws the ensemble averaged 0.717 matches. A uniform six averages 0.735. It does not beat random guessing. The main page has one Generate button. The sliders are under Advanced. The test figures are under Analytics.

```bash
python3 -m pip install -r research/requirements.txt
python3 -m research.train_models
```

Draw Desk does not sell tickets and is not Singapore Pools.
