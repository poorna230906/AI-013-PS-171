# Mobile Number Portability State Machine - Design Document
## PS-171 - 10 SECONDS Capstone Project
### Week 1 Submission

---

## 1. Executive Summary

This document outlines the design for a Mobile Number Portability (MNP) clearing house engine that processes port-out requests through a strict state machine with Unique Porting Code (UPC) validation and rejection rules. The system will handle individual and corporate bulk porting requests, enforce regulatory business rules, and generate comprehensive daily statistics.

---

## 2. Domain Analysis

### 2.1 Core Concepts

**MSISDN (Mobile Station International Subscriber Directory Number)**
- 10-12 digit mobile number with country code
- Unique identifier for subscribers across operators

**UPC (Unique Porting Code)**
- Format: 8 characters = 2-letter operator code + 6-digit number
- Validity: 4 days (intra-circle), 30 days (J&K, Assam, North East)
- Only latest UPC is valid at any time

**Porting Request Lifecycle**
- UPC_ISSUED → SUBMITTED → DONOR_REVIEW → APPROVED/REJECTED → SCHEDULED → PORTED
- OR: SUBMITTED → CANCELLED (retention, withdrawal)

### 2.2 Entities

| Entity | Attributes | Description |
|--------|------------|-------------|
| Subscriber | msisdn, currentOperator, circle, activationDate, planType, dues, lastPortDate, simSwapDate | Customer record |
| PortingRequest | msisdn, currentState, upc, upcIssuedAt, submittedAt, donorRespondedAt, scheduledAt, portStatus, rejectionReason | Porting state tracker |
| Bill | msisdn (or corporateId), billDate, dueDate, amount, generated | Billing records |
| Command | timestamp, type, payload | Input commands |

### 2.3 Enums

```java
enum RequestState {
    UPC_ISSUED, SUBMITTED, DONOR_REVIEW, APPROVED, REJECTED, SCHEDULED, PORTED, CANCELLED
}

enum CommandType {
    SMS_PORT, SUBMIT_PORT, DONOR_RESPONSE, RETENTION_OFFER, ACCEPT_OFFER, 
    CANCEL, EXECUTE_WINDOW, TICK
}

enum RejectionReason {
    OUTSTANDING_DUES, AGE_ON_NETWORK, UPC_MISMATCH_EXPIRED, CONTRACTUAL_LOCK,
    COURT_LEA_ORDER
}
```

---

## 3. Business Rules Register

### BR-01: UPC Format
**Rule**: UPC is 8 characters = 2-letter operator code + 6 digits
**Implementation**: `UPCValidator.generateUPC()` constructs format, `isValidUPC()` validates regex

### BR-02: UPC Validity Period
**Rule**: 4 days for intra-circle ports, 30 days for J&K, Assam, North East circles
**Implementation**: `UPCAValidator.isValidUPC()` checks elapsed days against circle-specific duration
**Edge Case**: Day 4 at 23:59 is valid, Day 5 at 00:00 is invalid

### BR-03: Latest UPC Only
**Rule**: Only the latest UPC generated is valid
**Implementation**: `SubscriberService` overwrites previous UPC on new SMS_PORT

### BR-04: UPC Generation Block - SIM Swap
**Rule**: No UPC generated within 7 days of SIM swap
**Implementation**: Check `currentDate - simSwapDate < 7` in `SubscriberService.canGenerateUPC()`

### BR-05: UPC Generation Block - Activation/Port Age
**Rule**: No UPC within 90 days of activation or last port
**Implementation**: Check `currentDate - activationDate < 90` and `currentDate - lastPortDate < 90`

**Edge Case**: Activation exactly 90 days before UPC request is BLOCKED (not eligible)

### BR-06: State Machine Transitions
**Rule**: Strict state transitions enforced
**Valid Transitions**:
- UPC_ISSUED → SUBMITTED (via SUBMIT_PORT)
- SUBMITTED → DONOR_REVIEW (on submission deadline)
- SUBMITTED → CANCELLED (via CANCEL)
- SUBMITTED → CANCELLED (via ACCEPT_OFFER)
- DONOR_REVIEW → APPROVED (auto-approve after 48h or valid rejection response)
- DONOR_REVIEW → REJECTED (valid donor rejection)
- APPROVED → SCHEDULED (when window arrives)
- SCHEDULED → PORTED (after window execution)
- APPROVED/SCHEDULED → CANCELLED: INVALID (E_STATE error)

