# Real or rendered?

A Flask app that looks at a picture and says if it seems to be a real photo or an AI-made one. The model is a ConvNeXt-Tiny fine-tuned on CIFAKE. Deep Learning Applications, Milestone 3, Vishal Chovva (A00071727).

**Live app:** https://real-or-rendered.onrender.com (free plan, so the first visit can be slow)

## Run it

Windows, Python 3.11 or newer:

```
git clone https://github.com/vishalA00071727/real-or-rendered.git
cd real-or-rendered
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000. On macOS or Linux, activate with `source venv/bin/activate`.

If another program already uses port 5000, choose a different one before the last command: `set PORT=5050` in Command Prompt, or `$env:PORT=5050` in PowerShell.

## Test it

Put at least three pictures that are not from CIFAKE in `samples/unseen` (see the README there), then:

```
python tests/run_checks.py
```

This checks that the app gives the same probabilities as the notebook, tries the new pictures, sends broken files, and measures the time for one prediction. To run the parity check on the live site, add `--url https://real-or-rendered.onrender.com`.

## Results

| Check | Result |
| --- | --- |
| CIFAKE validation, 12,000 pictures not used for any choice | 98.0% accuracy, macro F1 0.980 |
| Pictures that get a verdict (confidence 85% or more) | 96.3% of them, 99.3% right |
| Parity with the notebook, 3 pictures | every probability within 0.001 |
| Time for one prediction, AMD Ryzen 5 7535HS, Windows 11 | 42.7 ms (median of 30 runs) |

The 20,000 official test pictures have not been used for this model.

## What is where

| Path | What it does |
| --- | --- |
| `app.py` | Routes, pages and error messages |
| `detector.py` | Opens the picture, prepares it, runs the model |
| `model/` | The three files written by the notebook: weights, labels, settings |
| `templates/`, `static/` | The pages, the styles and the preview script |
| `tests/run_checks.py` | All the test evidence in one run |
| `Milestone_03_A00071727.ipynb` | Trains the model and writes `model/` and `samples/parity/` |

## Limits

The model was trained on 32 x 32 pictures, and all its AI pictures came from Stable Diffusion 1.4. The app shrinks every upload to 32 x 32 so it looks like the training data. Pictures from newer AI tools can still fool it, also with high confidence. It is a student project and not proof of anything.

## Sources

- Bird, J. J. and Lotfi, A. (2024). CIFAKE: Image Classification and Explainable Identification of AI-Generated Synthetic Images. IEEE Access.
- Liu, Z. et al. (2022). A ConvNet for the 2020s. CVPR.
- Fonts: Pixelify Sans and Instrument Sans, SIL Open Font License (see `static/fonts`).
