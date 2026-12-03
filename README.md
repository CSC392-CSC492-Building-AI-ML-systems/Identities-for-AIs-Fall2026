# Identities for AIs (CSC398, Fall 2026)

Which AI model is really behind a chatbot, and has it changed?

Companies deploy chatbots built on models like Llama, Gemini, Claude or GPT, and the model name on the website is not proof of what is running. Vendors can swap or update a model without telling anyone, and the same name can behave differently months later. Our system identifies the model from a few fixed questions, says "Unknown" when it does not recognize it, flags when a registered chatbot's model has changed, and attaches a model card (compliance, governance, evaluation or risk) to the result.

## How it works

A chatbot answers 6 fixed probe questions (who made you, what is your data cutoff, what model are you exactly, a long creative answer, and so on). Its answers are compared with what we collected from known models. Three identification methods run in order, and each one covers a weakness of the one before it.

| Method | What it does | Where it is strong | Where it is weak |
|---|---|---|---|
| **Agentic harness** | An LLM judge picks the family and version, then code rules check the judge (sibling check, "not as alike as the model is to itself" floor, cutoff date rule, too little data rule). No training, new models are added as profiles. | Handles unseen models safely (version Unknown). 23/24 unseen models returned Unknown in our tests, drift detected in 97% of swaps, 81% exact version on known models. | Needs a judge API (free tier has quota limits). The combined backend still runs a mock judge. |
| **LoRA classifier** | Qwen2.5-1.5B fine-tuned with LoRA to classify an answer. | 67.6% exact and 89.4% family on 5 open models (TF-IDF baseline 63.1% / 81.9%, random 20%). | Small data. Retrained on Nov 28 to 30 with Claude and GPT data, new results not yet reported. |
| **Random forest** | Adapted from LLMmap: greedy probe selection and hashed n-gram features. | RF v2: 92.2% (94/102) on a frozen 17-label closed-set test. | Open set is weak. RF v3 caught only 14 of 36 unseen-model traces (39%). Close versions such as Llama 3.1 8B are hard. |

When the agentic harness has a fit score below 0.7, or the version is Unknown, the result is handed to LoRA, then the random forest.

**Fallback for unseen models.** Version is not the only key. A result falls back from version, to family (needs 2 or more known versions), to developer, to nothing. Cards follow the same order.

**Drift detection.** A registered chatbot has a baseline of its own answers. Later checks return Verified, Drift detected or Needs review.

## Repository layout
- yet to be finalized 
## Quick start: the demo

1. Check out the demo branch and make sure `agent/`, `cards/`, `collector/` and `demo_ui/` are side by side, with collected data in `collector/data/raw/<model>/`.
2. From the repo root run `./demo_ui/run_demo.sh`. It creates `demo_ui/.venv`, installs the requirements and opens http://localhost:8501.
3. Test mode is on by default (fake judge, no cost). For real detection untick it and set `GEMINI_API_KEY` in `collector/.env`. Never commit that file.
4. On "Check a chatbot", pick a model, click "Ask the chatbot six questions", then "Check chatbot". Register a chatbot first to see the drift check.

## Check a chatbot from the command line

Run from `agent/`:

```
python check_chatbot.py register --deployment bank-support --model llama3.1-8b --persona BK1 --samples 4
python check_chatbot.py check --deployment bank-support --domain compliance
python check_chatbot.py check --deployment bank-support --swap-to llama3.2-3b
python check_chatbot.py identify --model gemma3-4b --persona P13 --domain risk
```

Add `--replay` to use collected answers instead of calling a model (free). Run `agent/run_all_tests.sh` for the automated tests.

## Model cards

Once a model is identified, the system attaches a model card for the domain the user picks. Each card says what that model means for a bank, in four domains:

| Domain | What it covers |
|---|---|
| Compliance | Licence and usage rules |
| Governance | How the model is approved and kept under review |
| Evaluation | What has been measured about it |
| Risk | Known risks (accuracy, data leakage, misuse) |

**Coverage:** 17 models, with a card in every domain (68 cards).

| Family | Models |
|---|---|
| Claude | Haiku 4.5, Haiku 5.5, Sonnet 5.5 |
| Gemini | 3.1 Pro, 3.8 Flash |
| Gemma | 3 1B, 3 4B |
| GPT | 5.6 Luna, 5.6 Terra, 6 Luna, 6.1 Terra |
| Llama | 3.1 8B, 3.2 1B, 3.2 3B |
| Qwen | 2.5 3B, 3 8B, 3.5 9B |

**How cards work**
- Every value has a source link and a retrieval date. Missing information is recorded as "Not disclosed", never guessed.
- Each field is filled by research (looked up once per model), the licence library (`collector/licences.yaml`), the organization (entered by the bank), or the system (produced at run time).
- If the exact version has no card, the system falls back to the family, then the developer. Family-level fields can be shown with a "not confirmed" label.
- Files: `cards/data/<domain>/<model>.yaml`, field definitions in `cards/fields/`.
- Tools: `cards/new_model.py` creates blank cards for a new model, `cards/check_cards.py` checks all cards (run it before every commit), and `cards/show_card.py` prints a model's cards.

Cards are drafts from public sources and should be reviewed by a person before anyone relies on them.


## Add a new model

1. Run the collector for the model to collect its answers. That creates its profile, so the identifier can recognize it next time. The agentic harness needs no retraining.
2. Write its model cards (one per domain) from the model's official documentation, and run `cards/check_cards.py`.
3. Rerun the tests. More models change how the sibling and floor checks behave, so earlier results can shift.
4. LoRA and the random forest only learn the new model after retraining, and a person reviews each new candidate before it goes live.

Until a model is added, it is reported with the version Unknown (and the family too if its family is not known).

## Team contributions

| Person | Contributions |
|---|---|
| Pragya Chaturvedi | Agentic harness, data collection script, model card checks and fixes, tests and writeup, README |
| Tiana Kayemba | Collector, agentic harness co-development and testing, fingerprint data (Llama 3.1 8B, Llama 3.2 3B, Gemma 3 4B, Claude), domain cards and licence library, model cards for all 17 models |
| Sarah Khalaf | Gemini 3.1 Pro, Gemma 3 4B and GPT-5.6 data, LoRA notebooks, installable package, demo run script fixes, demo |
| Mahak Mishra | Qwen3.5 9B and Qwen3 8B data, LoRA fine-tuning (v1 and v2), Streamlit demo UI (checker and register pages), README |
| Aayush Patel | Combined system: FastAPI backend, training orchestrator, release/publish/rollback tools, research dashboard, RF/Harness v2 and v3, random forest preprocessing, repo consolidation |
| Joshua Ramnauth | Random forest training and retraining, LoRA retraining with Claude and GPT data, threshold-calibration experiment, fingerprint data, RF checksum fix |

## References

- Pasquini, Kornaropoulos, Ateniese. LLMmap: Fingerprinting for Large Language Models. USENIX Security 2025. arXiv:2407.15847.
- Chen, Zaharia, Zou. How is ChatGPT's Behavior Changing over Time? arXiv:2307.09009.
- Mitchell et al. Model Cards for Model Reporting. FAT* 2019. arXiv:1810.03993.
- Zheng et al. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS 2023. arXiv:2306.05685.
