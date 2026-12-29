# Bard Level-Up Sequence

**Status:** Working algorithm specification  
**Project:** DWM Foreign Master Compendium

The Bard is a modified, responsive level-up sequence. Each iteration is an independent experiment beginning from a clean natural monster state. Bard boosts and skill acquisitions after the iteration's starting point must not leak into the next iteration.

## Sequence chart

```mermaid
flowchart TD
    A["Restore original natural snapshot"] --> B["Set iteration target T"]
    B --> C["Naturally level to T - 1"]
    C --> D["Initialize thresholds from pending skills; calculate X"]
    D --> E["Visit Bard until initial thresholds are met"]
    E --> F["Level up exactly one level"]
    F --> G["Check acquired and missed skills"]
    G --> H{"Any skill state changed?"}
    H -->|Yes| I["Recalculate X from current known/pending skills"]
    H -->|No| M{"At ML + 2?"}
    I --> J{"Newly missed skill?"}
    J -->|No| M
    J -->|Yes| K["Update six thresholds; compare with previous thresholds"]
    K --> L{"Did any threshold increase?"}
    L -->|Yes| N["Level down once; visit Bard to meet updated thresholds"]
    N --> F
    L -->|No| M
    M -->|No| F
    M -->|Yes| O{"All required skills acquired?"}
    O -->|Yes| P["Record successful iteration"]
    O -->|No| Q["Record failure and remaining skills"]
    P --> R["Increment T; restore original snapshot"]
    Q --> R
    R --> S{"More iterations to evaluate?"}
    S -->|Yes| B
    S -->|No| U["Finish Bard analysis"]
```

## Rules

1. **Initial snapshots:** The normal block calculation supplies natural 100% and 80% monster data. Keep one original snapshot for each scenario at the original starting level T. Do not build a separate snapshot for every level.
2. **Fresh iterations:** Before each iteration, restore the original scenario snapshot, clear Bard boosts and iteration-specific results, then naturally level to the new T - 1.
3. **Initial intervention:** An iteration begins because at least one skill is already known to be unavailable at T - 1. Initialize the six thresholds from all pending skills, calculate X, and visit the Bard until those initial thresholds are met before attempting level T.
4. **Thresholds:** Maintain six global stat thresholds (HP, MP, ATK, DEF, AGL, INT). Each missed skill contributes its own requirements and those of every remaining upgrade in its chain. Consolidate each stat using the highest requirement. Thresholds may increase during an iteration but never decrease.
5. **X:** X is the maximum number of remaining upgrade links in any outstanding chain, calculated from the monster's current known and pending skills. If no skills are pending, X = 0. Never adjust X by an assumed increment or decrement; recalculate it from the current skill state.
6. **Recalculate X on every skill-state change:** Recalculate after each of these events: acquiring a base skill, acquiring an upgrade, missing a base skill, or missing an upgrade. Acquisitions can change X without requiring a Bard visit.
7. **Bard visits:** Use the established weighted selection: HP, MP, ATK, DEF weight 1; AGL weight 2; INT weight 4. Each visit adds 20 to the lowest weighted effective stat. Ties resolve HP → MP → ATK → DEF → AGL → INT. Record visit order and totals. Bard boosts persist through the rest of the current iteration.
8. **One-level checks:** After the initial Bard intervention, level up exactly one level at a time and check skill acquisition after every level-up. Do not batch all X level-ups without checking in between.
9. **Newly missed skill:** When a new skill is unavailable, record it, update the six thresholds, and recalculate X. If any threshold increased, level down exactly once, visit the Bard until the updated thresholds are met, then retry that level-up. If no threshold increased, keep the level-up and continue naturally; do not make an unnecessary Bard visit.
10. **Acquired skills:** A newly acquired base skill or upgrade changes the current skill state, so recalculate X. An acquisition alone does not trigger a Bard visit. Continue to the next natural level-up.
11. **Empty iterations:** If no skills are pending, X = 0 and no Bard visits are needed. Continue naturally, checking each level-up, until ML + 2.
12. **Iteration completion:** Every iteration must reach ML + 2. At that level, all required skills must have been acquired; otherwise record failure and the remaining pending skills.
13. **Iteration progression:** After recording the iteration, increment T by one. Restore the original snapshot before naturally advancing to the next T - 1. Never carry Bard boosts or post-T acquisitions between iterations.

## Outer iteration loop

The outer loop evaluates successive target levels from `first_missed_level` through the available ML + 2 horizon.

1. If there are no initial target chains, return successfully with no Bard iterations.
2. For each target level T, reconstruct a fresh natural monster at T - 1 by copying the supplied natural monster-at-ML snapshot and rewinding its recorded level history.
3. Do not attempt an iteration if T - 1 is above the supplied ML snapshot; the required natural state is unavailable.
4. Recalculate X from that reconstructed monster's current known and pending skills. The initial target-chain list indicates whether there is Bard work to evaluate; the live monster state determines the current X.
5. Calculate the stopping boundary as ML + 2 - X. Run the iteration only when T is at or below that boundary. If X = 0, stop without another Bard iteration.
6. After a successful iteration, increment T and reconstruct the next natural state independently from the original ML snapshot. Do not use the previous iteration's resulting monster.
7. If an iteration fails, stop immediately and return that failure with the iterations completed so far.

## Per-iteration results

Record at least:

- Starting target level T
- Each X value as it changes, including the event that caused recalculation
- Threshold updates and whether they increased
- Total Bard visits
- Bard boost order
- Total boost by stat
- Skill acquisitions and newly unavailable skills
- Remaining pending skills
- Final level
- Success or failure

## Final invariant

Every successful iteration ends at **ML + 2** with **no remaining pending skills**. The 100% and 80% scenarios are evaluated independently from their respective natural snapshots.
