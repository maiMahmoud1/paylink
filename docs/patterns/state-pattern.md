# State Pattern — Payment Lifecycle

## Problem

Payment behavior depends on its current lifecycle state. Allowing arbitrary status updates can produce invalid transitions, such as moving a completed payment back to failed.

## Before

A single status field with scattered conditional checks can allow inconsistent transitions.

## Applied design

`app/services/payment_states.py` defines state objects and allowed transitions. A state object decides whether a requested transition is valid.

## Current transition rules

- initiated -> funds_held or rejected
- funds_held -> sent_to_biller or failed
- sent_to_biller -> completed, failed, or unknown
- unknown -> completed or failed
- failed -> refunded
- completed, rejected, refunded -> final

## Review note

The payment-processing module should call this interface rather than assigning payment status directly. The state machine must be aligned with the team's payment state diagram before merge.
