# Why fit on training data only

1. The pipeline learns numbers from the data it is fitted on (medians for filling, mean and spread for scaling, the list of categories).
2. If I fitted on all rows, information from the test rows would leak into those numbers, so my test score would look better than real life.
3. So I fit on training data only and then just transform the test data and any new people, which is what happens when the model is used for real.
