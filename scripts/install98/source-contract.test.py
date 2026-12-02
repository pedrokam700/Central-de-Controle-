"""Installation changes must preserve the exact PR97 functional runtime."""
import ast,hashlib,pathlib,subprocess,unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
BASE='52efc38182401e708dd9f80c6c57a27e7b8726ab'
def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
class Source(unittest.TestCase):
 def test_exact_base_ancestry(self):subprocess.run(['git','merge-base','--is-ancestor',BASE,'HEAD'],cwd=ROOT,check=True)
 def test_runtime_changes_limited_to_reviewed_installation_period_and_history_files(self):
  frozen=['ames/','sw.js','index.html','app.js','styles.css','tools/ames-lab/']
  changed=git('diff','--name-only',BASE,'HEAD').splitlines()
  # Exact reviewed deltas for owned Home/OPC tabs and session-failure recovery.
  navigation_files = {
   'ames/agent/agent_hardened_entry.py': '8c96d8409f9e551667851b3eb5dc9a02dc0ee275d0e505cf3bf83f5e5f3224a9',
   'ames/agent/agent.py': 'd676522bb43fbf0f12d80180f8012923fecf080103c8da3311cc6b9cbe953d96',
   'ames/console-i18n.mjs': '676f0c7939b0b20efa7acd782891d5421eaf647c05df20276b1726fe2ff1415a',
   'ames/agent/agent_3012_patch.py': '70ba86a2a3fb1ef51e891d7b9351e407013a61e49aaa5bcf4587d63acbbd2758',
   'ames/agent/agent_entry.py': '57a3b91740a6df968cc1f8be2c1c95f693623b176b103cb5f7f650b18a59f627',
   'ames/agent/engine_bridge.py': '3e44b7dddb81ee65490c1c514d3ef5c5c651a85e1664e2f039c120b86f96ffbd',
   'ames/console-sn-material-investigation.mjs': '6326f4cafa42e95633d769b7fa600e7b58e16511ebdec5417980471b1ff77c3f',
   'ames/factory-engine/ames/tela_2114.py': 'a72f8370c38e72c31541f40de68df1b9bdb8b98be491b4ba8fdada14bd699e78',
   'ames/factory-engine/ames/tela_3074.py': '4f4ae5d1b1dbbbe208a7d34183a9585adad7fb5096cbe32c4ac0d3ef1490556b',
   'ames/factory-engine/core/temporal_3074.py': 'abeefbaad2d81cd56a76bbdb8107816236c065b27226a0b1a194bd06275326cd',
   'ames/console-monitor-runtime.mjs': '9fe84d42c2ae52aec5ad2f62f25dd39e4ae120aa6848c41f13797052be702509',
   'ames/console-failure-evidence.mjs': 'b14a1ee6d74a7d3c7fa504b4febd7b4e3041181d817db5839c1f836f8c1bb947',
   'ames/reading-period-controller.mjs': '09901186a781753b2cb9cfdaa5b870042b91a2404709b7b907b6290c666c9047',
   'ames/failure-group-evidence.mjs': '9ceaf2b08ca872aee9d9f041edbe47c6a8e89f2600e9ddcc3c45a275b1e50e56',
   'ames/data/reuse-cohorts.mjs': '8952d3a52d8746fc93ad6beed1288346b37b7043acf2a9664176672eca34f9d1',
   'ames/data/reuse-analysis.mjs': '046b7a9dfa4ddc428ce8dcec44e84f71af8befccb146d7db932b0726785495d5',
   'ames/console-reuse-history-timeline.mjs': '178221676670c26e88e0bb1dab6a669f82b1b53ef5ec6b78b272d9b335d79563',
   'ames/console-reuse-cohorts.mjs': 'ca2bf2b519589687391937ea53e5618f8c6d8459f43c74ab8016d52dae9a4007',
   'ames/console-reading-period.mjs': 'cb20b384fa01c5cd44e197f73d97dd164ecab04828d7bc3937e460aa45d7860c',
   'ames/collection-status.mjs': '4ff5f00f6996cba1b4b861943d9094df11576db97f4cc3e3683fb9e66c238223',
   'ames/agent/store.py': 'df74d6af848f70231fbb0f36051e21931a7b1648c402f9648e2c926fc425d929',
   'ames/agent/comment_provenance_3028.py': '0f8d48382a63da8ed4380d0863ad7585ab103ef16759a54a4eb60f533eac8031',
   'ames/agent-client.mjs': '7be9ab79907a819f84e7c5b3557b2aaf8cbb9b9f81d3ee1221d79582b88bfa2a',
   'ames/console-view.mjs': '4729a628a5dcb197994b48e502f5719f1d30b8da6fa1bca1575852772cc9e7dd',
   'ames/agent/ames_3012_live.py': '7b2e1cfb1905bb1d8b07a8fcabb70a5092e068c0711e8f0e322b8c71ccc4fdb3',
   'ames/agent/ames_3012_strategy.py': 'fbc70efbfc3fc8656d49052882c6d4a77768289fd5926c97ea084871f368e287',
   'ames/factory-engine/ames/navigation.py': '74d3d4249029099d75edbe1c3cbcae438e21952fb9d7e41de71a9b36f49f64fb',
   'ames/factory-engine/tests/test_pr70_2114_tab_recovery.py': '6373fd71728f045128f9d33dc6eb84aebc3dab99fbce3d4dd19e726c03ccac54',
  }
  for path, digest in navigation_files.items():
   self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),digest,path)
  self.assertFalse([p for p in changed if p not in navigation_files and p not in {'ames/console-improvements.css', 'ames/console-reuse-history-timeline.mjs', 'ames/agent/agent.py', 'ames/console-reuse-cohorts.mjs', 'ames/console-sn-repair-evidence.mjs', 'ames/data/reuse-history-timeline.mjs', 'ames/agent/comment_provenance_3028.py'} and any(p==x or p.startswith(x) for x in frozen)])
  before=git('show',BASE+':ames/agent/agent.py')
  old='        mime = mimetypes.guess_type(str(path))[0] or "application/octet-stream"'
  reviewed='        mime = "application/javascript" if path.suffix.lower() in {".js", ".mjs"} else (mimetypes.guess_type(str(path))[0] or "application/octet-stream")'
  self.assertTrue(before.index('    def _send_static(')<before.index(old)<before.index('    def _send_download('))
  self.assertEqual(git('show','150c32e025e8ba440b7d20d13a4f666dfb3289ae:ames/agent/agent.py'),before.replace(old,reviewed,1))
  self.assertIn(reviewed, (ROOT/'ames/agent/agent.py').read_text())
 def test_windows_synthetic_evidence_does_not_publish_the_candidate(self):
  workflow=(ROOT/'.github/workflows/ames-windows-installation.yml').read_text()
  authorization="contains(github.event.head_commit.message, '[operator-zip-authorized]')"
  for section in ('      - name: Transport only the exact archive installed and qualified on Windows',
                  '  qualified-delivery:'):
   self.assertIn(authorization,workflow.split(section,1)[1].splitlines()[1])
  self.assertIn('Preserve safe synthetic evidence',workflow)
 def test_local_history_startup_has_explicit_route_free_entry(self):
  # Native boot already proves the local app works without MES/WLAN.
  # Current entrypoints nevertheless unconditionally require the factory route.
  for name in ('TROCAR_PARA_PR69_NOVA.ps1','START_LOCAL_CANDIDATE.ps1'):
   source=(ROOT/'tools/ames-workstation'/name).read_text()
   self.assertTrue('[switch]$LocalOnly' in source,name+' lacks explicit local-history startup')
 def test_runtime_imports_not_added_to_transfer(self):
  tree=ast.parse((ROOT/'tools/ames-workstation/SAFE_STATE_TRANSFER.py').read_text())
  modules={a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names}
  modules|={(n.module or '').split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)}
  self.assertFalse(modules&{'agent','agent_entry','store','engine_bridge','socket','requests','urllib'})
 def test_kernel_proof_required_before_genuine_code_execution(self):
  s=(ROOT/'scripts/install98/containment.ps1').read_text();self.assertIn('KERNEL_DENIAL_NOT_PROVEN_NO_AGENT_MAY_START',s)
  self.assertIn("$fields['DestAddress'] -eq '198.51.100.1'",s);self.assertIn("$fields['ProcessID']",s)
  s=(ROOT/'scripts/install98/integration.py').read_text();self.assertLess(s.index("['kernel_deny_proven']"),s.index("sourceA=LAB"))
if __name__=='__main__':unittest.main()
