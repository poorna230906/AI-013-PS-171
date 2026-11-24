# Decision Log - PS-171 Mobile Number Portability

## Design Decisions

### DD-01: Language Choice
**Decision**: Java 17
**Status**: Implemented
**Rationale**: Team has Java expertise; mature ecosystem for enterprise applications; strong type safety for regulatory compliance

### DD-02: Threading Model
**Decision**: Single-threaded command processing
**Status**: Implemented
**Rationale**: Regulatory compliance requires deterministic ordering; commands processed sequentially based on timestamp; simplifies state consistency

### DD-03: UPC Generation Algorithm
**Decision**: Deterministic prefix based on current operator + random 6-digit suffix
**Status**: Implemented
**Rationale**: BR-01 requires 2-letter operator code prefix; randomness ensures uniqueness; latest UPC always valid per BR-03

### DD-04: Day Boundary Handling for UPC Validity
**Decision**: `elapsed.days < maxDays` (strictly less than)
**Status**: Implemented
**Rationale**: BR-02 - UPC valid for exactly N days; day N at any time is EXPIRED; edge case: day 4 at 23:59 is valid, day 5 at 00:00 is invalid

### DD-05: Age Eligibility Check
**Decision**: `daysOnNetwork > 90` (strictly greater than)
**Status**: Implemented
**Rationale**: BR-05 - "within 90 days" means 90 days or less are BLOCKED; activation exactly 90 days ago is ineligible

### DD-06: Retention Offer Timing
**Decision**: `elapsed < 24.hours` (strictly less than)
**Status**: Implemented
**Rationale**: BR-13 - "within 24 hours" interpreted as exclusive; 24:00:00 or later is blocked

### DD-07: Donor Response Window
**Decision**: `elapsed <= 48.hours`
**Status**: Implemented
**Rationale**: BR-07 - donor has 48 hours to respond; responds at exactly 48 hours is AT deadline (valid); no response by then auto-approves

### DD-08: Invalid Rejection Override
**Decision**: State transitions to APPROVED when reason is invalid
**Status**: Implemented
**Rationale**: BR-09 - any reason not in BR-08 list is "invalid and overridden to APPROVED"; enforced in DonorService

### DD-09: Deemed Approval Implementation
**Decision**: TICK command checks for missing response after 48h
**Status**: Implemented
**Rationale**: BR-07 - "no response by then is deemed APPROVED"; auto-transition from DONOR_REVIEW to APPROVED triggered by TICK

### DD-10: Corporate Port Processing
**Decision**: Individual validation per MSISDN, request approved if ≥1 passes
**Status**: Implemented
**Rationale**: BR-14 - "request is approved if >= 1 number passes"; each number processed independently

### DD-11: Working Day Calculation
**Decision**: Monday-Saturday (Sunday excluded), increment by 1 day at a time
**Status**: Implemented
**Rationale**: BR-07 - "Sundays excluded"; simple iteration handles month/year boundaries correctly

### DD-12: Window Capacity and Overflow
**Decision**: FIFO processing by submission time, DEFERRED flag for overflow
**Status**: Implemented
**Rationale**: BR-16, BR-17 - capacity N per night, overflow to next window in order

### DD-13: State Transition Graph
**Decision**: Pre-defined allowed transitions in StateMachine class
**Status**: Implemented
**Rationale**: BR-06 - strict state machine; prevents invalid transitions; E_STATE error for any other transition

### DD-14: Database Persistence
**Decision**: In-memory storage, optional CSV persistence
**Status**: Implemented
**Rationale**: Command-file driven; data fits in memory; no persistence required between runs

## Open Issues

| ID | Issue | Status |
|----|-------|--------|
| OI-01 | Cross-window deferred tracking | Pending |
| OI-02 | Corporate account-level dues checking | Pending |
| OI-03 | Multi-day simulation mode | Pending |

## Test Coverage Decisions

| ID | Decision |
|----|----------|
| TC-01 | BR-01-BR-20 each have dedicated unit tests |
| TC-02 | Edge cases tested separately (day boundaries, exact timestamps) |
| TC-03 | State machine transition matrix fully covered |
| TC-04 | Integration tests for end-to-end command processing |

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2024-01-15 | Initial design complete |