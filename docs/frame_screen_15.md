# frame-screen-1.5 optional expanded review

Two project indexes (902166 and 1887698 entries) provided 96 sampled frames each, selected by text/competing concepts for cones, umbrellas, fallen bikes and humps. Two queries scored. Not a random holdout. Segment IDs deduplicated but similar frames remain. Assistant visual labels include post-run crop inspection. No independent annotations. No estimate for full-library recall or fallen posture. Tests exercised Matcher on source files before rollout, then API and static asset checks after rollout.

|Query / region|Scored frames|TP FP FN prior|TP FP FN new|
|---|---:|---|---|
|Cone image Southeast Asia|94|19 0 4|21 0 2|
|Cone image South America|88|13 2 1|14 3 0|
|Umbrella Southeast Asia|44|13 15 0|13 15 0|
|Umbrella South America|42|18 5 0|18 4 0|

Cone excludes one query and nine uncertain cases. Similarity .72. Umbrella excludes ten uncertain cases. Condition test used person / holding an umbrella, confidence .35. First umbrella comparison included expanded cold checks before relation filtering. Without weak_context hits, counts are 13 2 0 and 14 0 4. This subset is not identical to the UI priority flag.

Feedback simulation used 8 positive and 8 negative decisions per project on resolved umbrella examples. Remaining 28 and 26 frames were all supplied as candidates. Priority retained 4/5 and 7/10 positives, no negatives. Calibration rejected 4+4 cone samples on each side. No decisions copied into production. Feedback changes ranking only.

Release is opt-in and manual confirmation remains required. Rollback files in .deploy_backups/frame15.
