from pathlib import Path
import re,shutil
src=Path('docs/ui_mockups/v5');out=Path('docs/ui_mockups/v6');out.mkdir(exist_ok=True)
for f in src.glob('*.html'):shutil.copy2(f,out/f.name)
css=(src/'components.css').read_text(encoding='utf-8')+'''
/* Semantic indicator components shared by every screen and dialog. */
:root{--muted:#bfc2cf;--sel:#30313b}
.light{--muted:#526078;--sel:#f0f2f8}.warm{--muted:#53635b;--sel:#eaece4}
.indicator{display:inline-flex!important;align-items:center;justify-content:center;box-sizing:border-box;flex-shrink:0;height:28px;min-height:28px;border:1px solid currentColor;border-radius:5px;padding:0 10px;font:400 13px/20px "Segoe UI",sans-serif;white-space:nowrap;vertical-align:middle}
.indicator-readiness{width:184px;min-width:184px}.indicator-severity{width:154px;min-width:154px}.indicator-status{width:118px;min-width:118px}
.indicator-status[data-value="В работе"]{color:#cab2f4}.indicator-status[data-value="Исправлена"]{color:#e9c28c}.indicator-status[data-value="Закрыта"]{color:#82d9b0}.indicator-status[data-value="Открыта"]{color:#c0c7d9}
.light .indicator-status,.warm .indicator-status{color:#526078}.light .indicator-status[data-value="Закрыта"],.warm .indicator-status[data-value="Закрыта"]{color:#216c4f}
.light .indicator-severity.amber,.warm .indicator-severity.amber{color:#805512}
table{font-size:14px}th{font-size:13px}td{padding:12px 8px;height:52px}td:nth-child(2){white-space:normal;min-width:160px;line-height:1.5}.workspace{min-width:0;overflow-x:auto}.small,.hint{font-size:13px}.detail dd{margin:0}.sample-grid{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0 28px}.screen-content{padding:28px}.screen-content table{width:100%}
'''
(out/'components.css').write_text(css,encoding='utf-8')
js='''const readiness=['Готова к выпуску','Заблокирована','Выпуск заблокирован'];const severity=['Блокирующая','Критическая','Значительная','Незначительная'];const statuses=['Открыта','В работе','Исправлена','Закрыта'];
export function indicator(kind,value){const el=document.createElement('span');el.className='indicator indicator-'+kind;el.dataset.value=value;el.textContent=value;if(kind==='readiness')el.classList.add(value==='Готова к выпуску'?'green':'red');if(kind==='severity')el.classList.add(value==='Блокирующая'||value==='Критическая'?'red':'amber');return el;}
for(const el of document.querySelectorAll('.tag,td')){const text=el.textContent.trim();if(el.children.length&&el.tagName==='TD')continue;let kind=readiness.includes(text)||text.startsWith('Заблокирована ·')?'readiness':severity.includes(text)?'severity':statuses.includes(text)?'status':null;if(!kind)continue;const value=text.startsWith('Заблокирована ·')?'Заблокирована':text;const node=indicator(kind,value);if(el.tagName==='TD'){el.replaceChildren(node)}else el.replaceWith(node);}
'''
# Classic script allows file:// previews without module CORS restrictions.
(out/'indicators.js').write_text(js.replace('export function','function'),encoding='utf-8')
for f in out.glob('*.html'):
 s=f.read_text(encoding='utf-8').replace('</body>','<script src="indicators.js"></script></body>');f.write_text(s,encoding='utf-8')
