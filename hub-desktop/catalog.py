import json, re, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SITE='https://drakkkkon.github.io/maymani/'
SOURCE='https://raw.githubusercontent.com/Drakkkkon/maymani/main/js/data.js'
ARCHIVES='https://github.com/Drakkkkon/maymani/raw/archives/'
RELEASE='https://github.com/Drakkkkon/maymani/releases/tag/fluent-v0.11.0'
SUITE_NAME={'iArchive':'Архив','iDevices':'Девайс','iMaterial':'Материалы','iDirector':'Режиссёр','iCouncil':'Совет','iTester':'Тестер','iEpoch':'Эпоха'}
NAMES={'money':'Мои деньги','ilife':'iLife','polka':'Геометрия полки','topsecret':'Секреты','cows':'Мои коровы','grabber':'Граббер','nakleyki':'Наклейки','limity':'Лимиты','memy':'Мемы','lenta':'Лента','novelly':'Новеллы','podpiski':'Подписки','ochistka':'Очистка','oblako':'Облако','hub':'Мои сайты','godot':'SuperHorror','terminalkvest':'Терминал Квест','anlimited':'Анлимитед','retro':'Ретро','comics':'Комиксы','youtube':'Мой YouTube'}
GAMES={'gorod','anubis','godot','terminalkvest','allegro','medieval','marscolony','klik','toadmeet'}
MOBILE={'retro','comics','youtube','anlimited','ai-bridge'}
PLATS={'exe':'Windows','web':'Веб','apk':'Android','ipad':'iPad','proj':'Исходники','other':'Файл'}
SUITE=[
 ('iArchive','Документы','Поиск, индексация файлов и дубликаты.',['Расширен индекс до 256 КиБ текста.','Исправлены обновление старой базы и освобождение SQLite-соединений.'],['Обзор архива','Индекс и чтение тестового документа']),
 ('iDevices','Утилиты','Безопасный обмен файлами и устройства.',['Индикаторы прогресса отправки и получения TLS.','Отмена без незавершённых файлов, проверка SHA-256.'],['Главное окно','Диалог передачи TLS (код скрыт)']),
 ('iMaterial','Творчество','Создание PBR-материалов и импорт 3D.',['Нормализованные карты нормалей, импорт сеток без SciPy.','Сохранение и открытие переносимого материала из четырёх карт.'],['Новое меню сохранения материала','Нормали, рассчитанные из тестовой текстуры']),
 ('iDirector','Творчество','Киностудия, раскадровки и монтажные ленты.',['Временные отметки кадров.','Заметки отображаются и при отсутствии исходного кадра.'],['Рабочая область','Раскадровка с тестовыми временными отметками']),
 ('iCouncil','ИИ','Совет локальных моделей Ollama.',['Ошибка отдельной модели не удаляет ответы остальных.'],['Карта совета','Обсуждение на тестовом сервере с частичным отказом']),
 ('iTester','Утилиты','Сравнение снимков, наборы и автоматизация Windows.',['История прогонов и экспорт отчётов JSON.','Выбор сохранённой пары восстанавливает пути и допуск.'],['Новая кнопка истории прогонов','Результат сравнения тестовых изображений']),
 ('iEpoch','Документы','Интерактивный атлас и исторические события.',['Нет функциональных изменений в 0.11.0: сохранён предыдущий атлас.'],['Обзор атласа','Историческое событие на карте']),
]
def from_site(data):
 result=[]
 for p in data:
  pid=p['id'];versions=p.get('versions',[]);latest=versions[0] if versions else {}
  category='Игры' if pid in GAMES else 'Мобильные' if pid in MOBILE else 'Документы' if pid in ('money','ilife','bookplus','polka','oldbook') else 'Утилиты'
  result.append(dict(id=pid,name=NAMES.get(pid,p['name']),category=category,description=p.get('blurb',''),icon=('icons/'+('MySites' if pid=='hub' else pid)+'.png'),site=p.get('site'),page=SITE+p.get('page','index.html'),versions=versions,groups=p.get('groups',{}),suite=False))
 return result
def extra(id,name,category,description,versions,page='index.html'):
 return dict(id=id,name=name,category=category,description=description,icon='icons/'+id+'.png',site=None,page=SITE+page,versions=versions,suite=False,groups={})
