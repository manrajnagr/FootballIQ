# Can the model know the score before kickoff?

The original training loop sorted matches by date, computed features for one game, then immediately recorded its score. That looks chronological. But the historical files often give only a date. When two records share a date, the file order cannot establish which result was available first. The original training loop could also carry a club's spring form into August while the live predictor started each season empty.

## Defining the boundary

For a fixture on day *d*, a club's state contains at most five completed games with dates strictly before *d*, keyed by competition, season and normalized team. Both teams need three observations. A home win contributes three points to the home history and zero to the away history. A draw contributes one each. Goals are stored from each club's perspective.

The implementation in [model.py](../src/model.py) groups rows by day. During the first pass, it reads the two histories, emits a feature vector if eligible and queues the two updates. Only after every match for that date has been processed does it apply those updates. Sorting costs O(n log n). The rolling histories hold at most five records per club-season, plus a temporary queue for the day and the output rows.

This protects against accidental ordering and bad records. It does not imply that a club ordinarily plays twice in a day. The regression test deliberately constructs that edge case. It changes one score and shuffles the input, then checks equality of all feature columns. A second check moves the last game into another season and verifies that it loses eligibility.

## What the evaluation means

Training used 4,963 eligible fixtures. Validation and test sets are entire later seasons. The standardizer and coefficients stay frozen. Each completed holdout result can influence later form. This simulates rolling evaluation. It cannot measure the accuracy of predicting the entire season on opening day.

A second consistency problem appears when shipping the classifier. The dashboard should not deserialize executable Python objects. The exporter folds scaling into the coefficients. If the fitted score is W((x − μ)/σ) + b, store W′ = W/σ and b′ = b − W′μ. The app applies a stable softmax to those scores. Training compares exported and scikit-learn probabilities on both holdouts. Tests also compare the saved probabilities with a fresh reconstruction from the CSV.

## What failed

On 1,606 test matches, the logistic model picked the correct top outcome 762 times. Only one of 415 draws ranked first correctly. The class-frequency baseline had lower top-label calibration error. A single accuracy figure hides both findings. The report exposes the confusion matrix, confidence bins and historical probability rows. A next experiment should measure draw-specific calibration on validation data before collecting a fresh holdout.
