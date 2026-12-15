"""Build the dependency-free browser bundle after editing UI sources/translations."""
import json
from pathlib import Path
web=Path(__file__).resolve().parent/'web'
data=json.loads((web/'translations.json').read_text(encoding='utf-8'))
bundle='const AQUASOLAR_TRANSLATIONS = '+json.dumps(data,ensure_ascii=False)+';\n'
bundle+=(web/'i18n.js').read_text(encoding='utf-8')+'\n'
bundle+=(web/'app.core.js').read_text(encoding='utf-8')+'\n'
bundle+=(web/'workflow.js').read_text(encoding='utf-8')
bundle+='\n'+(web/'chat.js').read_text(encoding='utf-8')
bundle+='\n'+(web/'methods.js').read_text(encoding='utf-8')
(web/'app.js').write_text(bundle,encoding='utf-8')
print(f'Built UI with {len(data)} translated phrases')
