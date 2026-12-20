"""First-run import selection: no changes before explicit confirmation."""
from PyQt5.QtCore import Qt,QSize
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import *
from pathlib import Path
from store import label,button,h,frame
import discovery
SOURCE={'desktop':'Рабочий стол','public':'Общий рабочий стол','start':'Меню Пуск','registry':'Реестр Windows','folder':'Папка с программой'}
class ImportDialog(QDialog):
 def __init__(self,owner,rows,art_fn):
  super().__init__(owner);self.owner=owner;self.rows=rows;self.art_fn=art_fn;self.setWindowTitle('Добавление установленных программ');self.resize(1080,740)
  self.checked=set();reserved=set();self.blocked=set()
  for i,r in enumerate(rows):
   entry=owner.state['installed'].get(r['id'])
   if entry and discovery.file_key(entry.get('target',entry.get('path','')))!=discovery.file_key(r['target']):self.blocked.add(i)
   elif r['known'] and r['id'] not in reserved:self.checked.add(i);reserved.add(r['id'])
  l=QVBoxLayout(self);l.setContentsMargins(26,22,26,20);l.setSpacing(14)
  l.addWidget(label('Добавь свои программы в Hub','title'))
  l.addWidget(label('Hub нашёл установленные программы. Выбери, какие должны появиться в библиотеке. Переустановка и перемещение EXE не нужны.','body',True))
  known=sum(r['known'] for r in rows);other=len(rows)-known
  l.addWidget(frame(h((label(f'{known}  •  из твоего каталога','app'),1),(label(f'{other}  •  другие программы Windows','app'),1)),pad=16))
  self.other=QCheckBox('Показать другие локальные программы');self.other.toggled.connect(self.fill);l.addWidget(self.other)
  self.tree=QTreeWidget();self.tree.setRootIsDecorated(False);self.tree.setAlternatingRowColors(True);self.tree.setUniformRowHeights(True);self.tree.setIconSize(QSize(43,43))
  self.tree.setColumnCount(4);self.tree.setHeaderLabels(['Программа','Найдена через','Рабочий стол','Расположение'])
  head=self.tree.header();head.setSectionResizeMode(0,QHeaderView.ResizeToContents);head.setSectionResizeMode(1,QHeaderView.ResizeToContents);head.setSectionResizeMode(2,QHeaderView.ResizeToContents);head.setSectionResizeMode(3,QHeaderView.Stretch)
  self.tree.itemChanged.connect(self.item_changed);l.addWidget(self.tree,1)
  self.hide=QCheckBox('Убрать выбранные ярлыки с моего рабочего стола после добавления')
  self.hide.setChecked(False);l.addWidget(self.hide)
  l.addWidget(label('Hub сохранит оригинальные .lnk в резервной папке. В настройках можно вернуть их. Общие ярлыки, EXE, папки и документы не перемещаются.','muted',True))
  self.summary=label('','muted');self.confirm=button('Добавить выбранное',self.accept_selection,'primary')
  l.addLayout(h(self.summary,None,button('Позже',self.reject),self.confirm))
  self.fill()
 def fill(self,*_):
  if not hasattr(self,'tree'):return
  self.tree.blockSignals(True);self.tree.clear()
  for i,r in enumerate(self.rows):
   if not r['known'] and not self.other.isChecked():continue
   # Show the actual target folder; the full path is available as a tooltip.
   text=[r['name'],SOURCE.get(r['source'],r['source']),str(len(r['desktop_links']))+' ярл.' if r['desktop_links'] else '—',str(Path(r['target']).parent)]
   row=QTreeWidgetItem(text);row.setData(0,Qt.UserRole,i);row.setToolTip(3,r['target']);row.setCheckState(0,Qt.Checked if i in self.checked else Qt.Unchecked)
   a=self.owner.app(r['id'])
   if a:row.setIcon(0,QIcon(self.art_fn(a,64)))
   else:row.setIcon(0,QFileIconProvider().icon(QFileInfo(r['target'])))
   if i in self.blocked:
    row.setDisabled(True);row.setToolTip(0,'В Hub зарегистрирована другая копия программы. Сначала убери её из библиотеки.')
   if r.get('version'):row.setToolTip(0,r['name']+' '+r['version'])
   self.tree.addTopLevelItem(row)
  self.tree.blockSignals(False);self.update_count()
 def item_changed(self,row,col):
  if col!=0:return
  i=row.data(0,Qt.UserRole)
  if i is None or i in self.blocked:return
  if row.checkState(0)==Qt.Checked:
   self.checked={j for j in self.checked if j==i or self.rows[j]['id']!=self.rows[i]['id']};self.checked.add(i)
   self.tree.blockSignals(True)
   for k in range(self.tree.topLevelItemCount()):
    it=self.tree.topLevelItem(k);it.setCheckState(0,Qt.Checked if it.data(0,Qt.UserRole) in self.checked else Qt.Unchecked)
   self.tree.blockSignals(False)
  else:self.checked.discard(i)
  self.update_count()
 def update_count(self):
  if not hasattr(self,'summary'):return
  n=len(self.checked);links=sum(len(self.rows[i]['desktop_links']) for i in self.checked)
  self.summary.setText(f'Выбрано: {n} • личных ярлыков: {links}')
  self.confirm.setText(f'Добавить ({n})');self.confirm.setEnabled(bool(n))
 def accept_selection(self):
  self.selected=[self.rows[i] for i in sorted(self.checked)]
  self.hide_selected=self.hide.isChecked()
  if self.hide_selected:
   n=sum(len(r['desktop_links']) for r in self.selected)
   if n and QMessageBox.question(self,'Скрыть ярлыки?',f'Перенести {n} выбранных ярлыков .lnk в резервное хранилище Hub? Сами приложения останутся на месте. Вернуть ярлыки можно в настройках.')!=QMessageBox.Yes:return
  self.accept()
from PyQt5.QtCore import QFileInfo
