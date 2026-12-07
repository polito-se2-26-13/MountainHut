# Technical debt strategy

Team 13. SonarCloud analyses every pull request to `dev` and `main` automatically; results are available on the dashboard.

## Code quality checks in the sprint
- We merge only when the tests and SonarCloud analysis are green.
- If SonarCloud finds an issue in a pull request, it is fixed in that same pull request before the merge, as in #72.

## Paying back technical debt
- **Planning:** Open issues on `main` are collected in a YouTrack task under #0. The task is estimated and assigned at sprint planning, like the others. This sprint, MH-94 is assigned to me and MH-102 to you.
- **Workflow:** Fixes are made on a branch from `dev` and go through a pull request like other work. They reach `main` with the release.
- **Tracking:** Time is logged on the YouTrack task. The retrospective reports the technical-debt hours estimated and spent.

## Sprint 3
- **Findings on `main`:** 1 bug in `db_setup.py`, 1 vulnerability in `EmployeeSlotConfigPage.jsx`, and 3 code smells in `CustomerBookingPage`, `LoginPage`, and `RegisterPage`.
- **Effort and fix:** SonarCloud estimated 1h15 of effort. The issues were small, so we fixed all of them in `dev` under MH-94: PR polito-se2-26-13/MountainHut#56 — MH-94 SonarCloud fixes.

## Proposals for discussion
These are suggestions for future sprints, not agreed practices; we can decide together in the pull request.
- **Estimation:** Start from the effort SonarCloud shows for each issue, then add time to test and review the fix.
- **Retrospective:** Also record the SonarCloud numbers before and after the sprint, ratings, and open issues.
