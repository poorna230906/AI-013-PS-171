# Mobile Number Portability State Machine - PS-171

## Overview
Implementation of a mobile number portability (MNP) clearing house engine that processes port-out requests through a strict state machine with UPC validation and rejection rules.

## Architecture

### Domain Model
- **MSISDN**: Mobile Station International Subscriber Directory Number
- **UPC**: Unique Porting Code (8 chars = 2-letter operator + 6 digits)
- **PortingRequest**: Core entity tracking request state transitions
- **Subscriber**: Customer record with operator, circle, activation details

### Module Ownership
| Module | Owner | Responsibilities |
|--------|-------|------------------|
| SubscriberService | Alice | Load/load subscriber records, UPC generation |
| CommandProcessor | Bob | Parse and process commands, validate formats |
| StateMachine | Carol | State transitions, business rule enforcement |
| DonorService | Dave | Donor review window, rejection handling |
| WindowScheduler | Eve | Porting window scheduling, capacity management |
| StatisticsReporter | Frank | Daily stats, port charge calculations |
| CorporatePortHandler | Grace | Bulk corporate port processing |
| RetentionService | Henry | Retention offer management |
| UPCAValidator | Iris | UPC validation, eligibility checks |

### State Machine
```
UPC_ISSUED → SUBMITTED → DONOR_REVIEW → APPROVED/REJECTED
                                    ↓
                              SCHEDULED → PORTED
                                    ↑
                               CANCELLED (from SUBMITTED)
```

### Command Flow
1. SMS_PORT → UPC generated
2. SUBMIT_PORT → Request enters SUBMITTED state
3. DONOR_RESPONSE → Enters DONOR_REVIEW
4. RETENTION_OFFER/ACCEPT_OFFER → May cancel for retention
5. TICK (time-based) → Auto-approve after 48h, schedule windows
6. EXECUTE_WINDOW → Perform port operation

## Business Rules Summary

| BR# | Rule |
|-----|------|
| BR-01 | UPC: 8 chars = 2 letter operator + 6 digits |
| BR-02 | UPC valid 4 days (intra-circle), 30 days (J&K, Assam, NE) |
| BR-03 | Only latest UPC valid |
| BR-04 | No UPC within 7 days of SIM swap |
| BR-05 | No UPC within 90 days of activation or last port |
| BR-06 | State transitions strictly enforced |
| BR-07 | Donor has 48 hours to respond |
| BR-08 | Donor can only reject for specific reasons |
| BR-09 | Invalid rejection reasons override to APPROVED |
| BR-10 | Unbilled usage doesn't count as dues |
| BR-11 | Billing dues within 15 days only if past due |
| BR-12 | Intra-circle: 3 working days (no Sunday), Inter-circle: 5 working days |
| BR-13 | Maximum 1 retention offer within 24 hours |
| BR-14 | Corporate: up to 100 numbers, approval if ≥1 passes |
| BR-15 | Postpaid dues checked at corporate level |
| BR-16 | Window capacity N ports per circle per night |
| BR-17 | Overflow defers to next window |
| BR-18 | Port charge: Rs 6.46 per successful port |
| BR-19 | Rejected subscribers can get new UPC immediately |
| BR-20 | Age <90 days rejects port |

## Run

```bash
python src/porting_engine.py subscriber.csv bill.csv command.csv window.txt
```

## Input Files
- `subscriber.csv`: MSISDN, operator, circle, activation date, plan type, dues, last port, SIM swap
- `bill.csv`: Bill records with dates and amounts
- `command.csv`: Commands (SMS_PORT, SUBMIT_PORT, DONOR_RESPONSE, etc.)
- `window.txt`: Nightly porting window capacity per circle

## Output
- State transition timeline per request
- Final operator mapping after each window
- Daily statistics and port charge totals