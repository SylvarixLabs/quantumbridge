"""Generate optional desktop audio settings for the connected receiver."""
import json
from pathlib import Path
import runpy

root = Path(__file__).resolve().parent
qb = runpy.run_path(str(root / 'quantumbridge.py'))
_, (game, chat) = qb['discover_receiver']()
names = f'''monitor.alsa.rules = [
  {{
    matches = [ {{ node.name = {json.dumps(game)} }} ]
    actions = {{ update-props = {{ node.description = "JBL Quantum 950 Game" }} }}
  }}
  {{
    matches = [ {{ node.name = {json.dumps(chat)} }} ]
    actions = {{ update-props = {{ node.description = "JBL Quantum 950 Chat" }} }}
  }}
]
'''
routing = f'''stream.rules = [
  {{
    matches = [
      {{ media.class = "Stream/Output/Audio" target.object = null application.process.binary = "~^([Dd]iscord(-canary|-ptb)?|[Vv]esktop|[Ww]ebCord)$" }}
      {{ media.class = "Stream/Output/Audio" target.object = null application.name = "~^Discord( Canary| PTB)?$" }}
      {{ media.class = "Stream/Output/Audio" target.object = null media.role = "~^([Cc]ommunication|[Pp]hone)$" }}
    ]
    actions = {{ update-props = {{ target.object = {json.dumps(chat)} }} }}
  }}
]
'''
output = root / 'work' / 'routing'
output.mkdir(parents=True, exist_ok=True)
(output / '51-quantumbridge-jbl-names.conf').write_text(names)
(output / '51-quantumbridge-chat-routing.conf').write_text(routing)
print('Generated configuration in work/routing. See the README for installation.')