def load(data=None):
 if data is None:data=json.loads((ROOT/'programs.json').read_text('utf8'))
 out=[]
 for pid,category,desc,items,caps in SUITE:
  out.append(dict(id=pid,name=SUITE_NAME[pid],category=category,description=desc,icon='icons/'+pid+'.png',site=None,page=RELEASE,suite=True,groups={},versions=[dict(v='0.11.0',date='2026-12-20',kind='exe',name='Обновление Fluent Desktop',items=items,shots=[dict(src='previews/'+pid+'-'+str(i)+'.png',cap=caps[i-1],local=True) for i in (1,2)],url='https://github.com/Drakkkkon/maymani/releases/download/fluent-v0.11.0/MasterInstaller.exe')]))
 out.extend(from_site(data))
 out.extend([
 extra('ai-center','AI Центр','ИИ','Центр для Windows 11: Мира, локальный ИИ, Firebase и обновления.',[dict(v='0.2.0',kind='exe',name='WinUI 3',items=['Тестовая версия Windows x64; EXE без подписи Authenticode.'],url=SITE+'ai-center/AI-Center-Setup-0.2.0.exe')]),
 extra('ai-bridge','AI Bridge','Мобильные','Шлюз для iPad через Android; требуется Tailscale.',[dict(v='0.2.0',kind='apk',items=['Android 8+; шлюз между iPad и компьютером.'],url=SITE+'ai-center/AI-Bridge-0.2.0.apk')]),
 extra('toadmeet','Место встречи отжабить нельзя','Игры','Онлайн-картинг для 2–4 игроков на Windows.',[
 dict(v='0.2.0',kind='exe',name='Рыцарь и его карт',items=['Новая модель и анимации.'],url='https://github.com/Drakkkkon/maymani/releases/download/toadmeet-windows/ToadMeet-Windows-Knight.zip'),
 dict(v='0.1.0',kind='exe',name='Онлайн-картинг',items=['Первая версия с комнатами по коду.'],url='https://github.com/Drakkkkon/maymani/releases/download/toadmeet-windows/ToadMeet-Windows-x64.zip')])])
 return out
def fresh():
 with urllib.request.urlopen(urllib.request.Request(SOURCE+'?refresh=1',headers={'User-Agent':'Hub-preview'}),timeout=20) as f:
  s=f.read(8*1024*1024).decode('utf8')
 d=json.loads(s[s.index('{'):s.rindex('}')+1])
 assert isinstance(d['programs'],list)
 # Keep only program catalogue, never export root private archives/keys.
 return d['programs']
def release_url(a,r):
 from urllib.parse import quote
 if r.get('url'):return r['url']
 if r.get('path'):return ARCHIVES+quote(r['path'],safe='/')
 return a['page']
def image_path(s):
 src=s.get('src','')
 if '..' in Path(src).parts or Path(src).is_absolute():return None
 return ROOT/src if s.get('local') else ROOT/'site-assets'/src
def display_shots(r):
 # Historical captures remain labelled as published by the owner; illustrations are not called real screenshots.
 return (r.get('shots') or [])[:3 if r.get('apkParts') else 2]

def portable_releases(apps):
 from urllib.parse import urlsplit
 rows=[]
 for a in apps:
  if a.get('suite') or not a.get('page','').startswith(SITE):continue
  for original in a.get('versions',[]):
   variants=[original]
   if isinstance(original.get('apk'),dict):
    variants.append(dict(original['apk'],kind='apk'))
   for r in variants:
    file=r.get('file') or ''
    k=r.get('kind')
    if k=='exe' or r.get('group') in ('win','windows') or re.search(r'(?i)(?:^|[_. -])win(?:dows|32|64)?(?:[_. -]|$)|\.exe$',file):continue
    platform=('Android' if k=='apk' or 'android' in file.lower() else 'iPad' if k=='ipad' or r.get('ipad') else 'Веб' if k=='web' else 'Исходники' if k=='proj' else 'Другие')
    url=''
    if not (r.get('missing') or r.get('private') or original.get('private')) and (r.get('path') or r.get('url')):
     candidate=release_url(a,r)
     if urlsplit(candidate).scheme=='https':url=candidate
    rows.append(dict(app=a['name'],pid=a['id'],page=a['page'],platform=platform,date=original.get('date',''),version=original.get('v',''),title=original.get('name',''),changes=original.get('items') or [],file=file,url=url,shots=display_shots(original),parts=bool(r.get('ipaParts') or r.get('apkParts')),private=bool(r.get('private') or original.get('private'))))
 return sorted(rows,key=lambda x:x['date'] or '',reverse=True)
