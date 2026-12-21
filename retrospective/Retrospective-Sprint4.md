RETROSPECTIVE SPRINT 4 (Team 13)
=====================================

The retrospective should include _at least_ the following
sections:

- [process measures](#process-measures)
- [quality measures](#quality-measures)
- [general assessment](#assessment)

## PROCESS MEASURES

### Macro statistics

- Number of stories committed vs done : 4 vs 4
  - MH-10, MH-11, MH-12 and MH-13 have unit and integration tests, code review, code on dev and an E2E test with Playwright.
- Total points committed vs done : 15 vs 15
- Nr of hours planned vs spent (as a team) : 80h vs 80h 28m

**Remember**  a story is done ONLY if it fits the Definition of Done:

- Unit Tests passing
- Code review completed
- Code present on VCS
- End-to-End tests performed

> Please refine your DoD

- Every PR is approved by another member with the backend tests green, otherwise GitHub does not let it into dev. Since 10 December the E2E tests run on every PR too, and the reviewer reads the SonarCloud analysis before the merge.

### Detailed statistics

| Story                            | # Tasks | Points | Hours est. | Hours actual |
| -------------------------------- | ------- | ------ | ---------- | ------------ |
| _#0_                             | 8       | -      | 17h        | 16h 18m      |
| MH-10 Define menus               | 9       | 5      | 19h        | 19h          |
| MH-11 View meal details          | 6       | 3      | 12h        | 12h 30m      |
| MH-12 Monitor occupancy          | 5       | 2      | 11h        | 11h 20m      |
| MH-13 Change a reservation       | 9       | 5      | 21h        | 21h 20m      |
| **Total**                        | **37**  | **15** | **80h**    | **80h 28m**  |

> place technical tasks corresponding to story `#0` and leave out story points (not applicable in this case)

- Hours per task  <span style="color:red">per person</span>  (average, standard deviation): 1.79h, 0.74h (45 task/person pairs)

  | Person          | Tasks | Hours spent | Average | Std dev |
  | --------------- | ----- | ----------- | ------- | ------- |
  | Andrea Lanzetti | 9     | 16h 30m     | 1.83h   | 0.71h   |
  | Bai Han         | 8     | 16h 20m     | 2.04h   | 0.89h   |
  | Edwin Liby      | 8     | 15h 24m     | 1.93h   | 0.88h   |
  | Luca Canonico   | 11    | 16h 30m     | 1.50h   | 0.65h   |
  | Zhou Xiao       | 9     | 15h 44m     | 1.75h   | 0.61h   |

  The averages stay close to the tasks of about two hours we planned. Most of the standard deviation of 0.74h comes from the shortest and the longest tasks, the planning, 30 minutes for each of us, and the five tasks of 3 hours, such as the menu editor page and the change of a reservation.

- Total task estimation error ratio: sum of total hours estimation / sum of total hours spent -1 = 80 / 80.47 - 1 = -0.01

### Measures across the sprints

We keep the same measures every sprint, so we can see if a goal was reached. The hours of sprint 1 come from YouTrack, because its retrospective counted them in another way.

| Measure                                              | Sprint 1  | Sprint 2   | Sprint 3  | Sprint 4  |
| ---------------------------------------------------- | --------- | ---------- | --------- | --------- |
| Stories committed vs done                            | 3 vs 0    | 3 vs 3     | 3 vs 3    | 4 vs 4    |
| Points committed vs done                             | 13 vs 0   | 8 vs 8     | 11 vs 11  | 15 vs 15  |
| Hours planned vs spent                               | 76h vs 72h 50m | 83h 30m vs 79h 15m | 82h vs 82h | 80h vs 80h 28m |
| Estimation error ratio                               | 0.04      | 0.05       | 0         | -0.01     |
| Std dev of the hours per task and person             | 1.54h     | 0.95h      | 0.60h     | 0.74h     |
| Tasks done by the middle of the sprint               | 2 of 33   | 12 of 38   | 10 of 44  | 4 of 37   |
| Tasks done in the last 3 days before the demo        | 31 of 33  | 23 of 38   | 23 of 44  | 5 of 37   |
| PRs into dev opened in the 48 hours before the demo  | 3 of 18   | 3 of 26    | 8 of 19   | 2 of 23   |
| Median time from opening a PR to its merge           | 0.2h      | 7.2h       | 14.9h     | 19.1h     |
| Automated tests (unit, integration, E2E)             | 19, 32, 0 | 46, 81, 9  | 75, 138, 15 | 129, 238, 20 |
| Server coverage, unit tests only / all backend tests | -         | 77% / 91%  | 69% / 86% | 71% / 96% |
| Open SonarCloud issues on main after the release     | -         | 5          | 0         | 0         |

## QUALITY MEASURES

- Unit Testing:
  - Total hours estimated: 4h
  - Total hours spent: 4h
  - Nr of automated unit test cases: 129
  - Coverage (if available): 71% with the unit tests only, 96% with all the backend tests, counting the server code without the test files
- Integration testing:
  - Total hours estimated: 8h
  - Total hours spent: 8h 20m
  - 238 automated integration tests
- E2E testing:
  - Total hours estimated: 9h 30m
  - Total hours spent: 9h 20m
  - 20 automated tests with Playwright, at least one for every story of the four sprints, and they run on every PR
- Code review:
  - Total hours estimated: 8h
  - Total hours spent: 8h
- Technical Debt management:
  - Strategy adopted (summary): At the start of the sprint `main` had no open issues and A ratings, so we used the debt time on the tests. SonarCloud now shows how much of the server code our tests cover (MH-142), and MH-143 added tests where the coverage was low, so it went from 86% to 96%. The quality gate counts on the release to `main`. The new code of the sprint brought 9 issues, we fixed 7 of them before the release and accepted the other 2, which are in a migration that updates every row on purpose. The details are in `TD_strategy.md`.
  - Total hours estimated at sprint planning: 3h 30m, the two debt tasks we planned, 1h 30m for SonarCloud, the coverage and the debt report (MH-142) and 2h for the tests where the coverage was low (MH-143)
  - Total hours spent: 3h 30m, 1h 30m on MH-142 and 2h on MH-143

> Note: MH-157 and MH-162 mix unit and integration tests, we counted them under integration. The E2E hours include MH-139, which runs the E2E tests in GitHub Actions.

## ASSESSMENT

- What caused your errors in estimation (if any)?

  - Our estimates were close, the sprint ended 28 minutes over the 80 hours we planned. MH-10 ended exactly on its 19 hours and the other three stories within 30 minutes of their estimate. The extra minutes went to the menu in the booking page (MH-11) and to the tests and the search page (MH-12 and MH-13), while the technical tasks took 42 minutes less than their 17 hours.

- What lessons did you learn (both positive and negative) in this sprint?

  - We took four stories and 15 points, the most of all our sprints, and all of them are done with their E2E test.
  - Our automated tests went from 228 to 387 and the server coverage from 86% to 96%. Every PR now runs the backend tests, the E2E tests and SonarCloud before the merge.
  - The reviews kept the answers of the product owner in the code: a menu changes only on the chosen days (#59), and the system assigns the tables again when a booking changes (#60). They also removed the tests that repeated others, so each case is tested once.
  - Before the release we fixed every new SonarCloud issue of the sprint, or accepted it with its reason.
  - We can still spread the work better. The tasks of each story depended on each other, the API before the pages and the pages before their E2E tests, so most of them went to Done together on 16 and 17 December, when each chain was complete. The tests were planned as tasks of their own, written right after the code, so three PRs of code (#86, #87, #88) were merged with the coverage under the quality gate and got their tests one or two days later. The gate counts on the release to main, which is green.

- Which improvement goals set in the previous retrospective were you able to achieve?

  - Run the E2E tests in GitHub Actions on every PR: done with MH-139 on 10 December. All the 18 PRs opened after it ran the E2E tests and passed them.
  - Open each PR as soon as its task is finished, and at least two days before the demo: done. Only 2 PRs of 23 were opened in the last 48 hours, the last fixes of MH-142 and this retrospective, against 8 of 19 in sprint 3.

- Which ones you were not able to achieve? Why?

  - None, we reached both.

- Improvement goals for the next sprint and how to achieve them (technical tasks, team coordination, etc.)

  - Merge the code together with its tests, so the quality gate is green on every PR. The tests stay tasks of their own, but whoever writes them pushes them on the branch of the code, and the reviewer approves only when the gate is green. In this sprint 17 of the 20 merged PRs that SonarCloud analysed had the gate passed.
  - Close the tasks all through the sprint. Each story brings its API to dev with its tests by the end of the first week, so the pages and the E2E tests can start earlier. In this sprint 4 of 37 tasks were done by the middle of the sprint.

- One thing you are proud of as a Team!!

  - With about the same 80 hours as the other sprints we finished much more work, four stories and 15 points, against the 8 points of sprint 2.
