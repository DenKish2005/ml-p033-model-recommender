# Offline demonstration

The six-minute presentation should use saved figures rather than fitting base
models live. Keep the executed notebook and report open before class.

1. Show `results/manifests/study_freeze.json`: general/clinical sources, fixed
   Ridge primary model, grouped protocol and source-family identities.
2. Show `results/study/meta_dataset.csv`: exactly 21 rows, one per general
   dataset; no clinical rows. Explain the MLP-minus-GBDT target.
3. Open the executed `CSCI447P033.ipynb` and display the regret comparison and
   conditional uncertainty plot. State that Ridge did not establish an advantage
   over the training-selected fixed baseline.
4. Show the clinical table and explain that predictions were saved before base
   outcomes and the general model checksum did not change.
5. Optional CLI demo on a permitted labelled CSV:

```bash
uv run --locked p033 recommend data.csv --target outcome \
  --model results/study/recommender.json --output artifacts/demo_recommendation.json
```

This requires development labels, extracts matching training descriptors and
loads inert JSON; it fits no base pipeline. If no CSV is prepared, use the
notebook's explicitly labelled in-sample descriptor roundtrip as an engineering
demonstration, not a claim about unseen-dataset performance.

Daniyar presents the problem, data and methods; Yerassyl presents measured
results, uncertainty, clinical transfer and limitations. Both answer questions.
Practice explaining group protection, why seeds are not extra datasets, why the
oracle is retrospective, and why clinical retrospective results do not establish
patient/hospital/temporal generalization.
