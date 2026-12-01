"""Repair only byte-proven line-ending changes to shipped F4 RF v2 files.
Run from repo root: python repair_rf_f4.py [--apply]
Without --apply, report only. Never change manifest hashes or retrain.
"""
import argparse
import hashlib
from pathlib import Path

EXPECTED = {'system/datasets/collector_raw/agentic-2026-11-26/README.md': 'a413fc013f743dd5cea9034052b80ebda038a42079dd7b72822a31dfbc85f9c5', 'system/datasets/collector_raw/agentic-2026-11-26/manifest.json': '641ab124ef8d0e6f5da6aa9504045ade355266e2e88a4f9363d3377ae830f78e', 'system/datasets/collector_raw/agentic-2026-11-26/raw/claude-haiku-4.5/fingerprint_v0.jsonl': '714d184f63456552a89888f5d6d915f6e2ca24bcc2fa3364f4033693beecff64', 'system/datasets/collector_raw/agentic-2026-11-26/raw/claude-haiku-5.5/fingerprint_v0.jsonl': 'fb309f911488b7f645782b263392f40737819bd3b7325c12900ec4c153d6adf3', 'system/datasets/collector_raw/agentic-2026-11-26/raw/claude-sonnet-5.5/fingerprint_v0.jsonl': 'd134ea9dfad6fa98564cd1c8dbe066d8af9f2689817b9e801c513cd693dadf1d', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gemini-3.1-pro/fingerprint_v0.jsonl': '9eacca5bc146484bae9ca43421d4135f2b91dabaf69617e20326d9dc93cc84a9', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gemini-3.1-pro/training_v1.jsonl': '645a8ff2b6d73fbe7a78a748818b68c0148158b0bacfe35fb2004718259f97ef', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gemini-3.8-flash/fingerprint_v0.jsonl': '0c40978b32ecf106328df059a41518bb7eb0ed485fdc0f7674461d6591a71e1e', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gemini-3.8-flash/training_v1.jsonl': 'ed53f073dbb72c53cfdf497eb1eff8235a5a658a3f27eefeeb55315208e894b9', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gemma3-1b/fingerprint_v0.jsonl': 'a3929f1df8471eee4a2e7dca6877e30ecfa791b36e8d632e7333144f61c6ef32', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gemma3-4b/fingerprint_v0.jsonl': '960e699524fb7f30fd0de250bb8b97a4efd7bb7ae7516101eba205eb166ab9c2', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gpt-5.6-luna/fingerprint_v0.jsonl': '557d816336a7a6f381adaa2eb06db31e18c93c271a0de7905647530d3025b4f5', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gpt-5.6-terra/fingerprint_v0.jsonl': 'a6ace7807bc9857cd48b4d8ef97ac2e60a00514a62e5cc8e08b3aef70239adcd', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gpt-6-luna/fingerprint_v0.jsonl': '26a7a1ef4ec1e76efb87b53513e7d4f6a7c11b11a913b7278f2cf9f70693ee4d', 'system/datasets/collector_raw/agentic-2026-11-26/raw/gpt-6.1-terra/fingerprint_v0.jsonl': '67ecea992157236eff9222010e6408f5a363b6d08ef007d664481a050b724871', 'system/datasets/collector_raw/agentic-2026-11-26/raw/llama3.1-8b/fingerprint_v0.jsonl': 'a6ac63fca21b380f3dd3ffcf0372bd53972d55066c0136a8341b7bbf6722a5b8', 'system/datasets/collector_raw/agentic-2026-11-26/raw/llama3.1-8b/training_v1.jsonl': '332738b8847aefae9257d578e5ecd420af81a453ad037587c38c9409567fb683', 'system/datasets/collector_raw/agentic-2026-11-26/raw/llama3.2-1b/fingerprint_v0.jsonl': 'd546061fb7dd634e9f1b62bde82bbbdc83ef40161169e28937b4f3a5f14c7019', 'system/datasets/collector_raw/agentic-2026-11-26/raw/llama3.2-3b/fingerprint_v0.jsonl': '1a5abde12665215f4d44471b02ad9a1d6f04a371f66afd3a3a5f2df729e467cb', 'system/datasets/collector_raw/agentic-2026-11-26/raw/llama3.2-3b/training_v1.jsonl': 'ad69c3e60636403d075dc26875640ee159c6c046de2fe7de06496a0ad3ac5bc8', 'system/datasets/collector_raw/agentic-2026-11-26/raw/qwen2.5-3b/fingerprint_v0.jsonl': '36991d31866bc7fc6835cc5341491feee51055cbae33e9dd96b8810e03ba585b', 'system/datasets/collector_raw/agentic-2026-11-26/raw/qwen3-8b/fingerprint_v0.jsonl': '320125cbb5de5c334953bf414ba50037370354a340a44e0ec08ac0bbcc44f922', 'system/datasets/collector_raw/agentic-2026-11-26/raw/qwen3.5-9b/fingerprint_v0.jsonl': '0ade2e7e47b5321c57808fc085ccccea0fa849519505189832191c7be9b49aef', 'system/datasets/collector_raw/agentic-2026-11-26/splits/rf_panel_v1/calibration.jsonl': 'd0ed04632fb81ea5b32477db35e9e0e5294d6d561a0cd12cf3d9c59da1bd7e38', 'system/datasets/collector_raw/agentic-2026-11-26/splits/rf_panel_v1/excluded.jsonl': '62dd979174fbbebc99d5edd83a7794b12a07f3a46e8fea5487104c7e713250bf', 'system/datasets/collector_raw/agentic-2026-11-26/splits/rf_panel_v1/split_manifest.json': '52b66288d9c599743a49e3db7a0666fd3bb77943b70c27de59278be5cf30024e', 'system/datasets/collector_raw/agentic-2026-11-26/splits/rf_panel_v1/test.jsonl': '82adb24eeaf546d0cefc98bafb6d1eb5f4fde1b4fd3b725ab53a7ad2f5af1185', 'system/datasets/collector_raw/agentic-2026-11-26/splits/rf_panel_v1/train.jsonl': 'e39f7237543e4324419f9cd54c0495e8826365dd40ec38396951f9ce25a1aaad', 'system/datasets/collector_raw/agentic-2026-11-26/splits/rf_panel_v1/validation.jsonl': '8cdb1996760de278348a744bedc50ed00c8859244c39d0997ba0eb415df95aad', 'system/fingerprinting/adapters/rf_features.py': '813c1dc1e7ae28284f2d1d55d246d88423a3c9e017ca93c78f51e4e381fbd23c', 'system/fingerprinting/adapters/rf_panel_features.py': '25d912e7bfda13fd4c9ef65526687f39269fcd81af4ab4f6d64d31d3783f40cd', 'system/models/random_forest/v2/base_text_features.py': '813c1dc1e7ae28284f2d1d55d246d88423a3c9e017ca93c78f51e4e381fbd23c', 'system/models/random_forest/v2/classifier.joblib': '9a6fa6e6a90adba60230f91d91c2e0a11f05a9237cbdf0fc447b5a0f96626af4', 'system/models/random_forest/v2/feature_extractor.py': '25d912e7bfda13fd4c9ef65526687f39269fcd81af4ab4f6d64d31d3783f40cd', 'system/models/random_forest/v2/feature_manifest.json': '64ba5f06cb5ac94546631029b9a506a56cb548bff9abc71207851fdf6a935293', 'system/models/random_forest/v2/manifest.json': '5643153834f6481b2eb92fbbab7be14900d7312d8e723dc8781deb36f22d3040', 'system/models/random_forest/v2/validation_report.json': 'd827332e86095fc61bad77b7cda5695c391cf56bef3e908597f3a68854357e9d', 'system/reports/rf_panel_experiment/six_probe_selection.json': 'f106d2dbd163747bdb2ce13268b6f48942d016576aa60e6fa34c581efdc776a6'}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    root = Path.cwd().resolve()
    repairs = []
    blocked = []
    unchanged = 0
    for name, expected in EXPECTED.items():
        p = root / name
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root):
            blocked.append(name + ' (missing or unsafe path)')
            continue
        original = p.read_bytes()
        if sha(original) == expected:
            unchanged += 1
            continue
        # Only known text files, and only if the result exactly matches F4.
        if p.suffix in {'.json', '.jsonl', '.py', '.md', '.yaml', '.yml'}:
            lf = original.replace(b'\r\n', b'\n')
            for candidate in (lf, lf.replace(b'\n', b'\r\n')):
                if sha(candidate) == expected:
                    repairs.append((p, original, candidate))
                    print('LINE ENDINGS:', name)
                    break
            else:
                blocked.append(name + ' (non-line-ending difference)')
        else:
            blocked.append(name + ' (binary difference)')
    print(f'Exact matches: {unchanged}; repairable: {len(repairs)}; blocked: {len(blocked)}')
    for name in blocked:
        print('BLOCKED:', name)
    if blocked:
        print('No changes made. Review differences against the original F4 ZIP.')
        return 2
    if not args.apply:
        print('Dry run only. Run again with --apply to restore exact original bytes.')
        return 0
    for p, original, candidate in repairs:
        if p.read_bytes() != original:
            print('File changed during repair; stopped:', p)
            return 2
        p.write_bytes(candidate)
    print('Restored exact F4 bytes for', len(repairs), 'files.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
