# GitHub workflow for a team of two

Nothing in this document has been done for you: the repository, the collaborator invitation and the issues must be created from your own GitHub accounts.

## 1. Create the repository (Amal)

1. GitHub > New repository > name `demandpilot-ai`, Private (or Public), **do not** add a README/.gitignore (they already exist).
2. In the project folder:
   ```powershell
   git init -b main
   git add .
   git commit -m "chore: initial project structure"
   git remote add origin https://github.com/Amaligoulalen/demandpilot-ai.git
   git push -u origin main
   ```
   (Check that `.env` and `data/raw/*` are not staged: `git status`.)

## 2. Invite your teammate

Repository > Settings > Collaborators > Add people > `Siham-Bouharfe` (role: Write). She accepts the e-mail invitation, then `git clone`.

## 3. Protect `main`

Settings > Branches > Add branch protection rule for `main`: *Require a pull request before merging* (1 approval),
*Require status checks to pass* (select the **Tests / pytest** check after the first CI run), *Do not allow bypassing*.
(On private repositories of a free personal account, protection rules may be limited; in that case agree to follow the same rules manually.)

## 4. Daily routine

```powershell
git switch main; git pull
git switch -c feature/forecasting
# work, then
git add -A; git commit -m "feat(forecasting): add seasonal average model"
git push -u origin feature/forecasting
```
Open the pull request on GitHub, tick the checklist, request your teammate's review, squash and merge, delete the branch.
Commit messages: `feat:`, `fix:`, `docs:`, `test:`, `chore:`.

## 5. Proposed issues (create them manually)

Create labels `week-1` ... `week-4`, then one issue per task of [semaine1/4-pipeline.md](semaine1/4-pipeline.md) with the proposed assignee.
Assignees below are **proposals**: GitHub only accepts an assignee who is a collaborator with access, so create the issues after the invitation is accepted.

Suggested branches by owner: Amal `feature/forecasting`, `feature/agent`, `docs/week1`; Siham `feature/data-pipeline`, `feature/api`, `feature/dashboard`.

Create an issue from the website (New issue > title, description = completion criterion, Assignees, Labels), or with the GitHub CLI once installed and authenticated (`gh auth login`):

```powershell
gh issue create --title "T11 - Exponential smoothing + comparison" --body "Done when: model in forecasting/models.py, tests pass, compared on 5 series." --assignee Amaligoulalen --label week-2
gh issue create --title "T10 - Evaluator and chronological validation" --body "Done when: MAE/RMSE/WAPE + rolling origin tested." --assignee Siham-Bouharfe --label week-2
```
