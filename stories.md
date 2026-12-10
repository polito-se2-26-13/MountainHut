# MH-01 — Book a table

**Business value:** 1000

[Back to index](../README.md)

## User story

As a hiker

I want to book an available table for a selected date, time, and party size

So that my party has a place reserved for the meal


## Notes

A reservation defines a number of seats that are in the  same table.
If the number of seats exceedes a single table it can be spread over more than one table.


## Clarifications

The required mandatory fields are:

- date
- time
- number of people

Constraints:

- the combination (date, time) can be selected from those available
- the number of people must be smaller than the seats available for (date, time)
- a hiker can reserve a seat up to 2 hours before the due time

Table assignment

- The system should, as far as possible, keep the party together, and use the smallest set of available seats available in tables.  
  In practice: the system first tries to seat the whole party at one table, possibly sharing it with other parties. It splits the party only when no single table has enough free seats, and then uses as few tables as possible, occupying the smallest available set of seats on a table.
- Sharing is the standard rule, an hiker has no option to ask for a private table.

- The rule is only one booking per time slot on a date.  
  If a hiker need more people they can modify the reservation, see story [MH-06](MH-06.md)

  
# MH-02 — Define slot capacity

**Business value:** 995

[Back to index](../README.md)

## User story

As an employee

I want to define the set of tables and seats available for each time slot

So that the hut does not accept more customers than it can serve


## Clarifications

Slots are completely flexible in terms of starting time and duration.

The table list, i.e. table number and the reltaive number of seats can be reused from previous slots without having to re-enter it all the times.

A meal service on a given day might have more than one slot (E.g. 12-13 and 13:14)

Note that there is no concept of fixed table set you could have different set of tables and seats at lunch an dinner or on sunny or rainy days or ...

# MH-03 — Receive confirmation

**Business value:** 980

[Back to index](../README.md)

## User story

As a hiker

I want to receive confirmation containing the details of my booking

So that I know the reservation was successful


## Notes

Notification is sent via email to the hiker who made the reservation.


## Clarifications

The email contains 
- a booking reference,
- the date and time slot,
- the party size
- possible party requirements (e.g. allergies)
- the name of the hiker that made the reservation


# MH-04 — Check availability

**Business value:** 975

[Back to index](../README.md)

## User story

As a user

I want to check table availability for a given date, time and party size

So that I can decide whether to make a booking


## Clarifications

The check is public: no login is required

Given date, time and party size, the system answers based on the free seats and the table layout, e.g., with 6 free seats split over 3 tables of 2, a party of 6 is available, this detail should be made available (e.g.. 2 + 3 + 1 seats)

No alternative slots are suggested, user can just check a different slot.


# MH-05 — Provide party requirements

**Business value:** 970

[Back to index](../README.md)

## User story

As a hiker

I want to specify dietary restrictions and allergies for people in my party

So that the hut can prepare suitable meals safely


## Notes

In case of allergies a flag must be checked to notify that special care is needed during the preparation.
The details are described in a text field.
Multiple requirements can be specified for subsets of the party

## Clarifications

- The allergies flags can be simply a checkbox to be selected in case of allergies to make explicit that it is an important issue.

- It must be possible to enter multiple requirements for subsets of the party. A list of requirements per booking, each with its own allergies flag and description.  
  E.g., Three requirements:
    - allergies: yes, "1 vegan, peanut allergy"
    - allergies: yes, "1 shellfish allergy"
    - allergies: no, "2 vegetarians"


# MH-06 — Change a booking

**Business value:** 960

[Back to index](../README.md)

## User story

As a hiker

I want to change the date, time, party size, or requirements of my booking

So that the reservation reflects my current plans


## Notes

Changes are admitted within 48 hours from the date booked  .
Changes to party size are subject to the automatic verification of availability

## Clarifications

When a hiker increases the party size and the party no longer fits at the tables already assigned, it should be treated as a new booking. The current seats are released and the tables are assigned again with the MH-01 rules. If there are not enough seats, the change is refused and the booking stays as it was.

When a change has been done the change to the reservation should be notified by email.



# MH-08 — Cancel a booking

**Business value:** 950

[Back to index](../README.md)

## User story

As a hiker

I want to cancel a table booking

So that the hut can make the places available to other guests


## Clarifications

There are no time constraints, hikers can cancel a reservation at any time


# MH-09 — Repeat a weekly schedule

**Business value:** 945

[Back to index](../README.md)

## User story

As an employee

I want to copy or repeat a schedule across multiple weeks

So that I do not have to configure recurring slots individually


## Clarifications

Is should be possible to replicate the schedule for all the days of a given week into another week instead of having to enter all the slots manually one by one. (they can later be adjusted if required, see [MH-19](MH-19.md)

Not: it is not possible to copy a weekly schedule onto an existing schedule unless there are not reservations, in this case it completely replaces the existing one.

# MH-10 — Define menus

**Business value:** 940

[Back to index](../README.md)

## User story

As an employee

I want to specify the menus for the defined slots

So that hikers know when the hut is providing the service


<!-- Manual clarifications below this line are preserved on regeneration. -->

## Clarifications

The menu can be a free text, with the option to reuse (and change) previous menus.
Some basic formatting such as bold, italic, item list (and sub items) should be available.

Employees can modify a menu only at any time, before the slot where it is used.

If the same menu is assigned to multiple slots, modifying it should affect only the menu in a specific slot.

A menu can be deleted for future slots only, for slots in the past the assigned menus remain fixed.


# MH-11 — View meal details

**Business value:** 935

[Back to index](../README.md)

## User story

As a user

I want to see meal times and menu

So that I find options that suit my party


<!-- Manual clarifications below this line are preserved on regeneration. -->

## Clarifications

No approved clarifications yet.


# MH-12 — Monitor occupancy

**Business value:** 930

[Back to index](../README.md)

## User story

As an employee

I want to see the booked and remaining capacity of every time slot

So that I can monitor demand and prepare accordingly


<!-- Manual clarifications below this line are preserved on regeneration. -->

## Clarifications

No approved clarifications yet.


# MH-13 — Change a reservation

**Business value:** 920

[Back to index](../README.md)

## User story

As an employee

I want to modify the details of a reservation

So that I can manage last minute issues


## Notes

It should be possible to:
- rearrange people across tables (e.g. to make room after a cancelation)
- add new people to a party
- change / add dietary restrictions or allergies

<!-- Manual clarifications below this line are preserved on regeneration. -->

## Clarifications

No approved clarifications yet.
