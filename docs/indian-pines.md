[← tileleak](../README.md)

# Indian Pines · Same split, larger patches

The original audit used the Indian Pines train and test masks distributed with
[SpectralFormer](https://github.com/danfenghong/IEEE_TGRS_SpectralFormer).
Keeping the centers fixed changes how much input is shared as the window grows.

| Window | Test patches with overlap | Shared test pixels | Training patches to remove |
| --- | ---: | ---: | ---: |
| 1 × 1 | 0 / 9,671 | 0 / 9,671 | 0 / 695 |
| 3 × 3 | 5,808 / 9,671 | 26,828 / 86,815 | 695 / 695 |
| 5 × 5 | 8,714 / 9,671 | 142,721 / 240,624 | 695 / 695 |
| 7 × 7 | 9,511 / 9,671 | 365,588 / 470,548 | 695 / 695 |

At 7 × 7, **98.35% of test crops** touch training pixels. **77.69% of their
combined area** is covered. These percentages answer different questions.

Deleting all conflicting training rows would leave zero training examples at every
size above 1 × 1. If the experiment requires disjoint inputs, reserve regions first
and keep only crops fully contained within the assigned region. Check class coverage
again before fitting a model.

## Reproduce with local masks

These historical numbers were preserved from the earlier report and have not been
remeasured in this reconstruction. Obtain the original Indian Pines MAT file containing
the TR and TE masks from the linked repository. From this checkout:

```bash
python -m pip install . scipy
python examples/indian_pines.py path/to/IndianPines.mat
```

The script treats nonzero entries as centers, clips windows at image edges and counts
each test crop separately. It reads no spectral values and trains no classifier.
Different masks or padding conventions can change the results.

Further reading: [On the Sampling Strategy for Evaluation of Spectral-spatial Methods
in Hyperspectral Image Classification](https://arxiv.org/abs/1605.05829).
