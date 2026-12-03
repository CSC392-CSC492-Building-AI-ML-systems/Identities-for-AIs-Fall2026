"""Regression checks for installing this project as <repo>/system/."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

SYSTEM = (Path(__file__).resolve().parents[2] / 'system')
REPO = SYSTEM.parent


class RepositoryRootLayoutTests(unittest.TestCase):
    def test_subsystem_files_are_contained_within_system(self):
        for name in ('TBD.md', 'README.md', 'catalog/models.json',
                     'models/registry.json', 'config/production.yaml',
                     'fingerprinting/eval_cli.py', 'run.py'):
            with self.subTest(name=name):
                self.assertTrue((SYSTEM / name).is_file())

    def test_config_launcher_works_from_parent_repo_root(self):
        call = subprocess.run(
            [sys.executable, 'system/run.py', 'config',
             'config/experiments/random_forest_only.yaml', '--require-ready'],
            cwd=REPO, capture_output=True, text=True, check=False,
        )
        self.assertEqual(call.returncode, 0, call.stderr)
        result = json.loads(call.stdout)
        self.assertTrue(result['valid_configuration'])
        self.assertTrue(result['readiness']['ready'])

    def test_test_launcher_isolates_live_credentials_and_storage(self):
        import tempfile
        from system.run import test_environment
        parent={'PATH':'keep-path','SYSTEM_JOB_FERNET_KEY':'private',
                'SYSTEM_DEV_AUTH_FILE':'live-auth.json','SYSTEM_JOB_DB_PATH':'live.sqlite3',
                'SYSTEM_SECRET_VAULT_DIR':'live-vault','SYSTEM_ENABLE_LEGACY_SYNC_LIVE':'1',
                'SYSTEM_ENABLE_EXPERIMENTAL_LORA':'1','FINGERPRINTING_DEPLOYMENTS_DIR':'live-deployments',
                'GEMINI_API_KEY':'private','OPENAI_API_KEY':'private','ANTHROPIC_API_KEY':'private',
                'GOOGLE_API_KEY':'private','System_Custom_Test':'ignore'}
        before=parent.copy()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);env=test_environment(parent,root)
            self.assertEqual(env,{'PATH':'keep-path','PYTHONDONTWRITEBYTECODE':'1',
                'SYSTEM_DEV_AUTH_FILE':str(root/'nonexistent_users.json'),
                'SYSTEM_JOB_DB_PATH':str(root/'jobs.sqlite3'),
                'SYSTEM_SECRET_VAULT_DIR':str(root/'vault')})
            self.assertFalse(Path(env['SYSTEM_DEV_AUTH_FILE']).exists())
        self.assertEqual(parent,before)

    def test_package_can_import_from_repo_root(self):
        call = subprocess.run(
            [sys.executable, '-c',
             'from system.fingerprinting.pipeline import FingerprintPipeline; print(FingerprintPipeline.__name__)'],
            cwd=REPO, capture_output=True, text=True, check=False,
        )
        self.assertEqual(call.returncode, 0, call.stderr)
        self.assertEqual(call.stdout.strip(), 'FingerprintPipeline')


if __name__ == '__main__':
    unittest.main()
