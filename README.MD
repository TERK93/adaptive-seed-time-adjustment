# Adaptive Seed Time Adjustment

Dynamic seed-time recommendations that adapt to real performance.

## Prototype
This is an early-stage prototype exploring how adaptive seed times could be implemented in swim training systems.

## Background
While testing a 6-week program in MySwimPro, I noticed that manually logged test results did not update the athlete's seed time. This means training intensity can remain tied to an outdated baseline even when performance changes.

## Problem
Static seed times can lead to:
- misaligned training load
- reduced personalization
- increased risk of overtraining
- lower training effectiveness

## Goal
Build a simple and transparent prototype that:
- compares a new test result to the current seed time
- adjusts seed time gradually
- avoids overreacting to single performances
- accounts for data-source reliability

## Approach
Each observed result is compared to the baseline seed time and classified into one of three bands:
- small deviation -> no change
- moderate deviation -> partial adjustment
- large deviation -> capped adjustment

The recommendation is influenced by:
- percentage deviation from baseline
- source reliability
- capped maximum adjustment for large changes

## Data source reliability
Current MVP assumptions:
- manual: 1.00
- watch: 0.85
- garmin: 0.70

## Example output

Baseline seed time       : 1:30.0  
Observed test time       : 1:22.0  
Data source              : manual  
Adjustment band          : moderate  
Recommended seed time    : 1:26.0  
Status                   : partial_adjustment  

## Run locally
```bash
python seed_time_engine.py