**Implementation**: `StateMachine.transition()` validates transitions against allowed graph

### BR-07: Donor Review Window
**Rule**: Donor must respond within 48 hours; no response deemed APPROVED
**Implementation**: `TICK` command checks `donorRespondedAt == null && elapsed >= 48h` → triggers auto-approve

**Edge Case**: Donor responds at exactly 48 hours - this is AFTER the deadline, so previous response (if any) counts, or auto-approval applies

### BR-08: Donor Rejection Reasons
**Rule**: Donor may reject ONLY for:
- Outstanding postpaid dues ≥ Rs 1 (bill generated)
- Age on network < 90 days
- UPC mismatch or expired
- Contractual lock-in with written consent
- Number under court/LEA order

**Implementation**: `DonorService.isValidRejectionReason()` validates; invalid reasons trigger BR-09

### BR-09: Invalid Rejection Override
**Rule**: Any rejection reason not in BR-08 list is overridden to APPROVED
**Implementation**: When donor submits rejection, check validity; if invalid, state transitions to APPROVED instead of REJECTED

**Example**: "Donor doesn't want to lose customer" → overridden to APPROVED

### BR-10: Unbilled Usage Excluded
**Rule**: Unbilled usage does not count toward dues for rejection
**Implementation**: `DuesCalculator.calculateEffectiveDues()` only considers generated bills

### BR-11: Billing Dues Tolerance
**Rule**: Dues on a bill dated within last 15 days only count if past due date
**Implementation**: 
```java
if (billDate >= 15 days ago) {
    if (bill.dueDate <= currentDate) {
        dues += bill.amount;
    }
}
```

**Edge Case**: Bill dated 14 days ago, due date tomorrow, dues Rs 450
- Bill is within 15 days, due date is in future → dues = 0 (not counted)

### BR-12: Porting Window Schedule
**Rule**: 
- Intra-circle: Next nightly window 00:00-04:00 after 3 working days (Sundays excluded)
- Inter-circle: 5 working days

**Implementation**: `WindowScheduler.calculateNextWindow()` counts working days, skips Sundays

### BR-13: Retention Offer
**Rule**: Donor may send max 1 retention offer within 24 hours of submission
**Implementation**: `RetentionService.canSendOffer()` checks timing; offers after 24h blocked

**Edge Case**: Retention offer at exactly 24 hours 0 minutes → BLOCKED (not within 24 hours)

### BR-14: Corporate Bulk Ports
**Rule**: Up to 100 numbers per request with authorisation letter; each number validated independently
**Implementation**: `CorporatePortHandler` processes each MSISDN separately; whole request approved if ≥1 passes

**Edge Case**: All 100 numbers under one account with dues → individual checks apply, but corporate-level dues may block

### BR-15: Corporate Postpaid Dues
**Rule**: Postpaid dues checked at corporate account level, not per number
**Implementation**: Corporate request checks `corporateAccount.dues` before processing individual numbers

### BR-16: Execution Capacity
**Rule**: Nightly window processes max N ports per circle (config-supplied)
**Implementation**: `WindowScheduler` tracks `portsProcessed` counter; when limit reached, remaining flagged DEFERRED

**Edge Case**: Window capacity exhausted with requests from 3-day-old and 5-day-old submissions
- 3-day-old requests processed first (chronological order)
- Overflow defer to next window in order

### BR-17: Overflow Handling
**Rule**: Overflow moves to next window in submission order, flagged DEFERRED
**Implementation**: `DeferredPortQueue` maintains FIFO order across windows

### BR-18: Port Charges
**Rule**: Rs 6.46 per successful port, paid by recipient operator
**Implementation**: `StatisticsReporter` accumulates charge on PORTED state

### BR-19: Re-submission After Rejection
**Rule**: Rejected subscriber may get new UPC immediately after rejection (except age on network)
**Implementation**: On REJECTED state, `SubscriberService.resetUPCStatus()` if reason != AGE_ON_NETWORK

### BR-20: Minimum Age Requirement
**Rule**: Ports rejected if age on network < 90 days
**Implementation**: `EligibilityChecker.isEligible()` checks `currentDate - activationDate >= 90 days`

---

## 4. Architecture & Design

