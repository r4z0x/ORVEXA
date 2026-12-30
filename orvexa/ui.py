"""Native desktop views. UI stays responsive while network inference runs."""
import html
import json
import os
import sqlite3
import threading
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QObject, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QShortcut, QKeySequence
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QBoxLayout, QStackedWidget, QTextEdit, QSizePolicy,
    QFrame, QScrollArea, QButtonGroup, QDialog, QMessageBox, QLineEdit, QComboBox,
    QFileDialog, QTextBrowser, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QDoubleSpinBox, QApplication, QPushButton)
from .ai import AIClient, AIConfig
from .domain import Metrics, sample_plan, safety_analysis, sleep_label
from .storage import Repository
from .widgets import ASSETS, Card, Hero, MetricCard, HealthChart, label, button, row, make_icon, DoubleSpinBox
from .theme import STYLE,COLORS,TEXT,MUTED,ACCENT,WARN
from .dialogs import MetricsDialog, WorkoutDialog
from .reports import save_report

VIEWS={'overview':('Mission Overview','grid'),'health':('Health Metrics','pulse'),
       'assistant':('AI Assistant','spark'),'training':('Workouts','dumbbell'),
       'reports':('Reports','file'),'settings':('Settings','gear')}

class Composer(QTextEdit):
    submitted=Signal()
    def __init__(self):
        super().__init__();self.setAcceptRichText(False);self.setFixedHeight(62)
    def text(self):return self.toPlainText()
    def setText(self,text):self.setPlainText(text)
    def keyPressEvent(self,event):
        if event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter) and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.submitted.emit();event.accept();return
        super().keyPressEvent(event)

class JobSignals(QObject):
    finished=Signal(object)

