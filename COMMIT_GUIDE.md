# Git Commit Guide - Poorna (Part 1)

## Role: Project Setup, Domain Models, Datasets & Documentation

### Files You Are Contributing:
- `README.md`
- `DesignDocument.md`
- `DecisionLog.md`
- Input datasets: `subscriber.csv`, `bill.csv`, `command.csv`, `window.txt`
- Domain models: `src/__init__.py`, `src/models/*` (`subscriber.py`, `bill.py`, `porting_request.py`, `command_line.py`, `command_type.py`, `request_state.py`, `rejection_reason.py`, `__init__.py`)

### Step-by-Step GitHub Workflow:
1. Initialize a new git repository in your project folder:
   ```bash
   git init
   git branch -M main
   ```

2. Add your GitHub remote repository:
   ```bash
   git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/<REPO_NAME>.git
   ```

3. Stage and commit your files:
   ```bash
   git add .
   git commit -m "feat(core): setup project structure, domain models, datasets, and documentation"
   ```

4. Push to GitHub:
   ```bash
   git push -u origin main
   ```

5. Invite Collaborators on GitHub:
   - Go to your repository on GitHub: **Settings** -> **Collaborators** -> **Add people**
   - Search for **Riya** and **Neetish** by their GitHub username or email address and send the invitations.
