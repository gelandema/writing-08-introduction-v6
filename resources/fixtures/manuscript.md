# SYNTHETIC manuscript: CrossNoise calibration

> All methods, numbers, and results in this fixture are invented for software testing.

## Method

We introduce CrossNoise, a calibration method that combines language-agnostic representation alignment with noise-weighted retrieval. The method uses five labels per class and down-weights retrieved items whose agreement scores fall below a validated threshold.

Figure 1. The CrossNoise pipeline aligns representations, scores retrieval agreement, and estimates calibrated confidence.

## Experiments

We evaluate CrossNoise on six language pairs using the same five-label split and a retrieval pool with thirty percent synthetic label noise. Across these pairs, the mean expected calibration error decreases from 0.184 to 0.121 relative to the strongest synthetic baseline.

Table 1. Cross-lingual calibration results on six language pairs; mean expected calibration error is 0.121 for CrossNoise and 0.184 for the strongest baseline.

We also measure inference latency and retrieval storage on one synthetic hardware configuration. CrossNoise reduces retrieval storage by forty percent relative to dense retrieval while adding two milliseconds of latency per example.

Table 2. Efficiency on the synthetic hardware configuration: forty percent less retrieval storage and two milliseconds additional latency per example.

## Limitations

The evaluation covers six language pairs and one noise rate. The study does not establish performance on low-resource scripts, other hardware, or unrestricted retrieval pools.
