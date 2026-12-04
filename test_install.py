import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
spec=importlib.util.spec_from_file_location('installer',Path(__file__).with_name('install.py'))
i=importlib.util.module_from_spec(spec);spec.loader.exec_module(i)


class Packaging(unittest.TestCase):
    def test_install_writes_user_files_and_enables_service(self):
        with tempfile.TemporaryDirectory(dir='work') as temporary:
            home=Path(temporary).resolve();root=home/'share/quantumbridge';runtime=home/'runtime';runtime.mkdir()
            service=home/'systemd/quantumbridge.service';desktop=home/'applications/quantumbridge.desktop';osd=home/'bin/quantum-osd.py'
            root.mkdir(parents=True);(root/'quantumbridge.py').write_text('old working script')
            with patch.multiple(i,HOME=home,ROOT=root,SERVICE=service,DESKTOP=desktop,OSD=osd),patch.dict(os.environ,{'XDG_RUNTIME_DIR':str(runtime)}),patch.object(i,'run') as run:
                i.install()
            self.assertTrue(service.exists());self.assertTrue(osd.exists())
            self.assertIn(str(root/'quantumbridge-panel.py'),desktop.read_text())
            backup=list((root/'backups').glob('*/quantumbridge.py'))
            self.assertEqual(backup[0].read_text(),'old working script')
            self.assertIn(('systemctl','--user','enable','--now',i.UNIT),[c.args for c in run.call_args_list])

    def test_uninstall_preserves_audio_and_keeps_backups(self):
        with tempfile.TemporaryDirectory(dir='work') as temporary:
            home=Path(temporary).resolve();root=home/'share/quantumbridge';root.mkdir(parents=True)
            runtime=home/'runtime';runtime.mkdir();calls=home/'calls.txt'
            service=home/'service';desktop=home/'desktop';osd=home/'osd'
            backup=root/'backups/keep.txt';backup.parent.mkdir();backup.write_text('preserve')
            for p in (service,desktop,osd,root/'quantumbridge-panel.py'):p.write_text('installed')
            fixture='''import pathlib
SINKS=('game','chat')
def select_receiver():pass
def record(*args):
 with pathlib.Path(CALLS).open('a') as f:f.write(repr(args)+'\\n')
def command(*args):record(*args)
def pulse_snapshot():return {n:{'volume':{'l':{'value':32768},'r':{'value':32768}}} for n in SINKS}
class Audio:
 def __init__(self):self.nodes={n:{'info':{'params':{'Props':[{'channelVolumes':[1,1],'volume':.125}]}}} for n in SINKS}
 def resolve(self):pass
 def scalar(self,name,value):record('scalar',name,value)
'''
            (root/'quantumbridge.py').write_text('CALLS='+repr(str(calls))+'\n'+fixture)
            with patch.multiple(i,ROOT=root,SERVICE=service,DESKTOP=desktop,OSD=osd),patch.dict(os.environ,{'XDG_RUNTIME_DIR':str(runtime)}),patch.object(i,'run'):
                i.uninstall()
            self.assertTrue(backup.exists())
            self.assertFalse(service.exists());self.assertFalse((root/'quantumbridge.py').exists())
            log=calls.read_text()
            self.assertIn("'16384', '16384'",log)
            self.assertIn("'scalar', 'chat', 1.0",log)


if __name__=='__main__':unittest.main()
