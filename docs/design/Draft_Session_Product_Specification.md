# Draft Session Product Specification

## Purpose

The Draft Session is the core user workflow of the Fantasy IQ Draft Assistant. Rather than acting as a simple draft board or player rankings page, the Draft Session manages the user's entire fantasy football draft from the first pick through the final round.

The system continuously tracks league settings, draft progress, available players, the user's roster, and recommendation updates in real time. Every user action immediately updates the recommendation engine, ensuring that advice remains accurate throughout the draft.

The Draft Session is designed to support manual drafting in Version 1 while providing the architectural foundation for future live integrations with ESPN, Yahoo Fantasy, Sleeper, and browser extensions.

---

# 1. Entry Flow

When a user opens the Draft Assistant, they should not immediately enter the draft room.

Instead, they are presented with two options.

## Start New Draft

Creates a brand-new draft session.

The user will complete a setup wizard before entering the draft room.

---

## Continue Draft

Displayed only when an unfinished draft session exists.

Selecting this option restores:

- League information
- Draft settings
- Current draft position
- Draft history
- User roster
- Available players
- Current recommendation
- Current draft progress

This allows users to leave and return to a draft at any time without losing progress.

---

# 2. New Draft Setup Wizard

The setup wizard gathers all information required to accurately model the draft.

## League Information

Required fields:

- League Name
- Number of Teams
- Number of Draft Rounds
- Scoring Format
    - PPR
    - Standard
- Draft Format
    - Snake Draft (Version 1)

---

## User Information

Required fields:

- Fantasy Team Name
- Draft Position
- Existing Fantasy IQ Team
    OR
- Create New Draft Team

The user may either draft into an existing Fantasy IQ roster or create a separate draft-specific roster.

Creating a new draft team should be the default and recommended option.

---

## Roster Configuration

Default roster:

1 QB

2 RB

2 WR

1 TE

1 FLEX

1 DST

7 Bench

Advanced users may customize roster settings in a future version.

---

# 3. Draft Session State

Every player in the draft exists in one of three states.

AVAILABLE

The player has not yet been selected.

---

TAKEN BY ANOTHER TEAM

The player has been drafted by another fantasy manager.

The player is removed from recommendations and the available player pool.

---

DRAFTED BY USER

The player has been selected by the user.

The player is automatically added to the user's roster.

---

# 4. Pick Tracking

Every recorded pick stores:

- Overall Pick
- Round Number
- Pick Within Round
- Drafting Team Position
- Player
- User Pick Flag
- Timestamp

This information creates a complete history of the draft.

---

# 5. Snake Draft Logic

Version 1 supports Snake Drafts.

Example:

12 Teams

User Draft Position: 4

Draft Order

Round 1

1 → 12

Round 2

12 → 1

Round 3

1 → 12

The user's selections become:

1.04

2.09

3.04

4.09

5.04

6.09

The Draft Assistant automatically calculates:

- Current Round
- Current Overall Pick
- Team Currently Selecting
- User's Next Pick
- Picks Until User's Turn

No manual tracking should be required.

---

# 6. Draft Room Layout

The Draft Room should prioritize usability over technical detail.

Primary sections include:

## Current Draft Status

Displays:

- League Name
- Current Round
- Current Overall Pick
- Team On The Clock
- User's Next Pick
- Picks Until User's Turn

---

## Recommendation Card

Displays:

- Recommended Player
- Position
- NFL Team
- Estimated PPR
- Recommendation Reason
- Draft To My Team Button

Technical calculations remain hidden by default.

---

## Available Players

Each player includes two actions.

Draft To My Team

Adds the player to the user's roster.

Mark Taken

Records the player as drafted by another team.

Undo

Restores the player if an incorrect action was recorded.

---

## My Drafted Team

Displays:

Roster Slot

Player

Estimated PPR

Starter / Bench Status

Projected Team PPR

Open Starter Positions

Position Depth

Current Team Needs

The roster updates immediately after every user selection.

---

# 7. Team Analysis

The Draft Assistant continuously evaluates the user's roster.

Metrics include:

- Strongest Position
- Weakest Position
- Largest Position Need
- Position Depth
- Starter Completion
- Bench Completion
- Estimated Team PPR

Example

Strongest Position

Running Back

Biggest Need

Wide Receiver

Recommendation

Only two Tier-2 wide receivers remain available.

---

# 8. Estimated PPR

Version 1 uses historical season production.

Every displayed projection should be labeled:

Estimated PPR Based on Historical Production

This avoids implying that historical statistics represent future projections.

Future versions may replace this with projection models.

---

# 9. Draft Session Persistence

Draft Sessions are stored in PostgreSQL.

Stored information includes:

- League Settings
- Draft Settings
- User Team
- Draft Progress
- Draft History
- Available Players
- User Roster
- Recommendation State
- Timestamps

Refreshing the browser should restore the draft exactly as it was left.

---

# 10. My Team Synchronization

When the user drafts a player:

Draft Session

↓

Fantasy IQ Team

↓

My Team Module

↓

Recommendation Engine

The My Team page should automatically reflect the current draft roster.

Drafting by other teams should not modify the user's Fantasy IQ roster.

---

# 11. Undo Functionality

Undo removes the most recently recorded draft action.

Undo should:

- Restore the player to the available pool.
- Remove the player from the user's roster if applicable.
- Reverse the draft clock.
- Restore previous recommendations.
- Recalculate team needs.
- Restore projected team PPR.

---

# 12. Acceptance Criteria

The Draft Session is considered complete when:

✓ Users can create a new draft.

✓ Users can resume an existing draft.

✓ League settings persist correctly.

✓ Snake Draft order is calculated correctly.

✓ Players can be marked as taken.

✓ Players can be drafted to the user's roster.

✓ Recommendations automatically recalculate.

✓ Team needs automatically recalculate.

✓ Estimated Team PPR updates.

✓ Undo functions correctly.

✓ Draft Sessions persist after refresh.

✓ PostgreSQL stores the complete draft history.

✓ My Team automatically synchronizes.

✓ Technical recommendation details remain hidden unless requested.

✓ The interface remains simple and intuitive for first-time users.

---

# 13. Version 1 Limitations

Version 1 intentionally excludes:

- Live ESPN synchronization
- Live Yahoo synchronization
- Live Sleeper synchronization
- Browser Extension
- AI Draft Coach
- ADP
- Injury Reports
- Rest-of-Season Projections
- Draft Simulations
- Probability Modeling

These features are planned for future releases.

---

# 14. Future Development

Future versions of the Draft Session will include:

- Browser Extension Integration
- Automatic Draft Detection
- ESPN Integration
- Yahoo Fantasy Integration
- Sleeper Integration
- AI Draft Coach
- Draft Simulations
- Monte Carlo Draft Probability
- Live Tier Break Detection
- Opponent Draft Tendencies
- Pick Probability Modeling
- Dynamic Team Strength Analysis
- Live Projected Standings
- Cross-Platform Draft Synchronization