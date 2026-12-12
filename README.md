# Draw Desk

A Singapore TOTO desk, with a research database underneath it. The desk follows the published TOTO rules. The main page asks the trained models for six numbers. That is a ranking of past draws, not a change in the odds.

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
python3 -m unittest research.tests.test_ingest research.tests.test_features research.tests.test_report
python3 -m research.build_db
python3 -m research.import_csv path/to/new-results.csv
npm install
npm run dev
```

A new CSV needs `draw,date,n1,n2,n3,n4,n5,n6,additional`. Invalid rows are reported and left out. They are not replaced with generated numbers.

## Models

Random Forest and XGBoost score each number from draws that came before it. Tree depth and the blend weight are chosen on a validation stretch. Draws 4013–4242 were held out of that choice.

On those 230 draws the ensemble averaged 0.717 matches. A uniform six averages 0.735. It does not beat random guessing, so Generate shuffles six numbers uniformly. The sliders are under Advanced. Analytics holds the test figures and the later checks: of eight pre-specified pattern tests, only a 2-draw spectral peak for number 33 remained after correction, and it was not turned into a ticket. Those 230 draws were not used to tune anything in that round. Ten later models, from a Beta-Binomial and a hidden Markov model through an L2 logistic and a frozen ensemble, were screened on the earlier validation window. None beat a uniform six after correction for the ten comparisons, so they were not given the reserved draws and they are not the default. A later search tuned only the hidden Markov model, the change-point model, and their ensemble, using log loss chosen before the search. Every configuration was rejected on walk-forward data before that screening window was scored again. Generate stays able to shuffle uniformly, and that shuffle is the validated baseline. The same button can instead return one experimental six from the original or optimised Hidden Markov, change-point, or ensemble model. Those sixes are the trained rankings. Hidden Markov has the highest screening match rate among them, and that is not a proven advantage.

```bash
python3 -m pip install -r research/requirements.txt
python3 -m research.train_models
```

## Single-file record

`toto-record.html` is the same draw list in one page you can open in a browser. On `main` that page is still `index.html` until this branch is merged, because `index.html` here is the app shell.

https://htmlpreview.github.io/?https://github.com/pigscanflyidie/TOTO/blob/main/index.html

The full desk is at https://draw-desk.apps.grok.bot

Draw Desk does not sell tickets and is not Singapore Pools.