base=(out/'concept-1.html').read_text(encoding='utf-8')
rows='<tr><td>1002</td><td>Не работает вход</td><td><span class="tag">Блокирующая</span></td><td>Открыта</td><td>1.0.0</td></tr><tr><td>1001</td><td>Не отображается подсказка</td><td><span class="tag">Незначительная</span></td><td>Открыта</td><td>1.0.0</td></tr><tr><td>1003</td><td>Медленная загрузка</td><td><span class="tag">Значительная</span></td><td>Закрыта</td><td>1.1.0</td></tr>'
contents={
'Версии':'<table><tr><th>Версия</th><th>Описание</th><th>План выпуска</th><th>Готовность</th><th>Блокирующие</th></tr><tr class="selected"><td>1.0.0</td><td>Контрольный пример</td><td>15.12.2026</td><td><span class="tag">Заблокирована</span></td><td>1</td></tr><tr><td>1.1.0</td><td>Следующая версия</td><td>Не задан</td><td><span class="tag">Готова к выпуску</span></td><td>0</td></tr></table>',
'Ошибки':'<div class="toolbar"><button class="btn filter">Все версии</button><button class="btn filter">Любая критичность</button><button class="btn filter">Любой статус</button></div><table><tr><th>ID</th><th>Название</th><th>Критичность</th><th>Статус</th><th>Версия</th></tr>'+rows+'</table>',
'Аналитика':'<p>01.11.2026 — 30.11.2026 · Все версии · зарегистрировано 3 ошибки</p><table><tr><th>Текущий статус</th><th>Количество ошибок</th></tr><tr><td>Открыта</td><td>2</td></tr><tr><td>В работе</td><td>0</td></tr><tr><td>Исправлена</td><td>0</td></tr><tr><td>Закрыта</td><td>1</td></tr></table><p>Последних закрытий: 1. Статусы относятся к зарегистрированным за период ошибкам.</p>',
'Классификация':'<p>Пароль пользователя не принимается</p><table><tr><th>Метод</th><th>Категория</th><th>Accuracy</th><th>Macro F1</th></tr><tr><td>Ключевые слова</td><td>Авторизация</td><td>62%</td><td>0,742</td></tr><tr><td>Обученная модель</td><td>Авторизация</td><td>84%</td><td>0,839</td></tr></table><p>Контрольный пример. 200 обучающих и 50 проверочных искусственных описаний.</p>',
'Импорт / экспорт':'<h2>Импорт JSON</h2><p>Совпадающие записи пропускаются. При конфликте весь импорт отменяется.</p><button class="btn btn-secondary">Выбрать JSON</button><h2 style="margin-top:32px">Экспорт CSV</h2><p>UTF-8 · разделитель «;»</p><button class="btn btn-secondary">Реестр ошибок</button> <button class="btn btn-secondary">Готовность версий</button><p>Пример выгрузки готовности:</p><table><tr><th>Версия</th><th>Готовность</th></tr><tr><td>1.0.0</td><td><span class="tag">Заблокирована</span></td></tr><tr><td>1.1.0</td><td><span class="tag">Готова к выпуску</span></td></tr></table>'}
links='<h2>Проверка компонентов во всех разделах</h2><p>Дополнительные страницы показывают применение общих компонентов, а не новые дизайнерские концепции.</p>'
for i,(name,content) in enumerate(contents.items(),2):
 s=re.sub(r'<div class="body">.*?</main>',f'<div class="screen-content"><h1>{name}</h1><p class="small">Учебные данные · макет применения единой системы компонентов</p>{content}</div></main>',base,flags=re.S)
 (out/f'screen-{i}.html').write_text(s,encoding='utf-8');links+=f'<p><a href="screen-{i}.html">{name}</a></p>'
showcase=''.join('<h2>'+title+'</h2><div class="sample-grid">'+''.join(f'<span class="tag">{v}</span>' for v in values)+'</div>' for title,values in [('Готовность · 184 × 28',['Готова к выпуску','Заблокирована','Выпуск заблокирован']),('Критичность · 154 × 28',['Блокирующая','Критическая','Значительная','Незначительная']),('Статус · 118 × 28',['Открыта','В работе','Исправлена','Закрыта'])])
s=re.sub(r'<div class="body">.*?</main>','<div class="screen-content"><h1>Единые индикаторы</h1><p>Радиус 5 px · горизонтальные отступы 10 px · центрирование текста</p>'+showcase+'</div></main>',base,flags=re.S);(out/'indicators.html').write_text(s,encoding='utf-8')
g=(out/'index.html').read_text(encoding='utf-8');g=g.replace('<h2>Реальные визуальные референсы</h2>',links+'<p><a href="indicators.html">Все размеры и состояния индикаторов</a></p><h2>Реальные визуальные референсы</h2>');(out/'index.html').write_text(g,encoding='utf-8')
