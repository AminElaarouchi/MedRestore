# Medical benchmark images

Nine 64 × 64 image pairs for testing MedRestore. Each folder contains the original public benchmark sample as `clean-reference.png` and a pixel-aligned `noisy.png` with added Gaussian noise. Start with a light-noise pair, then try moderate and strong noise.

These images come from the test splits of **MedMNIST+ 64** by Jiancheng Yang et al. The reference PNGs preserve the published pixels. Changes in the noisy copies are limited to additive Gaussian noise, rounding, and clipping to the 8-bit range. The pairs are intended for software demonstrations. For scientific comparisons, follow the project’s evaluation protocol.

The selected datasets are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the [official MedMNIST data release](https://doi.org/10.5281/zenodo.10519652) and [dataset metadata](https://github.com/MedMNIST/MedMNIST/blob/main/medmnist/info.py).

| Pair | Source dataset | Test index (zero-based) | Noise SD (8-bit levels) | Seed |
| --- | --- | ---: | ---: | ---: |
| [Chest X-ray, light](chest-xray/01-light-noise/) | pneumoniamnist | 6 | 15 | 74111 |
| [Chest X-ray, moderate](chest-xray/02-moderate-noise/) | pneumoniamnist | 240 | 25 | 74112 |
| [Chest X-ray, strong](chest-xray/03-strong-noise/) | pneumoniamnist | 505 | 50 | 74113 |
| [Breast ultrasound, light](breast-ultrasound/01-light-noise/) | breastmnist | 2 | 15 | 74121 |
| [Breast ultrasound, moderate](breast-ultrasound/02-moderate-noise/) | breastmnist | 63 | 25 | 74122 |
| [Breast ultrasound, strong](breast-ultrasound/03-strong-noise/) | breastmnist | 131 | 50 | 74123 |
| [Retinal fundus, light](retinal-fundus/01-light-noise/) | retinamnist | 22 | 15 | 74131 |
| [Retinal fundus, moderate](retinal-fundus/02-moderate-noise/) | retinamnist | 178 | 25 | 74132 |
| [Retinal fundus, strong](retinal-fundus/03-strong-noise/) | retinamnist | 350 | 50 | 74133 |
