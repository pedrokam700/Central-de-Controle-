"""Static source preservation and gate scope. No agent/updater/engine imports."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASE = 'db3cb5b58c99bcf86c44b671280cb42f7dd31d4c'
BRANCH = 'work/ames-lab-entry-p01-p03-p06-20261117'
ALLOWED = {
 # Narrow reuse identity/duplicate fixes and guard coverage.
 'ames/agent/repair_3012.py',
 'scripts/agent-local-sn-operator-evidence.test.py',
 # Evidence projection and visible cells in the existing reuse table.
 'ames/agent/canonical.py',
 'ames/console-wave3-views.mjs',
 'ames/data/canonical.mjs',
 'scripts/ames-sync.test.mjs',
 'scripts/agent-performance-equivalence.test.py',
 'scripts/fixtures/reuse-timeline.mjs',
 'ames/agent/process_r11.py',
 'scripts/ames-console.test.mjs',
 'scripts/ames-trace-status.test.mjs',
 # Exact component mode scope, pinned by the installation source contract.
 # Reuse taxonomy and contextual recovery reviewed for the 02/12 delivery.
 'ames/agent/partial_retry.py',
 'ames/agent/source_capture.py',
 'ames/agent/trace_3012_enrichment.py',
 'ames/agent/trace_auto_resume.py',
 'ames/console-specialized-views.mjs',
 'ames/data/failure-taxonomy-rules.mjs',
 'ames/data/failure-taxonomy.mjs',
 'ames/factory-engine/config/failure_taxonomy.json',
 'ames/factory-engine/config/familias_falhas.json',
 'ames/factory-engine/core/failure_taxonomy.py',
 'scripts/agent-source-capture.test.py',
 'scripts/agent-trace-auto-resume.test.py',
 'scripts/agent-trace-target.test.py',
 'scripts/ames-failure-taxonomy.test.mjs',
 'ames/agent/agent_3012_patch.py',
 'ames/agent/agent_entry.py',
 'ames/agent/agent_hardened_entry.py',
 'ames/agent/engine_bridge.py',
 'ames/console-sn-material-investigation.mjs',
 'ames/console-i18n.mjs',
 'ames/factory-engine/ames/tela_2114.py',
 'ames/factory-engine/ames/tela_3074.py',
 'ames/factory-engine/core/temporal_3074.py',
 'scripts/ames-clean-v3.test.mjs',
 'scripts/agent-component-history.test.py',
 'scripts/install98/browser-component-history.py',
 'ames/agent/store.py',
 'scripts/agent-canonical.test.py',
 'ames/agent-client.mjs',
 'ames/console-view.mjs',
 'scripts/install98/browser-3028-replay.py',
 'ames/collection-status.mjs',
 'ames/console-reading-period.mjs',
 'ames/data/reuse-analysis.mjs',
 'ames/data/reuse-cohorts.mjs',
 'ames/failure-group-evidence.mjs',
 'ames/reading-period-controller.mjs',
 'scripts/ames-agent.test.mjs',
 'scripts/ames-performance-equivalence.test.mjs',
 'scripts/ames-reading-period.test.mjs',
 'scripts/ames-experience.browser.mjs',
 'scripts/ames-reuse-cohorts.test.mjs',
 'ames/console-failure-evidence.mjs',
 'ames/console-monitor-runtime.mjs',
 'scripts/ames-failure-occurrence-evidence.test.mjs',
 'scripts/ames-history-origin-choice.test.mjs',
 'scripts/ames-sn-contract.test.mjs',
 'ames/agent/comment_provenance_3028.py',
 'ames/agent/ames_3012_live.py',
 'ames/agent/ames_3012_strategy.py',
 'ames/factory-engine/ames/navigation.py',
 'ames/factory-engine/tests/test_pr70_2114_tab_recovery.py',
 'ames/console-improvements.css',
 'ames/console-reuse-cohorts.mjs',
 'ames/console-reuse-history-timeline.mjs',
 'ames/console-sn-repair-evidence.mjs',
 'ames/data/reuse-history-timeline.mjs',
 'scripts/install98/period-3028.test.py',
 'scripts/ames-reuse-event-timeline.test.mjs',
 'scripts/ames-reuse-timeline.browser.mjs',
 'scripts/ames-integration-worker.browser.mjs',
 'AGENTS.md','tools/ames-workstation/check_install_path.py',
 'tools/ames-workstation/01_INSTALAR_UMA_VEZ.bat','tools/ames-workstation/09_REPARAR_DEPENDENCIAS_CLEAN.bat',
 # PR98 integrated delivery: eight already reviewed support/doc paths from ab81dd98.
 'docs/ames/audits/PR98_MATRIZ_CONTINUIDADE_INSTALACAO_20261119.md',
 'docs/ames/homologation/PR98_ATUALIZACAO_SUPERVISIONADA_OPPO_20261119.md',
 'scripts/agent-package-contract.test.py',
 'scripts/ames-pr69-complete-package.test.mjs',
 'scripts/install98/IDENTIFICAR_CENTRAL_8765_READONLY.ps1',
 'scripts/install98/assisted-preflight.test.ps1',
 'scripts/install98/port-identification.test.ps1',
 'tools/ames-workstation/00_CONFERIR_ATUALIZACAO.bat',

 'scripts/install98/complete-archive.py','scripts/install98/archive-dependencies.test.py','scripts/install98/delivery-gate.py',
 'scripts/install98/firebase-lab-inputs.json','scripts/install98/auth-fixture.py',
 'scripts/build-static.mjs','scripts/install98/offline-assets.test.py','scripts/install98/browser-dependencies.json','vendor/browser/manifest.json','vendor/browser/firebase/10.8.0/firebase-app.js','vendor/browser/firebase/10.8.0/firebase-auth.js','vendor/browser/firebase/10.8.0/firebase-firestore.js','vendor/browser/firebase/10.8.0/LICENSE.txt','vendor/browser/sheetjs/0.20.3/xlsx.full.min.js','vendor/browser/sheetjs/0.20.3/LICENSE.txt',
 'ames/agent/agent.py','scripts/install98/static-mime.test.py',
 'scripts/install98/full-entry.test.py','scripts/install98/full-switch.py','scripts/install98/nine-screen-probe.py','tools/ames-workstation/01_TROCAR.bat','tools/ames-workstation/01_TROCAR_PARA_PR69_NOVA.bat',
 'tools/ames-workstation/TROCAR_PARA_PR69_NOVA.ps1','tools/ames-workstation/START_LOCAL_CANDIDATE.ps1',
 # PR98: actual isolated Windows installation proofs and narrowly authorized transfer fix.
 '.github/workflows/ames-windows-installation.yml','scripts/install98/dependencies.json','scripts/install98/prepare.py','scripts/install98/containment.ps1','scripts/install98/integration.py','scripts/install98/transfer-red.test.py','scripts/install98/rollback-probe.ps1','scripts/install98/source-contract.test.py','docs/ames/handoffs/PR98_INSTALACAO_WINDOWS_20261118.md','tools/ames-workstation/SAFE_STATE_TRANSFER.py',
 'scripts/build-integrated-candidate.py','scripts/verify-complete-candidate.py','scripts/candidate97-source.test.py','scripts/candidate97-artifact.test.py','scripts/candidate97-ci-gate.py','scripts/audit/package-source-inventory.py','scripts/ames-candidate-legacy-port-guard.test.mjs','.github/workflows/ames-complete-candidate.yml','docs/ames/packaging/CANDIDATA_INSTALACAO_FUTURA_20261118.md','docs/ames/audits/PR97_PACOTE_COMPLETO_20261118.md','docs/ames/handoffs/PR97_CANDIDATA_COMPLETA_20261118.md',
 'scripts/audit/package-source-inventory.py',
 'docs/ames/audits/CONSOLIDACAO_EEDACC65_PR96_20261118.md',
 'tools/ames-lab/generation_reconcile.py', 'tools/ames-lab/p08_profile.json', 'scripts/fixtures/p08_generations.py', 'scripts/agent-p08-generation.test.py', 'scripts/agent-p08-preservation.test.py', 'scripts/agent-p08-native-readers.test.py', '.github/workflows/ames-p08-generations.yml', 'docs/ames/audits/PR96_P08_GENERATIONS_20261118.md', 'docs/ames/handoffs/PR96_P08_G6_20261118.md',
 'scripts/agent-p04-preservation.test.py',
    'tools/ames-lab/windows_preflight.py', 'tools/ames-lab/p04_profile.json',
    'tools/ames-lab/p04_windows_wheels.json', 'scripts/agent-p04-compatibility.test.py',
    'scripts/agent-p04-ci.py', 'scripts/agent-p04-preservation.test.py',
    '.github/workflows/ames-p04-windows-preflight.yml',
    'docs/ames/audits/PR95_P04_WINDOWS_20261118.md',
    'docs/ames/handoffs/PR95_P04_WINDOWS_20261118.md',
    'tools/ames-lab/synthetic_deidentify.py', 'tools/ames-lab/p02_profile.json',
    'scripts/fixtures/p02_state.json', 'scripts/fixtures/p02_installation.py',
    'scripts/agent-p02-deidentification.test.py', 'scripts/agent-p02-projection.test.py',
    'docs/ames/audits/PR94_P02_AUDITORIA_20261117.md',
    'docs/ames/handoffs/PR94_P02_SINTETICO_20261117.md',
    'docs/ames/audits/PR93_LAB_VALIDATION_20261117.json',
    'ames/agent/lab_entry.py', 'scripts/agent-lab-isolation.test.py',
    'scripts/agent-lab-preservation-static.test.py',
    '.github/workflows/ames-lab-isolation.yml', '.github/workflows/ames-lab-existing-regressions.yml',
    'netlify.toml', 'vercel.json', 'docs/ames/audits/PR93_LAB_P01_P03_P06_20261117.md',
    'docs/ames/handoffs/PR93_ENTRADA_LAB_P01_P03_P06_20261117.md',
    'docs/ames/homologation/LAB_SYNTHETIC_ENTRY.md',
    'docs/ames/homologation/HOMOLOGACAO_OFFLINE_0539_PR90_20261117.md',
    'docs/ames/homologation/OFFLINE_GATES_TEMPLATE.json',
}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


class LabSourcePreservation(unittest.TestCase):
    def test_exact_base_ancestry_and_closed_change_scope(self):
        subprocess.run(['git','merge-base','--is-ancestor',BASE,'HEAD'],cwd=ROOT,check=True)
        changed=set(git('diff','--name-only',BASE,'HEAD').splitlines())
        self.assertLessEqual(changed,ALLOWED)
        self.assertIn('ames/agent/lab_entry.py',changed)

    def test_every_preexisting_runtime_engine_ui_launcher_blob_is_identical(self):
        def entries(ref):
            result={}
            for row in git('ls-tree','-r',ref).splitlines():
                identity,path=row.split('\t',1)
                if path not in ALLOWED:result[path]=identity
            return result
        self.assertEqual(entries(BASE),entries('HEAD'))
        self.assertEqual(hashlib.sha256((ROOT/'ames/agent/agent.py').read_bytes()).hexdigest(), 'd676522bb43fbf0f12d80180f8012923fecf080103c8da3311cc6b9cbe953d96', 'Reviewed all-mode 3028 entry and static MIME')
        for path in ('ames/agent/update_candidate.py',
                     'tools/ames-workstation/START_AGENT_CANONICAL.ps1',
                     'tools/ames-workstation/KEEP_AGENT_RUNNING.ps1','sw.js'):
            self.assertEqual(git('rev-parse',BASE+':'+path),git('rev-parse','HEAD:'+path))

        self.assertEqual(hashlib.sha256((ROOT/'ames/agent/agent_entry.py').read_bytes()).hexdigest(), 'd0f130947b3d80c7c05f721cc744a8d4d3fc45d22c58aae4521511efe445a5b2')

        self.assertEqual(hashlib.sha256((ROOT/'ames/agent/process_r11.py').read_bytes()).hexdigest(), '68ebe62b929982b396286938f2eae651dd7e5cb4d4c8f64a2c371d722b7f66fa')

        self.assertEqual(hashlib.sha256((ROOT/'ames/agent/engine_bridge.py').read_bytes()).hexdigest(), 'eabf2f4b0f338cc424fb49e04ea06cbc014d5e61e57e82d53841a79eba34e6c9')

        self.assertEqual(hashlib.sha256((ROOT/'ames/agent/agent_hardened_entry.py').read_bytes()).hexdigest(), '8c96d8409f9e551667851b3eb5dc9a02dc0ee275d0e505cf3bf83f5e5f3224a9')

    def test_lab_entry_cannot_import_operational_chain(self):
        source=(ROOT/'ames/agent/lab_entry.py').read_text()
        tree=ast.parse(source)
        modules={alias.name for node in ast.walk(tree) if isinstance(node,ast.Import) for alias in node.names}
        modules|={node.module for node in ast.walk(tree) if isinstance(node,ast.ImportFrom)}
        self.assertEqual(modules,{'__future__','errno','hashlib','json','os','pathlib','re','sqlite3','stat','sys'})
        for node in ast.walk(tree):
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Name):
                self.assertNotIn(node.func.id,{'exec','eval','compile','__import__'})
        for forbidden in ('ThreadingHTTPServer','ensure_token','discover_engine','recover_jobs()','NetworkGuardian('):
            self.assertNotIn(forbidden,source)

    def test_physical_gates_and_independent_blockers_remain_pending(self):
        receipt=json.loads((ROOT/'docs/ames/homologation/OFFLINE_GATES_TEMPLATE.json').read_text())
        self.assertEqual(receipt['physical'],'PENDING')
        self.assertFalse(receipt['execution_authorized']);self.assertFalse(receipt['performed'])
        self.assertTrue(all(g['status']=='PENDING' for g in receipt['gates']))
        self.assertEqual(set(receipt['blockers']),{'P02','P04','P05','P07','P08'})
        self.assertEqual(set(receipt['synthetic_lab_entry_corrections']),{'P01','P03','P06'})

    def test_automatic_preview_disabled_before_branch_publication(self):
        config=json.loads((ROOT/'vercel.json').read_text())
        self.assertIs(config['git']['deploymentEnabled'][BRANCH],False)
        self.assertIs(config['git']['deploymentEnabled']['main'],False)
        self.assertIn('[context."'+BRANCH+'"]\n  ignore = "exit 0"',(ROOT/'netlify.toml').read_text())


if __name__=='__main__':unittest.main()
