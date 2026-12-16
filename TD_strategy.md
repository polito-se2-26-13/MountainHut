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

## Proposals for the next sprints

These are not decided yet, we will talk about them at the next sprint planning.

- Estimate the task from the effort SonarCloud shows for each issue, plus the time to test and review the fix.
- Write the numbers of SonarCloud before and after the sprint in each retrospective, ratings and open issues.
- When an issue is not a real problem, mark it in SonarCloud as false positive or accepted, with the reason written, and let the reviewer check it.
