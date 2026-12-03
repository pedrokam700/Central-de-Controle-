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
   'ames/console-sn-repair-evidence.mjs': '9ccaf84a438087eb25a80879acf37a3ff9153774f1f8a0dfd2ffa37376f8e12b',
   'ames/agent/repair_3012.py': '57c8f6c71bda9af0fe86c458421c6be24f17148ceaa5d08aa6b33adc282e4458',
   'tools/ames-lab/p08_profile.json': 'b04e56e815beeb6042a22ae2419059bac92eb17729d24cb7cf8c3cdea89c1ab1',
   'ames/data/reuse-history-timeline.mjs': 'e9589bcab3155cf8f6d9cc228e5d07828c6b7088b5fee31f7b6a0e7bcf7aaf67',
   'ames/data/canonical.mjs': 'f94093509f894e8aed8e5a412afcfe8f69513cf3cd464d27a480982770e1f705',
   'ames/console-wave3-views.mjs': 'fbf06b64923d1bd7fcc3b27fdc3ad69c16c2bf1edfc7b455ada4f71e3f67baab',
   'ames/agent/canonical.py': '502f5ef974ddb81607eea9b30ff04a58f2b49d0ecadab5b28ab7916c9a56ce0e',
   'ames/agent/process_r11.py': '68ebe62b929982b396286938f2eae651dd7e5cb4d4c8f64a2c371d722b7f66fa',

   'ames/agent/partial_retry.py': '4d09332dfa9dbfbefcf76b9e617b5cc7e4ba979c16417ebe059484cda1a8b0d6',
   'ames/agent/source_capture.py': '4d0e015fca2cb0ee51f52eb03bf4bb010372a3fed53a00d000f4ec7941136bf3',
   'ames/agent/trace_3012_enrichment.py': '3e3fe8c9cee23d0b33b1e597b2f7a6d4f7abd13abbe9bb94e3f0192a160cced0',
   'ames/agent/trace_auto_resume.py': 'a8a9ab38cafe9475d6251849d6476ab5f9305f31ac03e5b5ba6f599d997aee7f',
   'ames/console-specialized-views.mjs': '1fc8b857f434dbbceff33b1062b844403fbf6021741d0b6df42a88fa73e388fb',
   'ames/data/failure-taxonomy-rules.mjs': '753dff58ba567f63b35d4d77b9a2e0418a01b8b251e73f255129889902f771d4',
   'ames/data/failure-taxonomy.mjs': 'cdaacd095d863d71ce918198f3f9aeb445fa25e87f6585328278411466876382',
   'ames/factory-engine/config/failure_taxonomy.json': '49e8f8b6b6c1ce85e3f559da155eb0754ae02c6ae7482fe4acf2f2fb314a1812',
   'ames/factory-engine/config/familias_falhas.json': '534d8ba7097f3b02b0520511e35ec05ee9e6dd4d57908ef6bc3fe84c345a3202',
   'ames/factory-engine/core/failure_taxonomy.py': '65aad6fcf142104c8bb8f3da809371aafec596a178e8585698a089ab1105679a',
   'ames/agent/agent_hardened_entry.py': '8c96d8409f9e551667851b3eb5dc9a02dc0ee275d0e505cf3bf83f5e5f3224a9',
   'ames/agent/agent.py': 'd676522bb43fbf0f12d80180f8012923fecf080103c8da3311cc6b9cbe953d96',
   'ames/console-i18n.mjs': '676f0c7939b0b20efa7acd782891d5421eaf647c05df20276b1726fe2ff1415a',
   'ames/agent/agent_3012_patch.py': '65b295ad37f00cec72a01a8577173855083db8635e0eefa8f5d98b280a75225d',
   'ames/agent/agent_entry.py': 'd0f130947b3d80c7c05f721cc744a8d4d3fc45d22c58aae4521511efe445a5b2',
   'ames/agent/engine_bridge.py': 'eabf2f4b0f338cc424fb49e04ea06cbc014d5e61e57e82d53841a79eba34e6c9',
   'ames/console-sn-material-investigation.mjs': '6326f4cafa42e95633d769b7fa600e7b58e16511ebdec5417980471b1ff77c3f',
   'ames/factory-engine/ames/tela_2114.py': 'a72f8370c38e72c31541f40de68df1b9bdb8b98be491b4ba8fdada14bd699e78',
   'ames/factory-engine/ames/tela_3074.py': '4f4ae5d1b1dbbbe208a7d34183a9585adad7fb5096cbe32c4ac0d3ef1490556b',
   'ames/factory-engine/core/temporal_3074.py': 'abeefbaad2d81cd56a76bbdb8107816236c065b27226a0b1a194bd06275326cd',
   'ames/console-monitor-runtime.mjs': '9fe84d42c2ae52aec5ad2f62f25dd39e4ae120aa6848c41f13797052be702509',
   'ames/console-failure-evidence.mjs': 'b14a1ee6d74a7d3c7fa504b4febd7b4e3041181d817db5839c1f836f8c1bb947',
   'ames/reading-period-controller.mjs': '09901186a781753b2cb9cfdaa5b870042b91a2404709b7b907b6290c666c9047',
   'ames/failure-group-evidence.mjs': '9ceaf2b08ca872aee9d9f041edbe47c6a8e89f2600e9ddcc3c45a275b1e50e56',
   'ames/data/reuse-cohorts.mjs': '49a9f75d8a0c0853b3f37937fd1736658d2cb3e663be77e1c111e1a2ac9b8ce7',
   'ames/data/reuse-analysis.mjs': '046b7a9dfa4ddc428ce8dcec44e84f71af8befccb146d7db932b0726785495d5',
   'ames/console-reuse-history-timeline.mjs': '59f80ce75655156b51f3a35d1d72a005cddbe93375ef7b65ad2ebe8f4424a866',
   'ames/console-reuse-cohorts.mjs': 'd91fbd94b056b8043700e41d1daa5adc8229e1ce715c826d9051d4c3ed969f3e',
   'ames/console-reading-period.mjs': '4fcb107da0cd61c63e5215f08d64765bf65cb631b5114fb1c83549ad72c48128',
   'ames/collection-status.mjs': '493e504ead175e3b875ea2535678f826b28037ef672e1d043a2896b2df19e8ed',
   'ames/agent/store.py': 'df74d6af848f70231fbb0f36051e21931a7b1648c402f9648e2c926fc425d929',
   'ames/agent/comment_provenance_3028.py': '13f80663338935b678b6622de245b8d490a29df873d161bdfc64de248a8720d5',
   'ames/agent-client.mjs': 'f355dc3032755b965991a3df9677cea64b9a26c11d22468c292cd87690326b21',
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