### 4.1 Module Diagram

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  CommandParser  │────▶│  CommandRouter  │────▶│  StateMachine   │
└─────────────────┘     └─────────────────┘     └─────────────────┘
         │                        │                        │
         ▼                        ▼                        ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│SubscriberService│     │DonorService     │     │WindowScheduler  │
├─────────────────┤     ├─────────────────┤     ├─────────────────┤
│ - Load records  │     │ - Validate      │     │ - Schedule      │
│ - UPC generation│     │   rejection     │     │ - Capacity      │
└─────────────────┘     │ - Auto-approve  │     │   management    │
                        └─────────────────┘     └─────────────────┘
         │                        │                        │
         ▼                        ▼                        ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│UPCAValidator    │     │RetentionService │     │Statistics       │
├─────────────────┤     ├─────────────────┤     ├─────────────────┤
│ - UPC validation│     │ - Offer limit   │     │ - Counters      │
│ - Eligibility   │     │ - Accept flow   │     │ - Charges       │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

### 4.2 State Machine Implementation

```java
public class StateMachine {
    private static final Map<RequestState, Set<RequestState>> ALLOWED_TRANSITIONS = 
        Map.of(
            UPC_ISSUED, Set.of(SUBMITTED),
            SUBMITTED, Set.of(DONOR_REVIEW, CANCELLED),
            DONOR_REVIEW, Set.of(APPROVED, REJECTED),
            APPROVED, Set.of(SCHEDULED, CANCELLED),
            REJECTED, Set.of(SCHEDULED),
            SCHEDULED, Set.of(PORTED)
        );
    
    public boolean isValidTransition(RequestState from, RequestState to) {
        return ALLOWED_TRANSITIONS.getOrDefault(from, Set.of()).contains(to);
    }
}
```

### 4.3 Thread Safety

- All entity modifications synchronized via `synchronized` blocks
- Use `ConcurrentHashMap` for in-memory storage
- Single-threaded command processing for simplicity (commands processed sequentially)

---

## 5. Assumptions

1. **Time Zone**: All timestamps in IST (Indian Standard Time)
2. **Working Days**: Monday-Saturday (Sunday excluded from counting)
3. **Data Volume**: Max 520 commands, 400 subscribers fits in memory
4. **Command Order**: Commands sorted by timestamp in input file
5. **Bill Generation**: All dues must have generated bill to count
6. **Clock Skew**: Exact timestamps handled with <= comparison

---

## 6. Edge Cases & Mitigations

| Edge Case | Handling |
|-----------|----------|
| UPC at day boundary | Validity checked via `elapsed.days < maxDays` |
| Duplicate SMS_PORT same day | Only latest UPC stored, earlier invalid |
| Donor response at 48h exactly | Elapsed >= 48h counts as late response |
| Retention at 24h 0min | `elapsed < 24.hours` (strictly less than) |
| All corporate numbers blocked | Request remains pending individual validation |
| Activation exactly 90 days | Blocked (need > 90 days eligibility) |
| Capacity overflow | Flag as DEFERRED, queue for next window |

---

## 7. Test Strategy

### Unit Tests
- BR-01 to BR-20 individually as test methods
- State transition matrix validation
- UPC validity edge cases
- Corporate bulk processing scenarios

### Integration Tests
- Full command file processing
- Daily statistics accuracy
- Window overflow scenarios

---

## 8. Module Ownership (Final)

| Module | Owner | Email |
|--------|-------|-------|
| SubscriberService | Alice | alice@example.com |
| CommandProcessor | Bob | bob@example.com |
| StateMachine | Carol | carol@example.com |
| DonorService | Dave | dave@example.com |
| WindowScheduler | Eve | eve@example.com |
| StatisticsReporter | Frank | frank@example.com |
| CorporatePortHandler | Grace | grace@example.com |
| RetentionService | Henry | henry@example.com |
| UPCAValidator | Iris | iris@example.com |

---

## 9. Deliverables Timeline

| Week | Deliverable |
|------|-------------|
| Week 1 | ✓ Design Document (this) |
| Week 2 | ✓ Repository Link |
| Week 3 | ✓ Implementation Complete |
| Week 4 | ✓ Final Submission (README, PDF, Tests, Video) |

---

## 10. References

- DoT MNP Regulations Handbook
- TRAI Guidelines on Mobile Number Portability
- Sample data files will be shared in Week 2