class MainWindow(QMainWindow):
    _font_ready=False
    PAGE_SIZE=200
    def __init__(self, repository=None):
        super().__init__()
        font_file=ASSETS/'GolosText.ttf'
        if not self._font_ready and font_file.exists():
            QFontDatabase.addApplicationFont(str(font_file))
            MainWindow._font_ready=True
        QApplication.instance().setFont(QFont('Segoe UI',10))
        QApplication.instance().setStyleSheet(STYLE)
        self.setWindowTitle('ORVEXA — Crew Health System')
        self.setWindowIcon(make_icon('spark','#54d8f4',64))
        self.resize(1440,900)
        self.setMinimumSize(900,650)
        self.repo=repository or Repository()
        self.measurements=self.repo.measurements(limit=self.PAGE_SIZE)
        self.current_id=self.measurements[-1]['id'] if self.measurements else None
        self.metrics=Metrics.from_dict(self.measurements[-1]['metrics']) if self.measurements else Metrics()
        try:
            self.metrics=replace(self.metrics,baseline_heart=self.repo.get_setting('baseline',self.metrics.baseline_heart)).validate()
        except ValueError:
            pass
        self.analysis=self.repo.latest_analysis(self.current_id,self.metrics) if self.current_id is not None else None
        self.name=str(self.repo.get_setting('name','Crew Member 04')).strip() or 'Crew Member 04'
        self.role=str(self.repo.get_setting('role','Mission Specialist')).strip() or 'Mission Specialist'
        self.config=AIConfig(provider=self.repo.get_setting('provider','OpenAI'),model=self.repo.get_setting('model','gpt-4.1-mini'),
                             api_key=os.getenv('OPENAI_API_KEY',''),ollama_url=self.repo.get_setting('ollama_url','http://127.0.0.1:11434'))
        self.view='overview'
        self.chart_key='heart'
        self.chart_period=1
        self.busy=False
        self.chat=[]
        self.chat_draft=''
        self.settings_draft=None
        self.chart_cache={}
        self.report_offset=0
        self.report_kind="measurements"
        self.settings_section=0
        self.ai_state=""
        self.chart_widget=None
        self.ai_widget=None
        self._page_initialized=False
        self._closing=False
        self.job_counter=0
        self.active_job=None
        self.signals=JobSignals(self)
        self.signals.finished.connect(self.job_finished)
        self.build_shell()
        self.show_view('overview')

    def build_shell(self):
        root=QWidget()
        shell=QHBoxLayout(root)
        shell.setContentsMargins(0,0,0,0)
        shell.setSpacing(0)
        self.setCentralWidget(root)
        sidebar=QFrame()
        sidebar.setObjectName('Sidebar')
        self.sidebar=sidebar
        sidebar.setFixedWidth(220)
        side=QVBoxLayout(sidebar)
        side.setContentsMargins(16,28,16,20)
        side.setSpacing(8)
        mark=label('')
        mark.setPixmap(make_icon('spark','#59c9cf',34).pixmap(34,34))
        brand_text=QVBoxLayout()
        brand_text.setSpacing(2)
        self.brand_name=label('ORVEXA',23,TEXT,True)
        self.brand_descriptor=label('Crew health',12,MUTED)
        brand_text.addWidget(self.brand_name)
        brand_text.addWidget(self.brand_descriptor)
        side.addLayout(row(mark,brand_text,None,spacing=9))
        side.addSpacing(28)
        self.nav_caption=label('Mission control',12,MUTED,True)
        side.addWidget(self.nav_caption)
        side.addSpacing(6)
        self.nav={}
        group=QButtonGroup(self)
        group.setExclusive(True)
        for key,(title,icon) in VIEWS.items():
            if key=='settings':
                continue
            nav=button('  '+('Overview' if key=='overview' else title),lambda key=key:self.show_view(key),icon=icon)
            nav.setObjectName('Nav')
            nav.setCheckable(True)
            nav.setMinimumHeight(46)
            group.addButton(nav)
            self.nav[key]=nav
            side.addWidget(nav)
        side.addSpacing(25)
        mission=Card(padding=14)
        self.mission_card=mission
        mission.box.setSpacing(7)
        mission.box.addWidget(label('DATA SOURCE',11,'#75c6cb',True))
        mission.box.addWidget(label('Manual entry',15,'#eaf3ff',True))
        mission.box.addWidget(label('Saved locally. No live sensors connected.',12,'#9caec1',wrap=True))
        side.addWidget(mission)
        side.addStretch()
        settings=button('  Settings',lambda:self.show_view('settings'),icon='gear')
        settings.setObjectName('Nav')
        settings.setCheckable(True)
        group.addButton(settings)
        self.nav['settings']=settings
        side.addWidget(settings)
        help_button=button('  Help',self.show_help,icon='help',secondary=True)
        self.help_button=help_button
        self.nav_text={key:nav.text() for key,nav in self.nav.items()}
        for key,nav in self.nav.items():
            nav.setAccessibleName(VIEWS[key][0])
            nav.setToolTip(VIEWS[key][0])
        help_button.setAccessibleName('Help')
        self.global_entry=button('Enter Data',self.edit_metrics,icon='plus',secondary=True)
        self.global_entry.setAccessibleName('Enter Data')
        self.global_entry.setToolTip('Enter Data')
        side.addWidget(self.global_entry)
        side.addWidget(help_button)
        side.addSpacing(14)
        self.profile_name=label(self.name,11,'#bfd5e7')
        self.profile_role=label(self.role,11,'#9caec1',wrap=True)
        side.addWidget(self.profile_name)
        side.addWidget(self.profile_role)
        shell.addWidget(sidebar)
        right=QVBoxLayout()
        right.setSpacing(0)
        top=QFrame()
        top.setObjectName('Topbar')
        top.setFixedHeight(38)
        top_box=QHBoxLayout(top)
        top_box.setContentsMargins(24,0,24,0)
        self.breadcrumb=label('',10,'#89a4bb')
        top_box.addWidget(self.breadcrumb)
        top_box.addStretch()
        self.source_badge=label('',12,'#82cbd0',True)
        top_box.addWidget(self.source_badge)
        top_box.addSpacing(15)
        top_box.addWidget(label(datetime.now().strftime('%d %b %Y'),12,'#9caec1'))
        right.addWidget(top)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right.addWidget(self.scroll,1)
        shell.addLayout(right,1)
        self.statusBar().showMessage('ORVEXA · Data is stored on this computer')
        self.cancel_button=button('Cancel Request',self.cancel_job,secondary=True)
        self.cancel_button.hide()
        self.shortcuts=[]
        for index,key in enumerate(VIEWS,1):
            shortcut=QShortcut(QKeySequence(f'Ctrl+{index}'),self)
            shortcut.activated.connect(lambda key=key:self.show_view(key))
            self.shortcuts.append(shortcut)
        for sequence,action in [('Ctrl+M',self.edit_metrics),('Ctrl+E',self.export_report)]:
            shortcut=QShortcut(QKeySequence(sequence),self)
            shortcut.activated.connect(action)
            self.shortcuts.append(shortcut)
        self.statusBar().addPermanentWidget(self.cancel_button)

    def resizeEvent(self,event):
        if hasattr(self,'sidebar'):self.apply_responsive()
        super().resizeEvent(event)

    def apply_responsive(self):
        narrow=self.width()<1050
        self.sidebar.setFixedWidth(68 if narrow else 184 if self.width()<1280 else 220)
        for widget in (self.brand_name,self.brand_descriptor,self.nav_caption,self.profile_name,self.profile_role):widget.setVisible(not narrow)
        self.mission_card.setVisible(not narrow and self.height()>=860 and self.width()>=1280)
        for key,nav in self.nav.items():nav.setText('' if narrow else self.nav_text[key])
        self.help_button.setText('' if narrow else '  Help')
        self.global_entry.setText('' if narrow else 'Enter Data')
        if hasattr(self,'box'):
            self.box.setContentsMargins(*(28,24,28,24) if self.width()>=1280 else (20,18,20,20))
        for layout in getattr(self,'adaptive',[]):
            layout.setDirection(QBoxLayout.Direction.TopToBottom if self.width()<1280 else QBoxLayout.Direction.LeftToRight)
        self.reflow_metrics()

    def columns(self,left,right,ratio=(7,3)):
        layout=QBoxLayout(QBoxLayout.Direction.LeftToRight if self.width()>=1280 else QBoxLayout.Direction.TopToBottom)
        layout.setSpacing(20)
        layout.addWidget(left,ratio[0]);layout.addWidget(right,ratio[1]);self.adaptive.append(layout)
        return layout

    def reflow_metrics(self):
        grid=getattr(self,'metric_grid',None)
        if grid is None:
            return
        columns=2 if self.width()<1180 else 4
        if columns==getattr(self,'metric_columns',None):
            return
        for card in self.metric_widgets:
            grid.removeWidget(card)
        for col in range(4):
            grid.setColumnStretch(col,1 if col<columns else 0)
        for i,card in enumerate(self.metric_widgets):
            grid.addWidget(card,i//columns,i%columns)
        self.metric_columns=columns

    def measurement_source(self):
        if not self.measurements or self.current_id is None:
            return 'No saved measurements | Add your first reading'
        at=datetime.fromisoformat(self.measurements[-1]['at']).astimezone()
        return 'Last saved: '+at.strftime('%d %b %Y, %H:%M')

    def capture_settings(self):
        if self._page_initialized and self.view=='settings':
            self.settings_draft={'name':self.name_input.text(),'role':self.role_input.text(),
                'baseline':self.baseline_input.value(),'provider':self.provider_input.currentText(),
                'model':self.model_input.text(),'api_key':self.key_input.text(),'url':self.url_input.text()}

    def show_view(self, key, preserve_scroll=False):
        old_scroll=self.scroll.verticalScrollBar().value() if preserve_scroll else 0
        self.capture_settings()
        self.view=key
        self.metric_grid=None
        self.metric_columns=None
        self.metric_widgets=[]
        self.source_badge.setText("NO SAVED MEASUREMENTS" if self.current_id is None else "SAVED MEASUREMENTS")
        self.chart_widget=None
        self.ai_widget=None
        self.analysis_status_label=None
        self.breadcrumb.setText('ORVEXA  /  Local workspace')
        self.nav[key].setChecked(True)
        if any(nav.hasFocus() for name,nav in self.nav.items() if name!=key):
            self.nav[key].setFocus(Qt.FocusReason.OtherFocusReason)
        content=QWidget()
        content.setObjectName('Content')
        self.box=QVBoxLayout(content)
        self.box.setContentsMargins(*(28,24,28,24) if self.width()>=1280 else (20,18,20,20))
        self.box.setSpacing(16 if key in ("overview","training") else 20)
        self.adaptive=[]
        getattr(self,'build_'+key)()
        self.box.addStretch()
        self.box.addWidget(label('Research prototype | Reference ranges are illustrative',12,MUTED))
        old=self.scroll.takeWidget()
        self.scroll.setWidget(content)
        if old:
            old.deleteLater()
        self._page_initialized=True
        self.apply_responsive()
        self.cancel_button.setVisible(self.busy)
        QTimer.singleShot(0,lambda:self.scroll.verticalScrollBar().setValue(old_scroll) if not self._closing else None)

    def heading(self,title,subtitle,export=False,entry=True,extra=None):
        text=QVBoxLayout();text.setSpacing(6)
        text.addWidget(label(title,32,TEXT,True,wrap=True))
        text.addWidget(label(subtitle,14,MUTED,wrap=True))
        heading_row=QHBoxLayout();heading_row.setSpacing(20);heading_row.addLayout(text,1)
        if entry or export:
            action=button('Export Report' if export else 'Enter Data',self.export_report if export else self.edit_metrics,icon='download' if export else 'plus',primary=True)
            action.setObjectName('ExportButton' if export else 'MetricsButton')
            heading_row.addWidget(action,0,Qt.AlignmentFlag.AlignVCenter)
        if extra:heading_row.addWidget(extra,0,Qt.AlignmentFlag.AlignVCenter)
        self.box.addLayout(heading_row)

    def metric_cards(self):
        m=self.metrics
        defs=[('heart','Heart Rate',f'{m.heart:g}','bpm',f'Baseline: {m.baseline_heart:g} bpm','heart',m.heart<45 or m.heart>110),
              ('spo2','SpO\u2082',f'{m.spo2:g}','%', 'Reference: 95-100%','drop',m.spo2<95),
              ('temperature','Temperature',f'{m.temperature:.1f}','\u00b0C','Reference: 36.2-37.2 \u00b0C','temp',not 36.2<=m.temperature<=37.2),
              ('sleep_hours','Sleep Duration',str(round(m.sleep_hours*60)//60),f'h {round(m.sleep_hours*60)%60:02d} min','Target: 7-9 hours','moon',not 7<=m.sleep_hours<=9)]
        layout=QGridLayout();layout.setSpacing(16)
        self.metric_grid=layout;self.metric_widgets=[];self.metric_columns=None
        for key,title,value,unit,baseline,ic,warn in defs:
            values,stamps=self.chart_data(key,1)
            note='Outside illustrative range' if warn else 'Within illustrative range'
            if self.current_id is None:
                value,unit,note,warn='\u2014',('h' if key=='sleep_hours' else unit),'Enter a measurement',False
                if key=='heart' and self.repo.get_setting('baseline',None) is None:baseline='Profile baseline not set'
            card=MetricCard(title,value,unit,baseline,ic,COLORS[key],values,note,warn,compact=self.view=='health',selected=self.chart_key==key and self.view=='health',timestamps=stamps)
            card.clicked.connect(lambda key=key:self.select_metric(key));self.metric_widgets.append(card)
        self.reflow_metrics();return layout

    def chart_data(self,key,period):
        now=datetime.now(timezone.utc)
        cache_key=(self.current_id,period,int(now.timestamp()//60))
        if self.current_id is not None:
            if cache_key not in self.chart_cache:
                records=self.repo.measurement_range(now-timedelta(days=period),now)
                stamps=[datetime.fromisoformat(r['at']).timestamp() for r in records]
                self.chart_cache={k:v for k,v in self.chart_cache.items() if k[2]==cache_key[2]}
                self.chart_cache[cache_key]=(records,stamps)
            records,stamps=self.chart_cache[cache_key]
            return [r['metrics'][key] for r in records],stamps
        return [],[]

    def chart_card(self,wide=False):
        card=Card(padding=16 if not wide else 20);card.box.setSpacing(8);titles={'heart':'Heart Rate','spo2':'SpO\u2082','temperature':'Temperature','sleep_hours':'Sleep Duration'}
        unit={'heart':'bpm','spo2':'%','temperature':'\u00b0C','sleep_hours':'h'}[self.chart_key]
        text=QVBoxLayout();text.setSpacing(4)
        text.addWidget(label(titles[self.chart_key],19,COLORS[self.chart_key],True))
        if wide:
            actual=f'{getattr(self.metrics,self.chart_key):g}' if self.current_id is not None else '\u2014'
            text.addLayout(row(label(actual,42,TEXT,True),label(unit,14,MUTED),None,spacing=4));text.addWidget(label('Latest saved measurement',12,MUTED))
        periods=QHBoxLayout();periods.setSpacing(4)
        for days,title in [(1,'24 h'),(7,'7 days'),(30,'30 days')]:
            tab=button(title,lambda days=days:self.change_period(days));tab.setObjectName('Tab');tab.setCheckable(True);tab.setChecked(self.chart_period==days);tab.setMinimumHeight(36);periods.addWidget(tab)
        card.box.addLayout(row(text,None,periods))
        values,stamps=self.chart_data(self.chart_key,self.chart_period)
        card.box.addWidget(label(f'{len(values)} recorded observations',13,MUTED))
        ticks=[]
        if stamps:
            span=stamps[-1]-stamps[0]
            for i in range(4 if span>0 else 1):
                pos=i/3 if span>0 else .5;stamp=stamps[0]+pos*span
                ticks.append((pos,datetime.fromtimestamp(stamp).strftime('%H:%M' if self.chart_period==1 else '%d %b')))
        baseline={'heart':self.metrics.baseline_heart,'spo2':98,'temperature':36.6,'sleep_hours':8}[self.chart_key]
        chart=HealthChart(values,ticks,baseline,unit,False,timestamps=stamps,color=COLORS[self.chart_key],gap_fraction=min(1,self.chart_period*86400*.25/max(1,stamps[-1]-stamps[0])) if len(stamps)>1 else 1)
        chart.setMinimumHeight(245 if wide else 145);card.box.addWidget(chart,1)
        if values:
            summary=f'Average {sum(values)/len(values):.1f} {unit}   |   Low {min(values):g}   |   High {max(values):g}'
            card.box.addWidget(label(summary,13,TEXT,wrap=True))
            card.box.addWidget(label(f'Dashed line: {"personal baseline" if self.chart_key=="heart" else "illustrative reference midpoint"} ({baseline:g} {unit})',12,MUTED,wrap=True))
        elif self.current_id is None:card.box.addWidget(button('Enter Data',self.edit_metrics,secondary=True),alignment=Qt.AlignmentFlag.AlignLeft)
        else:card.box.addWidget(label('Choose a longer time range or enter a new reading.',13,MUTED,wrap=True))
        if not wide:card.box.addWidget(button('View Health Metrics',lambda:self.show_view('health'),secondary=True),alignment=Qt.AlignmentFlag.AlignLeft)
        self.chart_widget=card;return card

    def current_analysis(self):
        return safety_analysis(self.metrics) if self.metrics.concerns() else self.analysis

    def ai_card(self):
        self.analysis_status_label=None
        card=Card(padding=18);card.setObjectName('AI');card.box.addWidget(label('Analysis' if self.view=='assistant' else 'AI Assistant',19,TEXT,True))
        analysis=self.current_analysis() if self.current_id is not None or self.metrics.concerns() else None
        if analysis:
            mode=analysis.mode;card.box.addWidget(label('Local safety review' if mode=='guardrail' else 'AI-generated draft',13,WARN if mode=='guardrail' else ACCENT,True))
            card.box.addWidget(label(analysis.title,16,TEXT,True,wrap=True));card.box.addWidget(label(analysis.summary,13,MUTED,wrap=True))
        else:
            self.analysis_status_label=label(self.connection_status(),13,MUTED);card.box.addWidget(self.analysis_status_label)
        if self.view!='assistant':card.box.addWidget(button('Configure AI' if not self.configured() else 'Open Assistant',lambda:self.open_ai_settings() if not self.configured() else self.show_view('assistant'),secondary=True))
        if self.view=='assistant':
            analyze=button('Run AI Analysis',self.analyze,primary=True);analyze.setObjectName('AnalyzeButton');analyze.setEnabled(not self.busy and self.current_id is not None and (self.configured() or bool(self.metrics.concerns())));card.box.addWidget(analyze)
        self.ai_widget=card;return card

    def open_ai_settings(self):
        self.settings_section=1;self.show_view("settings")

    def configured(self):
        if self.config.provider=="OpenAI" and not self.config.api_key.strip():return False
        try:self.config.validate();return True
        except ValueError:return False

    def connection_status(self):
        if self.busy:return 'Request in progress'
        if self.ai_state:return self.ai_state
        return 'Configured (not verified)' if self.configured() else 'Connection required'

    def training_section(self):
        plan=self.get_plan();summary=Card();summary.box.addWidget(label('AI-generated draft' if self.analysis and self.analysis.mode=='ai' else 'Sample plan',13,MUTED,True))
        start=button('Start Workout',self.start_workout,icon='play',primary=True);start.setEnabled(bool(plan))
        total=sum(e.minutes for e in plan)
        summary.box.addLayout(row(label(f'{total} min' if plan else 'Plan paused',38,TEXT,True),None,start))
        summary.box.addWidget(label(f'{len(plan)} planned exercises | '+', '.join(dict.fromkeys(e.equipment for e in plan)) if plan else 'Contact the mission medical officer to review current readings.',14,MUTED,wrap=True))
        if plan:
            timeline=QHBoxLayout();timeline.setSpacing(4)
            tones=['#69CDE1','#A49AF4','#72CDB2']
            for i,e in enumerate(plan):
                item=QFrame();item.setStyleSheet(f'background:{tones[i%3]};border-radius:4px;');item.setFixedHeight(8);item.setAccessibleName(f'{e.category}: {e.minutes} planned minutes');timeline.addWidget(item,e.minutes)
            summary.box.addLayout(timeline)
            summary.box.addWidget(label('  /  '.join(f'{e.category} {e.minutes} min' for e in plan),13,MUTED,wrap=True))
        self.box.addWidget(summary)
        self.box.addWidget(label('Exercise sequence',19,TEXT,True))
        for i,e in enumerate(plan):
            card=Card(padding=12);head=QVBoxLayout();head.setSpacing(3);head.addWidget(label(f'{i+1:02d} / {e.category}',13,tones[i%3],True));head.addWidget(label(e.name,17,TEXT,True,wrap=True));head.addWidget(label(e.description+' | '+e.equipment,14,MUTED,wrap=True))
            details=button('Details',lambda e=e:self.exercise_details(e),secondary=True)
            line=QHBoxLayout();line.setSpacing(20);line.addLayout(head,1);line.addWidget(label(f'{e.minutes} min',20,TEXT,True));line.addWidget(details);card.box.addLayout(line);self.box.addWidget(card)

    def notice(self,title,text):
        card=Card(padding=15)
        card.setObjectName('Notice')
        card.box.setSpacing(5)
        card.box.addWidget(label(title,13,'#e4b672',True))
        card.box.addWidget(label(text,12,'#c8ba9f',wrap=True))
        return card

    def build_overview(self):
        self.heading('Mission Overview','Your latest measurements and training activity.')
        self.box.addWidget(Hero(self.name,bool(self.metrics.concerns()) if self.current_id else False,source=self.measurement_source(),role=self.role))
        self.box.addLayout(row(label('Latest measurements',19,TEXT,True),None,label('Manual entry',13,MUTED)))
        self.box.addLayout(self.metric_cards())
        right=QWidget();rightbox=QVBoxLayout(right);rightbox.setContentsMargins(0,0,0,0);rightbox.setSpacing(12)
        plan=self.get_plan();training=Card(padding=14);training.box.setSpacing(6);training.box.addWidget(label('Training plan',19,TEXT,True));training.box.addWidget(label('AI-generated draft' if self.analysis and self.analysis.mode=='ai' else 'Sample plan',13,MUTED))
        training.box.addWidget(label(f'{sum(e.minutes for e in plan)} min' if plan else 'Plan paused',28,TEXT,True));training.box.addWidget(label(f'{len(plan)} planned exercises | Specialist review required' if plan else 'Review current readings with the mission medical officer.',13,MUTED,wrap=True))
        actions=QHBoxLayout();review=button('Review plan',lambda:self.show_view('training'),secondary=True);actions.addWidget(review);start=button('Start Workout',self.start_workout,secondary=True);start.setEnabled(bool(plan));actions.addWidget(start);training.box.addLayout(actions);rightbox.addWidget(training)
        rightbox.addWidget(self.ai_card());rightbox.addStretch()
        self.box.addLayout(self.columns(self.chart_card(),right,(64,36)))

    def build_health(self):
        self.heading('Health Metrics','Explore recorded measurements and changes over time.',entry=True)
        self.box.addWidget(label(self.measurement_source()+' | Manual entry',13,MUTED,wrap=True))
        self.box.addLayout(self.metric_cards())
        details=Card();details.setMinimumWidth(225)
        details.box.addWidget(label('Measurement context',19,TEXT,True,wrap=True))
        m=self.metrics;actual=self.current_id is not None
        entries=[('Personal baseline',f'{m.baseline_heart:g} bpm' if actual or self.repo.get_setting('baseline',None) is not None else 'Not set'),('Change from baseline',f'{m.heart-m.baseline_heart:+g} bpm' if actual else '\u2014'),('Self-reported fatigue',f'{m.fatigue:g} of 10' if actual else '\u2014'),('Reported discomfort',('Reported' if m.symptoms else 'Not reported') if actual else '\u2014')]
        for title,value in entries:
            details.box.addWidget(label(title,13,MUTED));details.box.addWidget(label(value,21,TEXT,True))
        details.box.addWidget(label('Reference ranges are illustrative. Individual limits must be set by the mission medical officer.',13,MUTED,wrap=True));details.box.addStretch()
        self.box.addLayout(self.columns(self.chart_card(wide=True),details,(72,28)))
        history=Card();history.box.addLayout(row(label('Recent observations',19,TEXT,True),None,button('Reports',lambda:self.show_view('reports'),secondary=True)))
        records=self.measurements[-5:]
        unit={'heart':'bpm','spo2':'%','temperature':'\u00b0C','sleep_hours':'h'}[self.chart_key]
        if records:
            for r in reversed(records):history.box.addLayout(row(label(datetime.fromisoformat(r['at']).astimezone().strftime('%d %b %Y, %H:%M'),13,MUTED),None,label(f'{r["metrics"][self.chart_key]:g} {unit}',15,TEXT,True)))
        else:history.box.addWidget(label('No saved observations yet.',14,MUTED))
        self.box.addWidget(history)

    def build_training(self):
        self.heading('Workouts','Review your exercise plan and recorded training sessions.',entry=False)
        self.box.addWidget(self.notice('Exercise Parameters Require Specialist Review',
            'The mission instructor and medical officer determine resistance, technique, intensity, and individual limitations.'))
        self.training_section()
        journal=Card()
        journal.box.addWidget(label('Workout Log',16,'#dcebf8'))
        sessions=self.repo.sessions(limit=8)
        if not sessions:
            journal.box.addWidget(label('No recorded workouts yet. Completed and saved sessions will appear here.',14,MUTED,wrap=True))
        for session in sessions[:8]:
            at=datetime.fromisoformat(session['at']).astimezone().strftime('%Y-%m-%d  %H:%M')
            journal.box.addLayout(row(label(at,11,'#97b1c6'),None,
                label(f'{session["seconds"]/60:.1f} min  ·  {session["completed"]} exercises  ·  {"AI" if session["mode"]=="ai" else "Sample"}',10,'#71b9b5')))
        self.box.addWidget(journal)

    def build_assistant(self):
        self.connection_label=label(self.connection_status(),13,ACCENT,True)
        self.heading('AI Assistant','Explore your recorded measurements with the configured model.',entry=False,extra=self.connection_label)
        chat=Card(padding=20);chat.box.addWidget(label('Conversation',19,TEXT,True))
        self.chat_browser=QTextBrowser();self.chat_browser.setMinimumHeight(270);self.chat_browser.setOpenExternalLinks(False);chat.box.addWidget(self.chat_browser,1);self.update_chat()
        if not self.configured():chat.box.addWidget(button('Configure AI',self.open_ai_settings,primary=True),alignment=Qt.AlignmentFlag.AlignHCenter)
        self.chat_input=Composer();self.chat_input.setObjectName('Composer');self.chat_input.setPlaceholderText('Ask about your latest measurement or workout plan...');self.chat_input.setText(self.chat_draft);self.chat_input.textChanged.connect(lambda:self.set_chat_draft(self.chat_input.text()));self.chat_input.submitted.connect(self.send_chat)
        self.send_button=button('Send',self.send_chat,icon='arrow',primary=True);self.send_button.setEnabled(not self.busy and self.configured() and self.current_id is not None)
        composer=QHBoxLayout();composer.addWidget(self.chat_input,1);composer.addWidget(self.send_button,0);chat.box.addLayout(composer)
        suggestions=QHBoxLayout();self.suggestion_buttons=[]
        for title,question in [('Latest readings','Explain my latest measurements.'),('Exercise plan','Explain how this workout plan is structured.'),('ARED','What is ARED used for?')]:
            action=button(title,lambda question=question:self.send_chat(question),secondary=True);action.setEnabled(self.configured() and self.current_id is not None and not self.busy);suggestions.addWidget(action);self.suggestion_buttons.append(action)
        chat.box.addLayout(suggestions)
        chat.box.addWidget(label('Draft information only. Consult the mission medical officer. The model receives current metrics, your question and recent chat context.',13,MUTED,wrap=True))
        context=Card();context.setMinimumWidth(225);context.box.addWidget(label('Request context',19,TEXT,True));context.box.addWidget(label(self.measurement_source(),13,MUTED,wrap=True));context.box.addWidget(label('Manual entry | No sensors',13,MUTED));context.box.addWidget(label(self.config.provider+' / '+self.config.model,14,TEXT,True,wrap=True));context.box.addWidget(label('OpenAI sends request data externally. API credit is required.' if self.config.provider=='OpenAI' else 'Ollama accepts local addresses and runs on this computer.',13,MUTED,wrap=True));context.box.addWidget(self.ai_card());context.box.addStretch()
        self.box.addLayout(self.columns(chat,context,(72,28)))

    def set_chat_draft(self,text):
        self.chat_draft=text

    def update_chat(self):
        if not self.chat:
            title='Connect your AI assistant' if not self.configured() else 'Discuss your recorded measurements'
            detail='Configure OpenAI or local Ollama in Settings. No request is sent until you choose an action.' if not self.configured() else 'Enter a measurement first, then ask a question or request an analysis.' if self.current_id is None else 'Ask about the latest saved readings or existing workout plan.'
            text=f'<div align="center"><br><br><span style="font-size:23px;color:#62DEDA">ORVEXA</span><h2>{title}</h2><p style="color:#A5B4C8">{detail}</p></div>'
        else:
            text=''.join(f'<p style="color:{"#62DEDA" if role=="You" else "#F1F5FB"};line-height:1.55"><b>{html.escape(role)}</b><br>{html.escape(message).replace(chr(10),"<br>")}</p>' for role,message in self.chat)
        if self.busy:text+='<p style="color:#A5B4C8">Request in progress...</p>'
        self.chat_browser.setHtml(text);self.chat_browser.verticalScrollBar().setValue(self.chat_browser.verticalScrollBar().maximum())

    def build_reports(self):
        self.heading('Reports & History','Review locally stored measurements and workout activity.',export=True)
        self.box.addWidget(label('Export: JSON contains all supported data. CSV contains measurement history only. Files contain health information.',13,MUTED,wrap=True))
        total,session_count,session_seconds=self.repo.counts()
        strip=Card(padding=16);stats=QHBoxLayout()
        for title,value in [('Measurements Saved',str(total)),('Workouts Logged',str(session_count)),('Workout Time',f'{session_seconds/60:.1f} min')]:
            group=QVBoxLayout();group.addWidget(label(title,13,MUTED));group.addWidget(label(value,28,TEXT,True));stats.addLayout(group,1)
        strip.box.addLayout(stats);self.box.addWidget(strip)
        tabs=QHBoxLayout()
        for kind,name in [('measurements','Measurements'),('workouts','Workouts')]:
            tab=button(name,lambda kind=kind:self.report_switch(kind));tab.setObjectName('Tab');tab.setCheckable(True);tab.setChecked(self.report_kind==kind);tabs.addWidget(tab)
        tabs.addStretch();self.box.addLayout(tabs)
        if self.report_kind=='workouts':
            self.build_workout_history();return
        if not total:
            empty=Card(padding=20)
            empty.box.addWidget(label('No measurements have been logged yet',16,'#eaf3ff',True))
            empty.box.addWidget(label('Add your first measurement. Sample values are not included in the history.',12,'#9caec1',wrap=True))
            empty.box.addWidget(button('Enter Data',self.edit_metrics,icon='plus',primary=True),alignment=Qt.AlignmentFlag.AlignLeft)
            self.box.addWidget(empty)
        else:
            records=self.repo.measurements(limit=self.PAGE_SIZE,offset=self.report_offset)
            table=QTableWidget(len(records),7)
            table.setHorizontalHeaderLabels(['Date & Time','Heart Rate (bpm)','SpO₂','Temp.','Sleep','Fatigue','Well-being'])
            table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Interactive)
            table.setColumnWidth(0,172)
            table.verticalHeader().setVisible(False)
            table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            table.setAlternatingRowColors(True)
            table.setShowGrid(False)
            table.verticalHeader().setDefaultSectionSize(49)
            table.setMinimumHeight(max(360,min(520,self.height()-450)))
            table.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
            for i,entry in enumerate(reversed(records)):
                m=entry['metrics']
                fields=[datetime.fromisoformat(entry['at']).astimezone().strftime('%Y-%m-%d %H:%M'),f'{m["heart"]:g}',f'{m["spo2"]:g} %',f'{m["temperature"]:.1f} °C',sleep_label(m['sleep_hours']),str(m['fatigue']),'Discomfort' if m['symptoms'] else 'No Symptoms']
                for j,value in enumerate(fields):
                    item=QTableWidgetItem(value)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter if j else Qt.AlignmentFlag.AlignVCenter|Qt.AlignmentFlag.AlignLeft)
                    table.setItem(i,j,item)
            self.box.addWidget(table)
            previous=button('← Newer',lambda:self.report_page(-1))
            previous.setEnabled(self.report_offset>0)
            following=button('Older →',lambda:self.report_page(1))
            following.setEnabled(self.report_offset+self.PAGE_SIZE<total)
            self.box.addLayout(row(previous,None,
                label(f'{self.report_offset+1}–{self.report_offset+len(records)} of {total}',10,'#88a4bc'),None,following))
        self.box.addWidget(label('JSON exports all data. CSV contains measurement history for spreadsheets.\nThese files contain health information. Store them securely.',10,'#68859d',wrap=True))

    def report_switch(self,kind):
        self.report_kind=kind;self.report_offset=0;self.show_view('reports')

    def build_workout_history(self):
        records=self.repo.sessions(limit=self.PAGE_SIZE,offset=self.report_offset);table=QTableWidget(len(records),5);table.setHorizontalHeaderLabels(['Date & Time','Plan source','Tracked time','Completed','Exercises']);table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);table.verticalHeader().hide();table.verticalHeader().setDefaultSectionSize(49);table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);table.setMinimumHeight(360);table.setAlternatingRowColors(True)
        for i,r in enumerate(records):
            plan=json.loads(r['plan'])
            fields=(datetime.fromisoformat(r['at']).astimezone().strftime('%d %b %Y, %H:%M'),'AI draft' if r['mode']=='ai' else 'Sample plan',f'{r["seconds"]/60:.1f} min',f'{r["completed"]} / {len(plan)}',', '.join(e['name'] for e in plan))
            for j,value in enumerate(fields):table.setItem(i,j,QTableWidgetItem(value))
        if records:
            self.box.addWidget(table)
            total=self.repo.counts()[1]
            prev=button('Newer',lambda:self.report_page(-1));prev.setEnabled(self.report_offset>0)
            nxt=button('Older',lambda:self.report_page(1));nxt.setEnabled(self.report_offset+len(records)<total)
            self.box.addLayout(row(prev,None,label(f'{self.report_offset+1}-{self.report_offset+len(records)} of {total}',13,MUTED),None,nxt))
        else:self.box.addWidget(label('No recorded workouts yet.',16,MUTED))
        self.box.addWidget(label('JSON exports all supported data. CSV exports measurement history only. Exports contain health information; store them securely.',13,MUTED,wrap=True))

    def build_settings(self):
        self.heading('Settings','Manage your crew profile, AI connection and local data.',entry=False)
        two=QHBoxLayout()
        two.setSpacing(20)
        profile=Card()
        profile.box.addWidget(label('Crew Profile',17,'#deedf8'))
        profile.box.addWidget(label('Name',10,'#88a4bc'))
        draft=self.settings_draft or {}
        self.name_input=QLineEdit(draft.get('name',self.name))
        self.name_input.setMaxLength(60)
        profile.box.addWidget(self.name_input)
        profile.box.addWidget(label('Crew Role',10,'#88a4bc'))
        self.role_input=QLineEdit(draft.get('role',self.role))
        self.role_input.setMaxLength(60)
        profile.box.addWidget(self.role_input)
        profile.box.addWidget(label('Resting Heart Rate Baseline (bpm)',10,'#88a4bc'))
        self.baseline_input=DoubleSpinBox()
        self.baseline_input.setDecimals(0)
        self.baseline_input.setRange(35,110)
        self.baseline_input.setValue(draft.get('baseline',self.metrics.baseline_heart))
        profile.box.addWidget(self.baseline_input)
        profile.box.addWidget(label('Value set in consultation with the mission medical officer.',9,'#618198',wrap=True))
        profile.box.addStretch()
        self.profile_status=label('',13,ACCENT);profile.box.addWidget(self.profile_status)
        profile.box.addWidget(button('Save Profile',self.save_profile,primary=True),alignment=Qt.AlignmentFlag.AlignRight)
        ai=Card()
        ai.box.addWidget(label('AI Connection',17,'#deedf8'))
        ai.box.addWidget(label('Provider',10,'#88a4bc'))
        self.provider_input=QComboBox()
        self.provider_input.addItems(['OpenAI','Ollama'])
        self.provider_input.setCurrentText(draft.get('provider',self.config.provider))
        ai.box.addWidget(self.provider_input)
        ai.box.addWidget(label('Model',10,'#88a4bc'))
        self.model_input=QLineEdit(draft.get('model',self.config.model))
        ai.box.addWidget(self.model_input)
        self.key_label=label('OpenAI API Key · Memory Only',10,'#88a4bc')
        ai.box.addWidget(self.key_label)
        self.key_input=QLineEdit(draft.get('api_key',self.config.api_key))
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_input.setPlaceholderText('sk-… or OPENAI_API_KEY environment variable')
        ai.box.addWidget(self.key_input)
        self.url_label=label('Local Ollama URL',10,'#88a4bc')
        ai.box.addWidget(self.url_label)
        self.url_input=QLineEdit(draft.get('url',self.config.ollama_url))
        ai.box.addWidget(self.url_input)
        self.provider_note=label('',10,'#6d91a8',wrap=True)
        ai.box.addWidget(self.provider_note)
        self.connection_save_status=label(self.connection_status(),13,MUTED);ai.box.addWidget(self.connection_save_status)
        ai.box.addWidget(button('Save Connection',self.save_ai_config,icon='spark',primary=True),alignment=Qt.AlignmentFlag.AlignRight)
        self.provider_input.currentTextChanged.connect(self.provider_changed)
        self.provider_changed(self.provider_input.currentText(),initial=True)
        stack=QStackedWidget();stack.addWidget(profile);stack.addWidget(ai)
        self.settings_stack=stack
        tabs=QHBoxLayout()
        for i,title in enumerate(['Crew Profile','AI Connection','Data and Privacy']):
            tab=button(title,lambda i=i:self.select_settings(i),secondary=True);tab.setObjectName('Tab');tab.setCheckable(True);tab.setChecked(i==self.settings_section);tabs.addWidget(tab)
        self.settings_tabs=[tabs.itemAt(i).widget() for i in range(3)]
        tabs.addStretch();self.box.addLayout(tabs);self.box.addWidget(stack)
        storage=Card(padding=15)
        storage.box.addWidget(label('Local Storage',13,'#eaf3ff',True))
        storage.box.addWidget(label(str(self.repo.path),12,'#9caec1',wrap=True))
        path_label=storage.box.itemAt(1).widget();path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        storage.box.addWidget(button('Copy Path',lambda:QApplication.clipboard().setText(str(self.repo.path)),secondary=True),alignment=Qt.AlignmentFlag.AlignLeft)
        storage.box.addWidget(label('Saved measurements, profile, analysis and workouts are stored locally. JSON exports all supported records; CSV exports measurements. The database is not encrypted. OpenAI sends request data externally only on request; Ollama runs locally. API keys stay in memory.',14,MUTED,wrap=True));storage.box.addStretch()
        stack.addWidget(storage);stack.setCurrentIndex(self.settings_section)
        stack.setMaximumWidth(760)

    def select_settings(self,index):
        self.settings_section=index;self.settings_stack.setCurrentIndex(index)
        for i,tab in enumerate(self.settings_tabs):tab.setChecked(i==index)

    def provider_changed(self,provider,initial=False):
        is_openai=provider=='OpenAI'
        self.key_input.setVisible(is_openai)
        self.key_label.setVisible(is_openai)
        self.url_input.setVisible(not is_openai)
        self.url_label.setVisible(not is_openai)
        self.provider_note.setText('An internet connection and an API key with available credits are required. The key is not saved to disk.' if is_openai else 'Start Ollama and run: ollama pull qwen2.5:7b. Data stays on this computer.')
        if not initial:
            self.model_input.setText('gpt-4.1-mini' if is_openai else 'qwen2.5:7b')

    def save_profile(self):
        name=self.name_input.text().strip()
        role=self.role_input.text().strip()
        if not name or not role:
            QMessageBox.warning(self,'Profile','Enter a crew member name and role.')
            return
        baseline=self.baseline_input.value()
        try:
            self.repo.set_settings({'name':name,'role':role,'baseline':baseline})
        except (sqlite3.Error,OSError) as exc:
            self.storage_error(exc)
            return
        self.name,self.role=name,role
        if baseline!=self.metrics.baseline_heart:
            self.metrics=replace(self.metrics,baseline_heart=baseline)
            self.analysis=None
            self.cancel_job(notify=False)
            self.chat=[]
        self.profile_name.setText(name)
        self.profile_role.setText(role)
        if hasattr(self,'profile_status'):self.profile_status.setText('Profile saved')
        self.notify('Profile saved')

    def save_ai_config(self):
        try:
            config=AIConfig(self.provider_input.currentText(),self.model_input.text().strip(),
                            self.key_input.text().strip(),self.url_input.text().strip()).validate()
        except ValueError as exc:
            QMessageBox.warning(self,'Check Connection',str(exc))
            return
        try:
            self.repo.set_settings({'provider':config.provider,'model':config.model,'ollama_url':config.ollama_url})
        except (sqlite3.Error,OSError) as exc:
            self.storage_error(exc)
            return
        if config!=self.config:
            self.cancel_job(notify=False)
        self.config=config
        self.ai_state=""
        if hasattr(self,'connection_save_status'):self.connection_save_status.setText('Configuration saved (not verified)')
        self.notify('Connection saved. The API key remains available until the app is closed.' if config.provider=='OpenAI' else 'Ollama connection saved.')

    def storage_error(self,exc):
        QMessageBox.warning(self,'Unable to Save Data','Check access to the data folder and available disk space.\n\n'+str(exc))

    def notify(self,message):
        self.statusBar().showMessage(message,10000)

    def change_period(self,days):
        self.chart_period=days
        if self.view=="health":self.show_view("health",preserve_scroll=True)
        else:self.refresh_chart()

    def change_chart(self,key):
        self.chart_key=key
        self.refresh_chart()

    def refresh_chart(self):
        old=self.chart_widget
        if old is None:
            return
        parent=old.parentWidget()
        replacement=self.chart_card(wide=self.view=='health')
        parent.layout().replaceWidget(old,replacement)
        old.hide()
        old.deleteLater()

    def report_page(self,direction):
        self.report_offset=max(0,self.report_offset+direction*self.PAGE_SIZE)
        self.show_view('reports',preserve_scroll=True)

    def select_metric(self,key):
        self.chart_key=key
        self.show_view('health')

    def edit_metrics(self):
        dialog=MetricsDialog(self.metrics,self)
        def persist(metrics):
            try:return self.repo.add_measurement(metrics)
            except (sqlite3.Error,OSError) as exc:raise OSError('Unable to save. Check the data folder and available disk space.') from exc
        dialog.save_callback=persist
        try:
            if dialog.exec()!=QDialog.DialogCode.Accepted:
                return
            metrics=dialog.metrics()
            try:
                new_id=dialog.saved_id if dialog.saved_id is not None else self.repo.add_measurement(metrics)
            except (sqlite3.Error,OSError) as exc:
                self.storage_error(exc)
                return
            self.capture_settings()
            if self.settings_draft is not None:
                self.settings_draft['baseline']=metrics.baseline_heart
            self.metrics=metrics
            self.current_id=new_id
            self.measurements=self.repo.measurements(limit=self.PAGE_SIZE)
            self.chart_cache.clear()
            self.report_offset=0
            self.analysis=None
            self.chat=[]
            self.chat_draft=''
            self.cancel_job(notify=False)
            if self.view=='settings':
                self.baseline_input.setValue(metrics.baseline_heart)
            self.show_view(self.view,preserve_scroll=True)
            self.notify('Metrics saved. Request a new AI analysis.' if not self.metrics.concerns() else 'Metrics saved. The plan is paused pending medical review.')
        finally:
            dialog.deleteLater()

    def get_plan(self):
        if self.metrics.concerns():
            return ()
        return self.analysis.plan if self.analysis else sample_plan(self.metrics)

    def ready_for_ai(self):
        if self.metrics.concerns():
            return True
        if self.config.provider=='OpenAI' and not self.config.api_key.strip():
            self.show_view('settings')
            self.select_settings(1)
            self.notify('Add an OpenAI API key or select local Ollama.')
            return False
        return True

    def run_job(self,kind,question=None):
        if self.busy or not self.ready_for_ai():
            return
        if self.current_id is None:
            self.notify("Save a measurement before sending it to the model.")
            return
        self.busy=True
        snapshot=self.metrics
        measurement_id=self.current_id
        config=self.config
        self.job_counter+=1
        job_id=self.job_counter
        self.active_job=job_id
        history=[{'role':'user' if role=='You' else 'assistant','content':text} for role,text in self.chat[:-1]] if kind=='chat' else []
        signal=self.signals.finished
        def task():
            try:
                client=AIClient(config)
                result=client.analyze(snapshot) if kind=='analysis' else client.chat(snapshot,question,history=history)
                payload={'job_id':job_id,'kind':kind,'result':result,'measurement_id':measurement_id,'metrics':snapshot,'error':None}
            except Exception as exc:
                payload={'job_id':job_id,'kind':kind,'result':None,'measurement_id':measurement_id,'metrics':snapshot,'error':str(exc)}
            try:
                signal.emit(payload)
            except RuntimeError:
                pass
        threading.Thread(target=task,daemon=True,name='orvexa-ai').start()
        self.refresh_job_ui()
        self.notify('The model is processing your request… The interface remains available.')

    def refresh_job_ui(self):
        if self.view=='assistant':
            self.update_chat()
            self.send_button.setEnabled(not self.busy and self.configured() and self.current_id is not None)
            self.connection_label.setText(self.connection_status())
            if self.analysis_status_label is not None:self.analysis_status_label.setText(self.connection_status())
            for action in self.suggestion_buttons:action.setEnabled(not self.busy and self.configured() and self.current_id is not None)
        self.cancel_button.setVisible(self.busy)
        for control in self.scroll.widget().findChildren(QPushButton):
            if control.objectName()=='AnalyzeButton':
                control.setText('Analyzing…' if self.busy else 'Run AI Analysis')
                control.setEnabled(not self.busy and self.current_id is not None and (self.configured() or bool(self.metrics.concerns())))

    def cancel_job(self,notify=True):
        self.active_job=None
        self.busy=False
        if notify:
            self.refresh_job_ui()
            self.notify('Request cancelled. The service may still finish processing the request.')

    def analyze(self):
        self.run_job('analysis')

    def send_chat(self,question=None):
        if self.busy:
            return
        if not self.ready_for_ai():
            return
        if self.current_id is None:
            self.notify("Save a measurement before sending it to the model.")
            return
        if not isinstance(question,str):
            question=self.chat_input.text().strip()
        if not question.strip():
            return
        if len(question)>2000:
            self.notify('Enter a question of up to 2,000 characters.');return
        self.chat_draft=''
        if self.view=='assistant':
            self.chat_input.clear()
        self.chat.append(('You',question.strip()))
        self.run_job('chat',question.strip())

    def job_finished(self,payload):
        if self._closing or payload.get('job_id')!=self.active_job:
            return
        self.busy=False
        self.active_job=None
        if payload['measurement_id']!=self.current_id or payload['metrics']!=self.metrics:
            self.refresh_job_ui()
            self.notify('Metrics changed while the request was running. Start a new analysis.')
            return
        if payload['error']:
            self.ai_state='Request failed'
            self.refresh_job_ui()
            QMessageBox.warning(self,'AI Unavailable',payload['error'])
            self.notify('Could not get a response from the model.')
            return
        self.ai_state='Verified by recent response' if not self.metrics.concerns() else ''
        if payload['kind']=='analysis':
            self.analysis=payload['result']
            try:
                self.repo.save_analysis(self.current_id,self.analysis,self.metrics)
            except (sqlite3.Error,OSError) as exc:
                self.storage_error(exc)
                self.notify('Analysis received, but could not be saved to disk.')
            else:
                self.notify('AI analysis and plan saved.' if self.analysis.mode=='ai' else 'Plan paused pending medical review.')
        else:
            self.chat.append(('ORVEXA',payload['result']))
            self.notify('Model response received.')
        if payload['kind']=='analysis' and self.view in ('overview','training'):
            self.show_view(self.view,preserve_scroll=True)
        else:
            if payload['kind']=='analysis' and self.view=='assistant' and self.ai_widget is not None:
                old=self.ai_widget
                parent=old.parentWidget()
                parent.layout().replaceWidget(old,self.ai_card())
                old.hide()
                old.deleteLater()
            self.refresh_job_ui()

    def exercise_details(self,exercise):
        dialog=QDialog(self)
        dialog.setWindowTitle('ORVEXA · '+exercise.name)
        dialog.setMinimumWidth(450)
        dialog.setMaximumWidth(600)
        box=QVBoxLayout(dialog)
        box.setContentsMargins(26,25,26,25)
        box.setSpacing(17)
        box.addWidget(label(exercise.equipment+'  /  '+str(exercise.minutes)+' MIN',10,'#60cce3'))
        box.addWidget(label(exercise.name,23,'#e2f2ff',wrap=True))
        box.addWidget(label(exercise.description,12,'#93aec5',wrap=True))
        instructions=QTextBrowser()
        instructions.setPlainText(exercise.steps)
        instructions.setMinimumHeight(160)
        instructions.setMaximumHeight(240)
        instructions.setOpenExternalLinks(False)
        box.addWidget(instructions)
        box.addWidget(label('Actual exercise parameters must be agreed with mission specialists.',10,'#bda97c',wrap=True))
        box.addWidget(button('Got It',dialog.accept,primary=True))
        dialog.exec()
        dialog.deleteLater()

    def start_workout(self):
        plan=self.get_plan()
        if not plan:
            self.notify('No plan is currently available. Consult the mission medical officer or request a new analysis.')
            return
        mode='ai' if self.analysis and self.analysis.mode=='ai' else 'sample'
        dialog=WorkoutDialog(plan,mode,self)
        try:
            dialog.exec()
            if dialog.finished_session:
                try:
                    self.repo.add_session(round(dialog.elapsed),dialog.completed,plan,mode)
                except (sqlite3.Error,OSError) as exc:
                    self.storage_error(exc)
                    return
                self.show_view(self.view,preserve_scroll=True)
                self.notify(f'Workout saved: {dialog.completed} exercises, {dialog.elapsed/60:.1f} min on the timer.')
        finally:
            dialog.deleteLater()

    def export_report(self):
        file_name,file_filter=QFileDialog.getSaveFileName(self,'Save Report',f'ORVEXA-{datetime.now():%Y-%m-%d}.json','JSON (*.json);;CSV (*.csv)')
        if not file_name:
            self.notify("Export cancelled")
            return
        try:
            path=Path(file_name)
            format_name=path.suffix.lower().lstrip('.') if path.suffix.lower() in ('.csv','.json') else ('csv' if file_filter.startswith('CSV') else 'json')
            if path.suffix.lower() not in ('.csv','.json'):
                path=Path(str(path)+'.'+format_name)
                if path.exists() and QMessageBox.question(self,'Replace File?',f'The file {path.name} already exists. Replace it?',
                    QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                    return
            data={**self.repo.export(),'profile':{'name':self.name,'role':self.role,'baseline_heart':self.metrics.baseline_heart}}
            save_report(path,data,format_name)
            self.notify('Report saved: '+str(path))
        except (OSError,sqlite3.Error,ValueError) as exc:
            QMessageBox.warning(self,'Unable to Save',str(exc))

    def show_help(self):
        QMessageBox.information(self,'How to Use ORVEXA',
            '1. Select “Enter Data” and enter resting measurements.\n\n'
            '2. In Settings, choose OpenAI and enter an API key, or choose local Ollama with a model installed.\n\n'
            '3. Select “Run AI Analysis” to receive an explanation and a draft plan. Without a connected model, only the clearly labeled sample workout is available.\n\n'
            '4. Start a workout. The timer tracks actual elapsed time; the log is stored in SQLite.\n\n'
            '5. Export JSON or CSV files from Reports.\n\n'
            'This is a research prototype. No sensors are connected. Medical decisions and actual exercise loads must be determined by the mission medical officer.')

    def closeEvent(self,event):
        self._closing=True
        self.active_job=None
        self.settings_draft=None
        self.config=replace(self.config,api_key='')
        self.repo.close()
        super().closeEvent(event)
