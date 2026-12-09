# Git Commit Guide - Neetish (Part 3)

## Role: Scheduler, Statistics Reporter, Engine CLI & Automated Tests

### Files You Are Contributing:
- `src/services/window_scheduler.py` (BR-12, BR-16, BR-17 Window calculation & capacity overflow)
- `src/services/statistics_reporter.py` (BR-18 Port charges Rs 6.46 & metrics)
- `src/services/timeline_printer.py` (Audit trail & transition timeline)
- `src/porting_engine.py` (Clearing house orchestration engine CLI)
- `src/tests/__init__.py` & `src/tests/test_mnp.py` (Automated unit test suite)

### Step-by-Step GitHub Workflow:
1. Accept the collaborator invitation sent by Poorna on GitHub.

2. Clone the repository (or pull latest changes if already cloned):
   ```bash
   git clone https://github.com/<POORNA_GITHUB_USERNAME>/<REPO_NAME>.git
   cd <REPO_NAME>
   git pull origin main
   ```

3. Create a feature branch:
   ```bash
   git checkout -b feat/engine-scheduler-tests
   ```

4. Copy the `src/` directory from this zip into your cloned repository root.
   (This copies your scheduler, reporter, printer, main CLI engine, and tests).

5. Run unit tests and the engine to verify everything passes:
   ```bash
   python -m unittest discover -s src
   python src/porting_engine.py subscriber.csv bill.csv command.csv window.txt
   ```

6. Stage and commit your files:
   ```bash
   git add src/
   git commit -m "feat(engine): add window scheduler, statistics reporter, timeline printer, main CLI engine, and test suite"
   ```

7. Push your branch to GitHub:
   ```bash
   git push -u origin feat/engine-scheduler-tests
   ```

8. Open a Pull Request on GitHub from `feat/engine-scheduler-tests` into `main`, and merge it.
   *This ensures you appear as an official contributor with commit history on GitHub!*
