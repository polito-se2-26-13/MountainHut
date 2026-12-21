# Technical debt strategy

Team 13. We use SonarCloud to find the technical debt of Mountain Hut, and we pay it back in a task of every sprint, planned like the other tasks.

Project on SonarCloud: https://sonarcloud.io/project/overview?id=polito-se2-26-13_MountainHut

## Code quality checks in the sprint

- SonarCloud analyses `dev`, `main` and every pull request, with the "Sonar way" quality gate on the new code. The analysis runs in GitHub Actions together with the backend tests, so SonarCloud also shows how much of the server code they cover. Nobody has to run anything by hand.
- A pull request goes into `dev` or `main` only with the approval of another member and with the backend tests green. GitHub enforces these two rules.
- The quality gate counts on the release pull request from `dev` to `main`, where the reviewer reads the analysis. What SonarCloud finds there is fixed on `dev` when there is time before the release, otherwise it goes into the technical debt task of the next sprint.
- On the pull requests towards `dev` the gate is often red only for the coverage, because the tests of a story are a task of their own and arrive after its code. This red does not stop the merge, but the reviewer still reads the new issues and asks to fix the bugs and vulnerabilities in the same pull request, as in #72, where a later commit fixed the reliability and security of the new code.
- At the sprint planning we look at the open issues of `main` and decide which ones go into the sprint.
- In the retrospective we report the hours estimated and spent on the technical debt.

## Paying back technical debt

- Priorities: bugs and vulnerabilities first, then the code smells that are serious and quick to fix. A code smell that takes a long time and gives little can stay open.
- Workflow: the open issues of `main` go into one task of story #0 on YouTrack. The fixes are made on a branch from `dev` and go through a pull request like any other change, reviewed by another member. They reach `main` with the release of the sprint.
- Organization: the task is estimated and assigned at the sprint planning like the others. Its time is logged on the task in YouTrack.

## Sprint 3

- At the start of the sprint `main`, the release of sprint 2, had 5 open issues: 1 bug (a synchronous `open()` in an async function of `server/scripts/db_setup.py`), 1 vulnerability (`Math.random` in `EmployeeSlotConfigPage.jsx`) and 3 code smells (a slow email regular expression in `CustomerBookingPage.jsx`, `LoginPage.jsx` and `RegisterPage.jsx`). SonarCloud gave 1h 15m of effort for all of them. The quality gate was passed, reliability and security were rated C, maintainability A, duplications 0%.
- They were small, so we fixed all of them on `dev` with MH-94 (#56). The email check is now one pattern shared by the three pages. They leave `main` with the release of sprint 3.
- Every pull request merged into `dev` in this sprint had the quality gate passed, except #65, where the analysis did not run.
- Time: 3h 30m estimated at the planning, 2h for the fixes (MH-94) and 1h 30m for this strategy (MH-102). The fixes took 1h.

## Sprint 4

- At the start of the sprint `main` had no open issues and A ratings, so we used the debt time on the tests.
- SonarCloud now runs together with our backend tests and shows how much of the server code they cover (MH-142). MH-143 added tests where the coverage was low, and the server coverage went from 86% to 96%.
- The new code of the sprint brought 9 issues. We fixed 7 of them before the release, three slow regular expressions in the menu editor and four vulnerabilities in the workflow that runs the E2E tests (#101). The other 2 are in a database migration that updates every row on purpose, so we marked them as accepted.
- From now on the reviews read every migration line by line before the merge, because once a migration has run on our databases we do not change it anymore.
- After the release `main` has no open issues and A ratings.
- Time: 3h 30m estimated at the planning and 3h 30m spent, 1h 30m for SonarCloud, the coverage and this report (MH-142) and 2h for the new tests (MH-143).

## Proposals for the next sprints

These come from what we saw in sprint 4.

- Approve a pull request only after SonarCloud has analysed it. In this sprint the analysis did not run on two pull requests, and the four vulnerabilities of one of them came out only on the release.
- Push the tests on the branch of the code, so the quality gate is green on the pull requests to `dev` too. Three of them had the gate red in this sprint, only because their tests came one or two days later.
- Fix the quick code smells in the pull request where they appear, as we already do for bugs and vulnerabilities. The slow regular expressions of the menu editor were a small change, but we fixed them only before the release.
