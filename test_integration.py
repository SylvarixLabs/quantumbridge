import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace

spec=importlib.util.spec_from_file_location('qb',Path(__file__).with_name('quantumbridge.py'))
qb=importlib.util.module_from_spec(spec);spec.loader.exec_module(qb)
qb.SINKS = ("test-game", "test-chat")


class Integration(unittest.TestCase):
    def test_receiver_discovery_pairs_hid_and_audio_using_the_serial(self):
        with tempfile.TemporaryDirectory(dir='work') as temporary:
            directory = Path(temporary)
            with self.assertRaises(RuntimeError):
                qb.discover_receiver(directory)
            path = directory / (qb.HID_PREFIX + 'TEST-123' + qb.HID_SUFFIX)
            path.touch()
            receiver, sinks = qb.discover_receiver(directory)
            self.assertEqual(receiver, path)
            self.assertEqual(sinks, tuple(
                f'alsa_output.{qb.HID_PREFIX}TEST-123-00.pro-output-{index}'
                for index in (0, 1)
            ))
            (directory / (qb.HID_PREFIX + 'TEST-456' + qb.HID_SUFFIX)).touch()
            with self.assertRaises(RuntimeError):
                qb.discover_receiver(directory)

    def test_atomic_state_roundtrip_and_zero_volume(self):
        with tempfile.TemporaryDirectory(dir='work') as temporary:
            path=Path(temporary)/'state.json'
            state=qb.State(path)
            self.assertIsNone(state.balance)
            with patch.object(qb,'publish'):
                state.update(Mock(balance=-100,master=0))
            state.flush(force=True)
            restored=qb.State(path)
            self.assertEqual((restored.balance,restored.master),(-100,0))
            self.assertFalse(path.with_name('state.json.tmp').exists())
            self.assertEqual(path.stat().st_mode & 0o777,0o600)

    def test_invalid_state_is_ignored(self):
        with tempfile.TemporaryDirectory(dir='work') as temporary:
            path=Path(temporary)/'state.json'
            for content in ('no JSON', '{"balance":NaN,"master":50}',
                            '{"balance":101,"master":50}',
                            '{"balance":0,"master":true}', '[]'):
                path.write_text(content)
                self.assertIsNone(qb.State(path).balance)

    def test_retry_absent_device_then_reconnect(self):
        state=Mock()
        session=Mock(side_effect=[FileNotFoundError('dongle absent'),
                                  RuntimeError('audio not ready'),KeyboardInterrupt])
        pause=Mock()
        with patch.object(qb,'publish') as publish:
            with self.assertRaises(KeyboardInterrupt): qb.run_daemon(state,session,pause)
        self.assertEqual(session.call_count,3)
        self.assertEqual(pause.call_count,2)
        self.assertEqual(publish.call_count,2)

    def test_saved_balance_keeps_current_desktop_master(self):
        audio=qb.Audio(Mock(balance=75,master=80))
        nodes={name:{'info':{'params':{'Props':[{'channelVolumes':[.125,.125],
                    'volume':1,'softMute':False,'softVolumes':[1.,1.]}]}}} for name in qb.SINKS}
        snapshot={name:{'volume':{'left':{'value':32768},'right':{'value':32768}}} for name in qb.SINKS}
        audio.nodes=nodes
        with patch.object(audio,'resolve'),patch.object(audio,'apply_balance'),patch.object(audio,'apply_master'),patch.object(qb,'pulse_snapshot',return_value=snapshot):
            audio.initialise()
        self.assertEqual(audio.master,50)
        self.assertEqual(audio.balance,75)
        audio.state.update.assert_called_once_with(audio)

    def test_partial_balance_failure_restores_both_gains(self):
        audio=qb.Audio()
        audio.nodes={name:{'info':{'params':{'Props':[{'channelVolumes':[1,1],'volume':1}]}}} for name in qb.SINKS}
        audio.balance=50
        with patch.object(audio,'resolve'),patch.object(audio,'scalar',side_effect=[None,RuntimeError('failed'),None,None]) as scalar:
            with self.assertRaises(RuntimeError):audio.apply_balance()
        self.assertEqual(scalar.call_args_list[-2].args,(qb.SINKS[0],1))
        self.assertEqual(scalar.call_args_list[-1].args,(qb.SINKS[1],1))

    def test_client_housekeeping_does_not_trigger_volume_queries(self):
        state=Mock(); audio=Mock(); selector=Mock(); subscriber=Mock()
        subscriber.poll.return_value=None
        key=SimpleNamespace(data='pulse')
        selector.select.side_effect=[[(key,None)],[(key,None)],KeyboardInterrupt]
        context=Mock();context.__enter__=Mock(return_value=selector);context.__exit__=Mock(return_value=False)
        with patch.object(qb,'select_receiver',return_value='/dev/test-hidraw'),patch.object(qb.os,'open',return_value=10),patch.object(qb.os,'close'),patch.object(qb.os,'set_blocking'),patch.object(qb,'poll_receiver'),patch.object(qb,'Audio',return_value=audio),patch.object(qb,'Overlay'),patch.object(qb.subprocess,'Popen',return_value=subscriber),patch.object(qb.selectors,'DefaultSelector',return_value=context),patch.object(qb.time,'monotonic',return_value=0),patch.object(qb.os,'read',side_effect=[b"Event 'new' on client #1\nEvent 'remove' on client #1\n",b"Event 'change' on sink #748\n"]):
            with self.assertRaises(KeyboardInterrupt):qb.connected_session(state)
        self.assertEqual(audio.sync.call_count,1)
        subscriber.terminate.assert_called_once()

    def test_host_poll_packet_and_failed_delivery(self):
        with patch.object(qb.fcntl, 'ioctl', return_value=64) as ioctl:
            qb.poll_receiver(10)
        fd, request, payload, mutable = ioctl.call_args.args
        self.assertEqual((fd, request, mutable), (10, 0xC0404806, True))
        self.assertEqual(len(payload), 64)
        self.assertEqual(bytes(payload[:10]), bytes.fromhex('88 00 dd 04 00 01 00 02 00 43'))
        with patch.object(qb.fcntl, 'ioctl', return_value=0):
            with self.assertRaises(RuntimeError): qb.poll_receiver(10)

    def test_stale_node_identity_is_rejected(self):
        audio=qb.Audio()
        audio.nodes={n:{'info':{'props':{'object.serial':1}}} for n in qb.SINKS}
        dump=[{'info':{'props':{'node.name':n,'media.class':'Audio/Sink','object.serial':2}}} for n in qb.SINKS]
        with patch.object(qb,'command',return_value=json.dumps(dump)):
            with self.assertRaisesRegex(RuntimeError,'replaced'):audio.resolve()


if __name__=='__main__':unittest.main()
