# South America reference search experiment

Offline only. Search over the existing 1,887,698 indexed frames. Three candidate pools of 120 each, including competing concepts. The first two pools informed development. The last pool included 15 per query, with 5 removed for repeat capture timestamp + segment across cameras or pools. Only 11 of 120 came from previously unseen capture timestamps. This is a segment split, not an independent trip test.

Seven single-reference queries used one cropped development image each. Frozen cosine cutoff 0.72. Compare full frame, max over frame + five windows + up to twelve padded detector crops, and the same maximum with rank_candidate evidence or combined scene score >= 3 and yes/no margin >= 0.6. SigLIP image encoder, YOLO World proposals, spatial checks and Qwen2-VL verification. All matches require inspection.

Visual review by the assistant, without an independent annotator. Ambiguous cases excluded from TP/FP/FN. Each row labels only its own query. No full index recall claim.

|Query|TP|FP|FN|Ambiguous returned / total|
|---|---:|---:|---:|---:|
|Person with umbrella|7|0|0|4/6|
|Loaded motorcycle incl. delivery box|7|0|2|1/5|
|Person on zebra crossing, motion unspecified|6|0|0|5/7|
|Dog|4|0|3|2/7|
|Cone|6|3|0|6/6|
|Portable water barrier|1|0|2|0/4|
|Speed hump|9|1|2|1/1|

On 64 resolved cases, full frame 13/2/36, regional 44/11/5, verified regional 40/4/9 (TP/FP/FN). Of 63 returned by verified regional, 19 were ambiguous. Worst-case confirmed share 40/63. Candidate selection enriches positives. Test prevalence does not represent deployment.

Separate fallen two-wheeler query without a reference had 9 clear negatives and 6 ambiguous cases. No confirmed positive, so recall cannot be estimated. Before rollout require independent trip-level sampling including random non-retrieved frames, verified rare poses, and independent annotation. Do not auto-approve matches or persist source crops.
