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

**Stage 1** (change detection with hierarchical logistic regression) was built but is deferred. The prototype does not depend on it.

## Repository layout

Some folders live on separate branches until they are merged into `main`.

| Folder | What is in it | Branch |
|---|---|---|
| `collector/` | Collects model answers (`collect.py`, `models.yaml`, personas, raw data per model). | `main` |
| `cards/` | Model cards as YAML per model and domain (`cards/data/<domain>/<model>.yaml`), checker and scaffold scripts. | `main` |
| `agent/` | The agentic identifier: `check_chatbot.py`, `identify_api.py`, `card_lookup.py`, tests, `WRITEUP.md`. See `agent/README.md`. | `tiana-pragya/agentic-identifier` |
| `lora-finetuning/` | LoRA notebooks and README. | `joshua/lora-finetuning-retrain` |
| `system/` and `tests/` | Combined backend (FastAPI), training orchestrator, release/publish/rollback tools, research dashboard. | `aayush/combined-system` |
| `demo_ui/` | Streamlit demo (Model Change Monitor). | `sarah/run-demo-cert-fix` |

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

## Add a new model

1. Run the collector for the model to collect its answers. That creates its profile, so the identifier can recognize it next time. The agentic harness needs no retraining.
2. Write its model cards (one per domain) from the model's official documentation, and run `cards/check_cards.py`.
3. Rerun the tests. More models change how the sibling and floor checks behave, so earlier results can shift.
4. LoRA and the random forest only learn the new model after retraining, and a person reviews each new candidate before it goes live.

Until a model is added, it is reported with the version Unknown (and the family too if its family is not known).

## Limits

- Few models are profiled, so most chatbots in the wild are unseen. Close versions are hard to separate.
- Unseen-model detection is weak for the random forest (39% in RF v3).
- LoRA and random forest results come from small datasets, mostly closed-set. We have not tested on real deployed chatbots.
- Results depend on a judge API with quota limits, and the combined backend uses a mock judge.
- Model cards need a human check before anyone relies on them.
- Probing a chatbot you do not own raises consent and terms-of-service questions. Use it on chatbots you own or have permission to test.

## References

- Pasquini, Kornaropoulos, Ateniese. LLMmap: Fingerprinting for Large Language Models. USENIX Security 2025. arXiv:2407.15847.
- Chen, Zaharia, Zou. How is ChatGPT's Behavior Changing over Time? arXiv:2307.09009.
- Mitchell et al. Model Cards for Model Reporting. FAT* 2019. arXiv:1810.03993.
- Zheng et al. Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. NeurIPS 2023. arXiv:2306.05685.
