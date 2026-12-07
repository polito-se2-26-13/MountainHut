RETROSPECTIVE SPRINT 3 (Team 13)
=====================================

The retrospective should include _at least_ the following
sections:

- [process measures](#process-measures)
- [quality measures](#quality-measures)
- [general assessment](#assessment)

## PROCESS MEASURES

### Macro statistics

- Number of stories committed vs done : 3 vs 3
  - MH-07, MH-08 and MH-09 have unit and integration tests, code review, code on dev and an E2E test with Playwright.
- Total points committed vs done : 11 vs 11
- Nr of hours planned vs spent (as a team) : 82h vs 82h

**Remember**  a story is done ONLY if it fits the Definition of Done:

- Unit Tests passing
- Code review completed
- Code present on VCS
- End-to-End tests performed

> Please refine your DoD

- Every PR is approved by another member with the automatic tests green, otherwise GitHub does not let it into dev, and it is merged only with the SonarCloud quality gate passed.

### Detailed statistics

| Story                            | # Tasks | Points | Hours est. | Hours actual |
| -------------------------------- | ------- | ------ | ---------- | ------------ |
| _#0_                             | 13      | -      | 26h        | 26h 35m      |
| MH-07 Reserve for a hiker        | 16      | 3      | 30h        | 29h 35m      |
| MH-08 Cancel a booking           | 7       | 3      | 10h 30m    | 10h 20m      |
| MH-09 Repeat a weekly schedule   | 8       | 5      | 15h 30m    | 15h 30m      |
| **Total**                        | **44**  | **11** | **82h**    | **82h**      |

> place technical tasks corresponding to story `#0` and leave out story points (not applicable in this case)

- Hours per task  <span style="color:red">per person</span>  (average, standard deviation): 1.55h, 0.60h (53 task/person pairs)

  | Person          | Tasks | Hours spent | Average | Std dev |
  | --------------- | ----- | ----------- | ------- | ------- |
  | Andrea Lanzetti | 10    | 16h 06m     | 1.61h   | 0.56h   |
  | Bai Han         | 10    | 16h 40m     | 1.67h   | 0.61h   |
  | Edwin Liby      | 10    | 15h 30m     | 1.55h   | 0.50h   |
  | Luca Canonico   | 12    | 18h 14m     | 1.52h   | 0.84h   |
  | Zhou Xiao       | 11    | 15h 30m     | 1.41h   | 0.49h   |

- Total task estimation error ratio: sum of total hours estimation / sum of total hours spent -1 = 82 / 82 - 1 = 0

## QUALITY MEASURES

- Unit Testing:
  - Total hours estimated: 5h
  - Total hours spent: 5h
  - Nr of automated unit test cases: 75
  - Coverage (if available): 69% with the unit tests only, 86% with all the backend tests, counting the server code without the test files
- Integration testing:
  - Total hours estimated: 8h 30m
  - Total hours spent: 8h
  - 138 automated integration tests
- E2E testing:
  - Total hours estimated: 6h 30m
  - Total hours spent: 6h 30m
  - 15 automated tests with Playwright, at least one for every story of the three sprints
- Code review:
  - Total hours estimated: 8h 30m
  - Total hours spent: 8h 35m
- Technical Debt management:
  - Strategy adopted (summary): SonarCloud analyses every PR towards dev and main, and a PR is merged only when its analysis is green, so new code does not add new issues. The issues already on main go into a card at the sprint planning. At the start of this sprint main had 5 open issues (1 bug, 1 vulnerability and 3 code smells, 1h 15m of effort for SonarCloud). MH-94 fixed all of them on dev, and they leave main with the release of this sprint. The strategy is written in `TD_strategy.md` (MH-102), which reaches main with the release.
  - Total hours estimated at sprint planning: 3h 30m
  - Total hours spent: 3h 15m

## ASSESSMENT

- What caused your errors in estimation (if any)?

  - The three stories ended within 25 minutes of their estimate, so the errors are almost all in #0.
  - #0 took 35m more than planned. The five SonarCloud issues were small and took 1h instead of 2h, but the technical debt strategy took 2h 15m instead of 1h 30m.

- What lessons did you learn (both positive and negative) in this sprint?

  - Keeping every work task at 2h or less, as the teachers asked after sprint 2, made our estimates much closer. The standard deviation of the hours per task went from 0.95h to 0.60h.
  - Removing MH-10 at the planning kept the sprint within our capacity, and all three stories are done with 11 points, against 8 in sprint 2.
  - Writing the design of the API first, in `doc/api.yaml`, let different members write the pages and the server at the same time.
  - We had the answers of the PO on MH-08 already at the planning, so the rules of the cancellation never changed during the work.
  - The reviews tried the PRs on a test database and fixed the small problems on the branch before the merge, so nothing was left for later.
  - Several PRs arrived in the last two days before the demo, so the reviews and their fixes piled up at the end of the sprint.
  - GitHub Actions runs only the backend tests, so when a change of the interface broke six E2E tests on dev on 3 December, we found it only days later, while reviewing the new E2E tests.

- Which improvement goals set in the previous retrospective were you able to achieve?

  - E2E tests of each story in their own task, separate from the integration tests: done, with MH-101, MH-118, MH-126 and MH-134, and every story has its E2E test.
  - Log the hours day by day: done, every member logged the daily scrum on the day of each meeting.

- Which ones you were not able to achieve? Why?

  - Start every task from an updated dev and check the code that is already there (partly): the reviews still found some code that repeated what was in dev, such as the checks of the week copy, which are now one function used by both the week copy and the creation of a slot.
  - Write the E2E tests right after the story is on dev (partly): MH-08 and MH-09 were on dev from 3 December, and their E2E tests were merged on 6 December, because Playwright was new for part of the team.

- Improvement goals for the next sprint and how to achieve them (technical tasks, team coordination, etc.)

  - We would like the E2E tests to run in GitHub Actions on every PR, like the backend tests, so that a change of the interface cannot break them without anyone seeing it.
  - We would like each PR to be opened as soon as its task is finished, and at least two days before the demo, so that the reviews do not all fall on the last day.

- One thing you are proud of as a Team!!

  - All the stories of the sprint are done with their E2E test, and our automated tests went from 136 to 228 in one sprint.
